"""Run the first Beatdown policy against the pinned duel engine."""

from collections import Counter
from dataclasses import asdict
from random import Random
from struct import error as StructError, unpack

from ai.decks.beatdown import (
    BARREL_DRAGON, FLIP_MONSTERS, HANE_HANE, MAN_EATER_BUG, NEEDLE_WORM, POT_OF_GREED, PREMATURE_BURIAL,
    RAIGEKI, SWORD_OF_DEEP_SEATED, discard_cost, score_choices,
)
from ai.evaluation import evaluate_position, is_winning
from ai.observation import Card, Choice, Monster, Observation

from .core import (
    AWAITING, CONTINUE, Duel, LOCATION_DECK, LOCATION_EXTRA, LOCATION_GRAVE, LOCATION_HAND, LOCATION_MZONE,
    LOCATION_REMOVED, LOCATION_SZONE,
)
from .yugi_deck import YUGI_DECK, YUGI_DECK_ID, YUGI_DECKS
from .kaiba_decks import KAIBA_DECKS
from .resources import PRE_ERRATA_IMPERIAL_ORDER, PRE_ERRATA_RING_OF_DESTRUCTION, RING_OF_DESTRUCTION, TYPE_FIELD
from .smoke_duel import (
    BATTLE, CHAIN, DAMAGE, DECKS, IDLE, NEW_TURN, PAY_LPCOST, RECOVER, LPUPDATE, RETRY, SEED, WIN,
    action_response, decode_prompt, messages,
)


SHUFFLE_HAND, MOVE, POS_CHANGE, FLIP_SUMMONING, DRAW = 33, 50, 53, 64, 90
CONFIRM_CARDS, SHUFFLE_SET_CARD = 31, 36
FACE_UP = 0x5
IN_ATTACK = 0x3
SEED_DEFAULT = 20261125
SUMMONED_SKULL = 70781052
DARK_MAGICIAN = 46986414
FIEND_MEGACYBER = 66362965
SANGAN, WITCH_OF_THE_BLACK_FOREST = 26202165, 78010363
THE_FORCEFUL_SENTRY = 42829885
BIG_EYE = 16768387
KURIBOH = 40640057
ROBBIN_GOBLIN = 88279736
ROYAL_DECREE, SPELLBINDING_CIRCLE = 51452091, 18807108
GIANT_TRUNADE = 42703248
YELLOW_LUSTER_SHIELD, INVITATION_TO_A_DARK_SLEEP, YAMI = 4542651, 52675689, 59197169
CYBER_JAR = 34124316
CHAIN_DESTRUCTION, GRACEFUL_DICE, WABOKU = 1248895, 74137509, 12607053
DNA_SURGERY = 74701381
MAGIC_ARM_SHIELD, MARSHMALLON = 96008713, 31305911
ANCIENT_FOREST, MAUSOLEUM_OF_THE_EMPEROR = 87624166, 80921533
NOBLEMAN_OF_CROSSOUT, NOBLEMAN_OF_EXTERMINATION = 71044499, 17449108
SHARE_THE_PAIN, ANCIENT_LAMP = 56830749, 54912977
GAIA_THE_DRAGON_CHAMPION = 66889139
GATE_GUARDIAN = 25833572
BAZOO_THE_SOUL_EATER = 40133511
BLAST_SPHERE, INJECTION_FAIRY_LILY = 26302522, 79575620
MALEVOLENT_NUZZLER = 99597615
MAGIC_JAMMER = 77414722
GATE_GUARDIAN_TRIBUTES = (25955164, 62340868, 98434877)  # Sanga, Kazejin, Suijin
METALMORPH, RED_EYES_BLACK_DRAGON, RED_EYES_BLACK_METAL_DRAGON = 68540058, 74677422, 64335804
FUSION_TARGET_HINT, FUSION_MATERIAL_HINT = 509, 511
TYPE_FUSION = 0x40
COCOON_OF_EVOLUTION, PETIT_MOTH = 40240595, 58192742
SORCIERE_DE_FLEUR = 36405256
THE_MASKED_BEAST = 49064413
CURSE_OF_THE_MASKED_BEAST, METEONIS_DRYTRON = 94377247, 22398665
SCRIPTED_MONSTERS = FLIP_MONSTERS | {
    COCOON_OF_EVOLUTION, SORCIERE_DE_FLEUR,
    FIEND_MEGACYBER, SANGAN, WITCH_OF_THE_BLACK_FOREST, BARREL_DRAGON, BIG_EYE, KURIBOH, ANCIENT_LAMP,
    GATE_GUARDIAN, *GATE_GUARDIAN_TRIBUTES, BAZOO_THE_SOUL_EATER,
    BLAST_SPHERE, INJECTION_FAIRY_LILY, CYBER_JAR, MARSHMALLON,
}
HINT, HINT_SELECTMSG = 2, 3
RELEASE_SELECTION_HINT = 500
RETURN_TO_DECK_HINT = 507
MONSTER_TARGET_HINTS = {502, 505, 520}  # Destroy, return to hand, and change control.
EQUIP_TARGET_HINT = 518
DECK_LISTS = {
    "attack": (*DECKS[0][:-1], SUMMONED_SKULL),
    "balanced": (7359741, 23771716, 97590747, FIEND_MEGACYBER, 48305365, 75953262,
                 13039848, 15025844, 5434080, 76812113, 84990171, 91152256,
                 68516705, SUMMONED_SKULL),
    "defense": (13039848, 15025844, 5434080, 68516705, 75953262, 51934376,
                5053103, 24611934, 76812113, 84990171, 91152256, 87796900,
                92667214, SUMMONED_SKULL),
}
EXTRA_DECK_LISTS = {"balanced": (GAIA_THE_DRAGON_CHAMPION,)}
MATCHUPS = (("attack", "defense"), ("defense", "attack"),
            ("balanced", "defense"), ("defense", "balanced"),
            ("balanced", "balanced"))


class NormalMonsterState:
    """Track the monster decks' public field and each player's private hand."""

    def __init__(self, cards):
        self.cards = cards
        self.monsters = ({}, {})
        self.hands = ([], [])
        self.graves = ([], [])
        self.life = [8000, 8000]
        self.turn = 0
        self.attacker = None
        self.selection_hints = {}
        # Viewer-specific knowledge of the identity of a particular field card.
        # Never populate this from an opponent's private hand or deck.
        self.known_field = ({}, {})
        self.known_hand = ({}, {})

    def record(self, kind, body):
        if kind == HINT:
            hint, player, value = unpack("<BBQ", body)
            if hint == HINT_SELECTMSG:
                self.selection_hints[player] = value
        elif kind == NEW_TURN:
            self.turn += 1
            self.attacker = None
        elif kind == DRAW:
            player, count = unpack("<BI", body[:5])
            codes_and_positions = unpack("<" + "II" * count, body[5:])
            self.hands[player].extend(self.cards[code] for code in codes_and_positions[::2])
        elif kind == SHUFFLE_HAND:
            player, count = unpack("<BI", body[:5])
            codes = unpack("<" + "I" * count, body[5:])
            self.hands[player][:] = [self.cards[code] for code in codes]
            self.known_hand[1-player].clear()
        elif kind == CONFIRM_CARDS:
            viewer,count=unpack("<BI",body[:5])
            if viewer in (0,1):
                for i in range(count):
                    code,controller,location,slot=unpack("<IBBI",body[5+i*10:15+i*10])
                    if location==LOCATION_MZONE and controller in (0,1):
                        monster=self.monsters[controller].get(slot)
                        if monster and monster.card.code==code:
                            self.known_field[viewer][controller,slot]=code
                    elif location==LOCATION_HAND and controller==1-viewer:
                        if 0<=slot<len(self.hands[controller]) and self.hands[controller][slot].code==code:
                            self.known_hand[viewer][slot]=code
        elif kind == SHUFFLE_SET_CARD:
            # Hidden permutations invalidate remembered slot identities.
            for known in self.known_field:
                known.clear()
        elif kind == MOVE:
            code, old_player, old_location, old_slot, _, player, location, slot, pos, _ = (
                unpack("<IBBIIBBIII", body)
            )
            if old_location==LOCATION_HAND:
                self.known_hand[1-old_player].clear()
            if location==LOCATION_HAND:
                self.known_hand[1-player].clear()
            old_monster=self.monsters[old_player].get(old_slot) if old_location==LOCATION_MZONE else None
            informed=tuple(viewer for viewer in (0,1) if
                (old_location==LOCATION_MZONE and (viewer==old_player or
                    (old_monster and old_monster.face_up) or self.known_field[viewer].get((old_player,old_slot))==code))
                or old_location==LOCATION_GRAVE)
            if old_location == LOCATION_MZONE:
                for known in self.known_field:
                    known.pop((old_player,old_slot),None)
                self.monsters[old_player].pop(old_slot)
            elif old_location == LOCATION_HAND:
                old_card = self.hands[old_player].pop(old_slot)
                if old_card.code != code:
                    raise RuntimeError("MOVE disagrees with tracked hand.")
            elif old_location == LOCATION_GRAVE:
                self.graves[old_player].pop(old_slot)
            if location == LOCATION_MZONE:
                for known in self.known_field:
                    known.pop((player,slot),None)
                self.change_monster(player, slot, code, pos)
                for viewer in informed:
                    self.known_field[viewer][player,slot]=code
            elif location == LOCATION_HAND:
                self.hands[player].insert(slot, self.cards[code])
            elif location == LOCATION_GRAVE:
                self.graves[player].insert(slot, self.cards[code])
        elif kind == POS_CHANGE:
            code, player, location, slot, _, pos = unpack("<IBBBBB", body)
            if location == LOCATION_MZONE:
                self.change_monster(player, slot, code, pos)
        elif kind == FLIP_SUMMONING:
            code, player, location, slot, pos = unpack("<IBBII", body)
            if location == LOCATION_MZONE:
                self.change_monster(player, slot, code, pos)
        elif kind == LPUPDATE:
            player, amount = unpack("<BI", body)
            self.life[player] = amount
        elif kind in (DAMAGE, PAY_LPCOST, RECOVER):
            player, amount = unpack("<BI", body)
            self.life[player] = max(0, self.life[player] + (amount if kind == RECOVER else -amount))

    def change_monster(self, player, slot, code, pos):
        previous=self.monsters[player].get(slot)
        if pos & FACE_UP or (previous and previous.face_up and previous.card.code==code):
            for known in self.known_field:
                known[player,slot]=code
        self.monsters[player][slot] = Monster(slot, self.cards[code], bool(pos & FACE_UP),
                                              bool(pos & IN_ATTACK))

    def observe(self, player):
        opposing = tuple(
            monster if monster.face_up or self.known_field[player].get((1-player,monster.slot))==monster.card.code
            else Monster(monster.slot, None, False, monster.in_attack)
            for monster in self.monsters[1 - player].values()
        )
        attacker = None
        if self.attacker and self.attacker[0] == player:
            attacker = self.monsters[player].get(self.attacker[1])
        return Observation(tuple(self.monsters[player].values()), opposing, tuple(self.hands[player]),
                           len(self.hands[1 - player]), self.life[player], self.life[1 - player],
                           self.turn, attacker)


def scoped_choices(view, player, actions, pending_tribute=False, selection_hint=None, cards=None,
                   records=None, summon_tribute=False):
    hand = {card.code: card for card in view.hand}
    own = {monster.slot: monster.card for monster in view.own}
    opposing = {monster.slot: monster.card for monster in view.opposing}
    result = []
    for index, action in enumerate(actions):
        label = action.label
        card, slot = None, None
        slots = ()
        opposing_target = False
        if (label in ("normal_summon", "set_monster", "special_summon", "activate", "set_spell_trap")
                and action.origin[:2] == (player, LOCATION_HAND)):
            card = hand.get(action.code)
        elif label == "special_summon" and action.origin[:2] == (player, LOCATION_DECK):
            card = cards.get(action.code) if cards is not None else None
        elif label == "activate" and action.code == POT_OF_GREED and action.origin[0] == player:
            card = Card(POT_OF_GREED, 0, 0, 0)
        elif label == "activate" and action.origin[:2] == (player, LOCATION_MZONE):
            slot = action.origin[2]
            card = own.get(slot)
        elif label in ("summon_attack", "summon_defense", "summon_set_attack", "summon_set_defense"):
            card = hand.get(action.code)
        elif label in ("reposition", "attack") and action.origin[:2] == (player, LOCATION_MZONE):
            slot = action.origin[2]
            card = own.get(slot)
        elif label == "chain" and action.code in FLIP_MONSTERS:
            card = next((candidate for candidate in own.values() if candidate.code == action.code), None)
        elif label == "tribute_group" and pending_tribute:
            if all(location[:2] == (player, LOCATION_MZONE) for location in action.targets):
                slots = tuple(location[2] for location in action.targets)
        elif label == "discard_group":
            candidates = (location[2] for location in action.targets)
            slots = tuple(sorted(candidates, key=lambda slot: discard_cost(view.hand[slot]))[:action.selection_count])
            if selection_hint == RETURN_TO_DECK_HINT:
                label = "hand_to_deck_group"
        elif label == "sort_deck":
            slots = tuple(range(len(action.order_cards)))
        elif label == "select_group":
            minimum, maximum = action.selection_bounds
            # A pure own-deck search is a gain, not a material or discard cost.
            # Native candidate indices are used, not deck sequences.
            if selection_hint == 506 and all(t[:2] == (player, LOCATION_DECK) for t in action.targets):
                slots = tuple(sorted(range(len(action.targets)), key=lambda i: discard_cost(cards[action.candidate_codes[i]]) if cards and action.candidate_codes[i] in cards else 0, reverse=True)[:maximum])
            else:
                slots = tuple(range(minimum))
        elif label in ("select_card", "tribute", "select_toggle", "unselect_toggle"):
            controller, location, slot = action.target
            if (location == LOCATION_MZONE and (controller == player or summon_tribute or pending_tribute)
                    and ((label in ("tribute", "select_toggle") and (pending_tribute or summon_tribute))
                         or (label in ("select_card", "select_toggle", "tribute")
                             and selection_hint == RELEASE_SELECTION_HINT))):
                opposing_target = controller != player
                label, card = "tribute", (opposing if opposing_target else own).get(slot)
            elif label == "unselect_toggle" and (summon_tribute or (pending_tribute and controller == player)):
                label = "untribute"
            elif (label == "select_card" and controller == player and location == LOCATION_EXTRA
                  and selection_hint == FUSION_TARGET_HINT and records is not None
                  and action.code in records and records[action.code].type & TYPE_FUSION):
                label, card = "fusion_target", cards.get(action.code) if cards is not None else None
            elif label == "select_card" and location == LOCATION_HAND and selection_hint == RETURN_TO_DECK_HINT:
                label, opposing_target = "hand_to_deck_target", controller != player
                if not opposing_target:
                    card = view.hand[slot]
            elif label == "select_card" and controller == player and location == LOCATION_HAND:
                label, card = "discard", view.hand[slot]
            elif label == "select_card" and controller != player and location == LOCATION_HAND:
                label, opposing_target = "opponent_hand_target", True
            elif label == "select_card" and controller == player and location == LOCATION_DECK:
                label, card = "search_card", cards.get(action.code) if cards is not None else None
            elif (label == "select_card" and location == LOCATION_MZONE
                  and (selection_hint == EQUIP_TARGET_HINT or selection_hint in MONSTER_TARGET_HINTS)):
                label = "equip_target" if selection_hint == EQUIP_TARGET_HINT else "effect_target"
                opposing_target = controller != player
                card = (opposing if opposing_target else own).get(slot)
            elif (label == "select_card" and controller != player
                  and location == LOCATION_MZONE and view.attacking):
                label = "attack_target"
            elif label == "select_card" and location == LOCATION_GRAVE:
                label, card = "grave_target", cards.get(action.code) if cards is not None else None
            elif label == "select_card" and location in (LOCATION_DECK, LOCATION_EXTRA, LOCATION_REMOVED):
                label = "effect_target"
                opposing_target = controller != player
            elif label == "select_card" and location in (LOCATION_MZONE, LOCATION_SZONE):
                label = "effect_target"
                opposing_target = controller != player
                if location == LOCATION_MZONE:
                    card = (opposing if opposing_target else own).get(slot)
        target_zone = action.target[1] if action.target else 0
        result.append(Choice(index, label, card, slot, action.direct, slots, opposing_target, action.code, target_zone))
    return tuple(result)


from .ydke_decks import IMPORTED, validate_deck


def historical_crush_id(resources):
    # Resolve the installed historical print by its effect, not the modern passcode.
    crush_candidates = [card.code for card in resources.cards.values()
                        if card.code != 57728570 and card.type == 0x4
                        and card.name.lower().startswith('crush card virus')
                        and 'anime' not in card.name.lower() and 'manga' not in card.name.lower()
                        and ('3rd turn' in card.description.lower() or 'third turn' in card.description.lower()
                             or '3 turns' in card.description.lower())
                        and resources.script_bytes(card.script_name) is not None]
    return min(crush_candidates, default=None)


def historical_main(deck,resources,crush=None):
    if 57728570 not in deck:
        return list(deck)
    if crush is None:
        crush=historical_crush_id(resources)
    if crush is None:
        raise ValueError("The installed card database has no supported pre-errata Crush Card Virus script.")
    return [crush if code==57728570 else code for code in deck]


def make_decks(names, resources, rng):
    decks = []
    extra_decks = []
    cards = {}
    shuffle = {name: Random(rng.getrandbits(64)) for name in sorted(set(names))}
    pre_errata_crush = historical_crush_id(resources)
    for name in names:
        if name in IMPORTED:
            entry = IMPORTED[name]
            validate_deck([entry[k] for k in ('main', 'extra', 'side')], resources)
            deck, extra = list(entry['main']), list(entry['extra'])
            shuffle[name].shuffle(deck)
            for code in deck + extra:
                card = resources.cards[code]
                cards[code] = Card(code, card.attack, card.defense, card.level & 0xFF)
            decks.append(deck)
            extra_decks.append(extra)
            continue
        if name in KAIBA_DECKS:
            deck = list(KAIBA_DECKS[name][2])
        elif name in YUGI_DECKS:
            deck = list(YUGI_DECKS[name][2])
        else:
            codes = DECK_LISTS[name]
            deck = [code for code in codes[:-1] for _ in range(3)] + [codes[-1]]
            deck[-2] = DARK_MAGICIAN
            deck[-5:-3] = (HANE_HANE, MAN_EATER_BUG)
            deck[-10:-7] = [POT_OF_GREED] * 3
            if name == "balanced":
                deck[-7:-5] = (RAIGEKI, SWORD_OF_DEEP_SEATED)
                deck[deck.index(76812113)] = SANGAN  # Harpie Lady
                deck[deck.index(76812113)] = BARREL_DRAGON
                deck[deck.index(76812113)] = PREMATURE_BURIAL
                deck[deck.index(5434080)] = WITCH_OF_THE_BLACK_FOREST  # Headless Knight
                deck[deck.index(5434080)] = THE_FORCEFUL_SENTRY
                deck[deck.index(5434080)] = ANCIENT_FOREST
                deck[deck.index(68516705)] = BIG_EYE
                deck[deck.index(23771716)] = KURIBOH
                deck[deck.index(48305365)] = ROBBIN_GOBLIN
                deck[deck.index(15025844)] = MAUSOLEUM_OF_THE_EMPEROR
                deck[deck.index(13039848)] = NOBLEMAN_OF_CROSSOUT
                deck[deck.index(13039848)] = NOBLEMAN_OF_EXTERMINATION
                deck[deck.index(75953262)] = PRE_ERRATA_RING_OF_DESTRUCTION
                deck[deck.index(48305365)] = PRE_ERRATA_RING_OF_DESTRUCTION  # Axe Raider
                deck[deck.index(75953262)] = SHARE_THE_PAIN  # Warrior Dai Grepher
                deck[deck.index(48305365)] = ANCIENT_LAMP  # Axe Raider
                for original, replacement in zip((7359741, 23771716, 97590747, 13039848),
                                                  (BAZOO_THE_SOUL_EATER, ROYAL_DECREE, GIANT_TRUNADE, None)):
                    if replacement is None:
                        deck.remove(original)
                    else:
                        deck[deck.index(original)] = replacement
                deck[deck.index(7359741)] = MALEVOLENT_NUZZLER  # Mechanicalchaser
                deck[deck.index(97590747)] = NEEDLE_WORM  # La Jinn
                deck.append(SORCIERE_DE_FLEUR)
                deck.append(INJECTION_FAIRY_LILY)
                deck.extend((CYBER_JAR, YAMI, DNA_SURGERY, CHAIN_DESTRUCTION, GRACEFUL_DICE, WABOKU))
                if pre_errata_crush is not None:
                    deck.append(pre_errata_crush)
                deck.extend((MAGIC_ARM_SHIELD, MARSHMALLON, MAGIC_JAMMER))
                deck.extend((7359741, 7359741))
                removed = {INJECTION_FAIRY_LILY, GRACEFUL_DICE, SORCIERE_DE_FLEUR,
                           DARK_MAGICIAN, MALEVOLENT_NUZZLER}
                deck = [code for code in deck if code not in removed]
        if name in KAIBA_DECKS or name in YUGI_DECKS:
            deck = historical_main(deck, resources, pre_errata_crush)
            extra = list((KAIBA_DECKS if name in KAIBA_DECKS else YUGI_DECKS)[name][3])
            # Editable built-in lists obey the same rules as imported decks,
            # not the fixed size/copy/type assertions for generated fixtures.
            validate_deck([deck, extra, []], resources)
            shuffle[name].shuffle(deck)
            for code in deck + extra:
                card = resources.cards[code]
                cards[code] = Card(code, card.attack, card.defense, card.level & 0xFF)
            decks.append(deck)
            extra_decks.append(extra)
            continue
        expected_size = 47 + int(pre_errata_crush is not None) if name == "balanced" else 40
        if len(deck) != expected_size or max(Counter(deck).values()) > 3:
            raise RuntimeError(f"Invalid {name} fixture deck size or copy count.")
        shuffle[name].shuffle(deck)
        for code in deck:
            card = resources.cards.get(code)
            if card is None:
                raise ValueError(f"{name}: Main Deck card {code} is missing from the installed card database.")
            valid_type = (card.type == 0x2 if code in (
                              POT_OF_GREED, RAIGEKI, GIANT_TRUNADE, THE_FORCEFUL_SENTRY, NOBLEMAN_OF_CROSSOUT,
                              NOBLEMAN_OF_EXTERMINATION, SHARE_THE_PAIN)
                          else
                          (card.type == 0x11 or code in SCRIPTED_MONSTERS) and 1 <= card.level <= 7)
            if code in (SWORD_OF_DEEP_SEATED, PREMATURE_BURIAL, MALEVOLENT_NUZZLER):
                valid_type = card.type == 0x40002
            if code == GRACEFUL_DICE:
                valid_type = card.type == 0x10002
            if code in (RING_OF_DESTRUCTION, PRE_ERRATA_RING_OF_DESTRUCTION, METALMORPH, CHAIN_DESTRUCTION, WABOKU, MAGIC_ARM_SHIELD, pre_errata_crush):
                valid_type = card.type == 0x4
            if code == MAGIC_JAMMER:
                valid_type = card.type == 0x100004
            if code in (ROBBIN_GOBLIN, ROYAL_DECREE, SPELLBINDING_CIRCLE, DNA_SURGERY):
                valid_type = card.type == 0x20004
            if code in (SORCIERE_DE_FLEUR, RED_EYES_BLACK_METAL_DRAGON):
                valid_type = bool(card.type & 0x1) and card.level == 8
            if code == THE_MASKED_BEAST:
                valid_type = bool(card.type & 0x81 == 0x81) and card.level == 8
            if code in (CURSE_OF_THE_MASKED_BEAST, METEONIS_DRYTRON):
                valid_type = card.type == 0x82
            if code == GATE_GUARDIAN:
                valid_type = bool(card.type & 0x1)
            if name in KAIBA_DECKS or name in YUGI_DECKS:
                valid_type = bool(card.type & 0x7) and not bool(card.type & TYPE_FUSION)
            if code == YELLOW_LUSTER_SHIELD:
                valid_type = card.type == 0x20002
            if code in (ANCIENT_FOREST, MAUSOLEUM_OF_THE_EMPEROR, YAMI):
                valid_type = card.type == (TYPE_FIELD | 0x2)
            # These aliases deliberately share a name with their corresponding original card.
            valid_region = card.ot & 3 or code in (PRE_ERRATA_RING_OF_DESTRUCTION, PRE_ERRATA_IMPERIAL_ORDER, pre_errata_crush)
            # Imported PoC lists can use legitimate alternate-print passcodes.
            # Keep their original IDs for artwork and deck composition, but
            # validate the alias target rather than rejecting every alias.
            valid_alias = not card.alias or code in (PRE_ERRATA_RING_OF_DESTRUCTION, pre_errata_crush)
            if name in KAIBA_DECKS or name in YUGI_DECKS:
                original = resources.cards.get(card.alias)
                if original is not None and original.code != code:
                    valid_alias = bool(original.ot & 3) and original.type == card.type
            if not valid_type or not valid_region or not valid_alias:
                raise RuntimeError(
                    f"Invalid card for {name}: {card.name} (code={code}, "
                    f"type={card.type:#x}, ot={card.ot:#x}, alias={card.alias}, "
                    f"valid_type={valid_type}, valid_region={bool(valid_region)}, "
                    f"valid_alias={valid_alias}).")
            if card.type != 0x11 and resources.script_bytes(card.script_name) is None:
                raise RuntimeError(f"Missing effect script for {card.name}.")
            cards[code] = Card(code, card.attack, card.defense, card.level)
        decks.append(deck)
        extra = (KAIBA_DECKS[name][3] if name in KAIBA_DECKS else YUGI_DECKS[name][3] if name in YUGI_DECKS
                 else EXTRA_DECK_LISTS.get(name, ()))
        for code in extra:
            card = resources.cards.get(code)
            if card is None:
                raise ValueError(f"{name}: Extra Deck card {code} is missing from the installed card database.")
            if not resources.script_bytes(card.script_name):
                raise RuntimeError(f"Missing effect script for {card.name}.")
            cards[code] = Card(code, card.attack, card.defense, card.level & 0xFF)
        extra_decks.append(extra)
    return decks, extra_decks, cards


def play_match(core, resources, names, shuffle_seed, trace):
    decks, extra_decks, cards = make_decks(names, resources, Random(shuffle_seed))
    trace.update(decks=names, decks_top_first=decks, extra_decks=extra_decks, seed=SEED, shuffle_seed=shuffle_seed,
                 decisions=[], responses=0, action_counts={})
    counts = Counter()
    state = NormalMonsterState(cards)
    pending_tribute = False
    with Duel(core, resources, SEED) as duel:
        for player, deck in enumerate(decks):
            for code in reversed(deck):
                duel.add(player, code)
            for code in reversed(extra_decks[player]):
                duel.add(player, code, LOCATION_EXTRA)
            if core.count(duel.handle, player, LOCATION_DECK) != len(deck):
                raise RuntimeError(f"Incomplete deck for player {player}.")
        core.start(duel.handle)
        for _ in range(12000):
            status, data = duel.process()
            batch = list(messages(data))
            for kind, body in batch:
                if kind == RETRY:
                    raise RuntimeError(f"The engine rejected the last response: {trace.get('last_response')}.")
                if kind == WIN:
                    winner, reason = unpack("<BB", body)
                    trace["result"] = dict(winner=winner, reason=reason, turns=state.turn, life=state.life)
                    return
                state.record(kind, body)
            if status == AWAITING and batch:
                kind, body = batch[-1]
                try:
                    player, actions = decode_prompt(kind, body)
                except (RuntimeError, StructError) as error:
                    raise RuntimeError(f"Unsupported or malformed Beatdown prompt {kind}.") from error
                if actions and actions[0].label == "sort_chain":
                    response = actions[0].response
                    core.respond(duel.handle, response, len(response))
                    continue
                if kind == BATTLE:
                    state.attacker = None
                if kind in (IDLE, BATTLE):
                    pending_tribute = False
                view = state.observe(player)
                for seat in (0, 1):
                    if kind != CHAIN and len(state.hands[seat]) != core.count(duel.handle, seat, LOCATION_HAND):
                        raise RuntimeError(f"Hand count drift for player {seat} on turn {state.turn}.")
                choices = scoped_choices(view, player, actions, pending_tribute,
                                         state.selection_hints.pop(player, None), state.cards, resources.cards)
                ranked = sorted(score_choices(view, choices),
                                key=lambda option: (option.score, -(option.choice.slot or 0)),
                                reverse=True)
                if not ranked:
                    raise RuntimeError(f"No strategy for prompt {kind} with {choices!r}.")
                best = ranked[0].choice
                response = action_response(actions[best.index], best.slots)
                if best.action == "attack":
                    state.attacker = (player, best.slot)
                label = best.action
                if label == "normal_summon" and best.card.level > 4:
                    label = "tribute_summon"
                    pending_tribute = True
                counts[label] += 1
                trace["action_counts"] = dict(counts)
                trace["responses"] += 1
                trace["last_response"] = dict(turn=state.turn, player=player, prompt=kind,
                                              action=label, response=response.hex())
                if len(ranked) > 1 or best.action != "pass_chain":
                    trace["decisions"].append(
                        dict(trace["last_response"], observation=asdict(view),
                             position=round(evaluate_position(view), 3), winning=is_winning(view),
                             selected=best.index, offered=[asdict(choice) for choice in choices],
                             scores=[dict(index=item.choice.index, score=round(item.score, 3),
                                          contributions=item.contributions) for item in ranked])
                    )
                core.respond(duel.handle, response, len(response))
            elif status != CONTINUE:
                raise RuntimeError(f"Beatdown duel stopped without a result (status {status}).")
    raise RuntimeError("Beatdown duel exceeded the processing limit.")


def run_beatdown(core, resources, seed, trace):
    trace["matches"] = matches = []
    for index, names in enumerate(MATCHUPS):
        match = {}
        matches.append(match)
        play_match(core, resources, names, seed + index // 2, match)

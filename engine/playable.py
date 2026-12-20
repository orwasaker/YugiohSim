"""One human seat and one Beatdown seat, backed by the authoritative duel."""

from collections import Counter, deque
from pathlib import Path
from random import Random
from struct import iter_unpack, unpack, unpack_from

from ai.decks.beatdown import BARREL_DRAGON, FLIP_MONSTERS, score_choices
from ai.observation import Card
from ai.decision_log import DecisionLog
from dataclasses import replace
from ai.decks.early_era import score_choices as score_early, utility
from ai.early_effects import hand_value
from ai.early_rules import best_discards, RULE_PILOTS, TWO_PRONGED, FLIP_REMOVAL
from ai.early_defense import pronged_exchange
from ai.shared_decisions import apply_shared_preferences
from ai.exodia import EXODIA, EXODIA_PROFILE, bias_exodia_order

from .beatdown_match import (
    BIG_EYE, DECK_LISTS, DRAW, FACE_UP, FLIP_SUMMONING, HINT, IN_ATTACK, MOVE, POS_CHANGE, SHUFFLE_HAND, NormalMonsterState,
    FUSION_MATERIAL_HINT, RELEASE_SELECTION_HINT, SHARE_THE_PAIN, TYPE_FUSION, make_decks, scoped_choices, historical_main,
)
from .core import (
    AWAITING, CONTINUE, Duel, LOCATION_DECK, LOCATION_EXTRA, LOCATION_GRAVE, LOCATION_HAND,
    LOCATION_MZONE, LOCATION_REMOVED, LOCATION_SZONE,
)
from .smoke_duel import (
    ANNOUNCE_NUMBER, BATTLE, CHAIN, DAMAGE, IDLE, NEW_TURN, PAY_LPCOST, RECOVER, LPUPDATE, RETRY, WIN,
    PLACE, SELECT_CARD, SELECT_POSITION, SELECT_UNSELECT, SELECT_SUM, SORT_CHAIN, YES_NO,
    action_response, decode_prompt, messages, sum_combinations,
)
from .resources import ANIME_MANGA_FLAG, IMPERIAL_ORDER_PRINTS, TYPE_FIELD, CUSTOM_CARD_CODE
from .hand_presentation import HumanHandOrder
from .stat_presentation import order_equip_stat_events
from .yugi_deck import YUGI_DECK_ID, YUGI_DECKS
from .deck_storage import read_entries, builtin_decks
from .ydke_decks import IMPORTED
from .kaiba_decks import KAIBA_DECKS


CONFIRM_DECK_TOP, CONFIRM_CARDS, SHUFFLE_DECK, REVERSE_DECK, DECK_TOP = 30, 31, 32, 37, 38
NEW_PHASE = 41
CHAINING, CHAIN_SOLVING, CHAIN_END, BECOME_TARGET, EQUIP = 70, 72, 74, 83, 93
CHAIN_SOLVED, CHAIN_NEGATED, CHAIN_DISABLED = 73, 75, 76
RANDOM_SELECTED = 81
TOSS_COIN, TOSS_DICE = 130, 131
CARD_HINT, HINT_TURN_COUNTER = 160, 1
SWORDS_OF_REVEALING_LIGHT = 72302403
FIELD_SLOT = 5
TARGET_ACTIONS = {"effect_target", "equip_target", "effect_group", "grave_target"}
ATTACK = 110
BATTLE_ATTACK_DISABLED = 112
BATTLE_RESULT, DAMAGE_STEP_START, DAMAGE_STEP_END = 111, 113, 114
HINT_EVENT, HINT_MESSAGE, DAMAGE_CALCULATION_HINT = 1, 2, 42
BATTLE_RESOLVED_HINT = 43
ATTACK_REPLAY_QUESTION, ATTACK_TARGET_HINT = 30, 549
DAMAGE_PREVIEW_TAG = 0x5953440000000000
BATTLE_DAMAGE_TAG = 0x5953450000000000
REASON_DESTROY = 0x1
REASON_RELEASE = 0x2
REASON_BATTLE = 0x20
REASON_EFFECT = 0x40
REASON_LOST_TARGET = 0x200
REASON_DISCARD = 0x4000
REASON_COST = 0x80
REASON_SPSUMMON = 0x800
REASON_FUSION_MATERIAL = 0x40008
TYPE_FLIP = 0x200000
TYPE_UNION = 0x400
COCOON_OF_EVOLUTION = 40240595
MONSTER_RACES = (
    "Warrior", "Spellcaster", "Fairy", "Fiend", "Zombie", "Machine", "Aqua", "Pyro",
    "Rock", "Winged Beast", "Plant", "Insect", "Thunder", "Dragon", "Beast", "Beast-Warrior",
    "Dinosaur", "Fish", "Sea Serpent", "Reptile", "Psychic", "Divine-Beast", "Creator God",
    "Wyrm", "Cyberse", "Illusion", "Cyborg", "Magical Knight", "High Dragon", "Omega Psychic",
    "Celestial Warrior", "Galaxy",
)
MONSTER_TYPES = (
    (0x40, "Fusion"), (0x80, "Ritual"), (0x2000, "Synchro"), (0x800000, "Xyz"),
    (0x1000000, "Pendulum"), (0x4000000, "Link"), (0x200, "Spirit"), (0x400, "Union"),
    (0x800, "Gemini"), (0x400000, "Toon"), (TYPE_FLIP, "Flip"), (0x20, "Effect"),
    (0x1000, "Tuner"), (0x4000, "Token"), (0x8000, "Maximum"),
)


def card_type_line(flags: int, race: int) -> str:
    if flags & 0x1:
        parts = [name for index, name in enumerate(MONSTER_RACES) if race & (1 << index)]
        if race & 0x4000000000000000:
            parts.append("Yokai")
        parts.extend(name for mask, name in MONSTER_TYPES if flags & mask)
        return "/".join(parts) or "Monster"
    subtype = next((name for mask, name in ((0x10000, "Quick-Play"), (0x20000, "Continuous"),
                                            (0x40000, "Equip"), (0x80000, "Field"), (0x80, "Ritual"),
                                            (0x100000, "Counter")) if flags & mask), "")
    base = "Trap" if flags & 0x4 else "Spell" if flags & 0x2 else "Card"
    return f"{base}/{subtype}" if subtype else base


PHASES = {
    1: ("draw", "Draw Phase"), 2: ("standby", "Standby Phase"),
    4: ("main", "Main Phase 1"), 8: ("battle", "Battle Phase"),
    16: ("battle", "Battle Phase"), 32: ("battle", "Battle Phase"),
    64: ("battle", "Damage Step"), 128: ("battle", "Battle Phase"),
    256: ("main2", "Main Phase 2"), 512: ("end", "End Phase"),
}
HOUSE_RULES = ("draw_two", "normal_two", "grave_tribute", "generic", "stat_fusion")
GRAVE_TRIBUTE_PROCEDURE = 0x5953500000000001
GRAVE_TRIBUTE_HINT = 0x5953500000000002

PRESENT_ACTIONS = {
    "normal_summon", "set_monster", "activate", "set_spell_trap", "reposition", "attack", "battle_phase", "main_phase_2",
    "end_phase", "place", "attack_target", "effect_target", "discard", "discard_group", "tribute", "tribute_group", "untribute",
    "finish_selection", "effect_summon_target", "select_sum", "ritual_target", "select_group", "select_toggle", "unselect_toggle", "fusion_target",
    "cancel_selection", "yes", "no", "coin_heads", "coin_tails",
    "special_summon", "summon_attack", "summon_defense", "summon_set_attack", "summon_set_defense",
    "debug_enable", "debug_disable", "debug_deck", "debug_grave", "debug_take_card",
    "debug_close_pile", "debug_coin_heads", "debug_coin_tails", "add_random_spell_trap",
    "shuffle_grave_banish_to_deck",
    "effect_group", "grave_target", "equip_target", "search_card", "hand_to_deck_target", "hand_to_deck_group", "opponent_hand_target",
    "announce_race", "announce_number", "sort_deck", "select_option",
}
TRAINING_DECK_INFO = {
    "attack": ("Heavy Assault", "High-ATK monsters keep the pressure on."),
    "balanced": ("Vanguard", "Strong attackers backed by dependable defenders."),
    "defense": ("Iron Guard", "Durable defenders buy time for a stronger attacker."),
}
DECK_INFO=dict(TRAINING_DECK_INFO)

def refresh_builtin_catalog():
    entries=read_entries()
    KAIBA_DECKS.clear()
    KAIBA_DECKS.update(builtin_decks("kaiba",entries))
    YUGI_DECKS.clear()
    YUGI_DECKS.update(builtin_decks("yugi",entries))
    DECK_INFO.clear()
    DECK_INFO.update(TRAINING_DECK_INFO)
    DECK_INFO.update({key:(entry[0],entry[1]) for key,entry in (*KAIBA_DECKS.items(),*YUGI_DECKS.items())})
    return entries

refresh_builtin_catalog()

def deck_menu(*, include_trunk_decks=False):
    entries=refresh_builtin_catalog()
    return [{"id":key,"name":name,"description":description,"opponent_allowed":True,
             "folder":entries[key]["folder"] if key in entries else ["Training"],
             "main_count":len(entries[key]["main"]) if key in entries else 40,
             "extra_count":len(entries[key]["extra"]) if key in entries else 0}
            for key,(name,description) in DECK_INFO.items()]+[
                {"id":key,"name":entry["name"],
                 "description":entry.get("description") or f"Imported YDKE · {len(entry['main'])} Main / {len(entry['extra'])} Extra / {len(entry['side'])} Side",
                 "opponent_allowed":entry["kind"] != "wc2004","wc2004_trunk":entry["kind"] == "wc2004",
                 "folder":entry.get("folder",[]),"main_count":len(entry["main"]),
                 "extra_count":len(entry["extra"])}
                for key,entry in IMPORTED.items() if include_trunk_decks or entry["kind"] != "wc2004"]


def outside_spell_trap_pool(resources):
    codes = set()
    for entry in read_entries().values():
        if entry["kind"] in ("kaiba", "yugi"):
            for section in ("main", "extra", "side"):
                codes.update(historical_main(entry[section], resources))
    return tuple(sorted(code for code in codes
                        if code in resources.cards and resources.cards[code].type & 6))


def construction_owned_codes(resources):
    """Use the local deck library as the ownership source."""
    entries = read_entries()
    codes = {code for entry in entries.values() if entry["kind"] != "wc2004"
             for section in ("main", "extra", "side") for code in entry[section]}
    mains, extras, _ = make_decks(tuple(TRAINING_DECK_INFO), resources, Random(0))
    codes.update(code for deck in (*mains, *extras) for code in deck)
    codes.add(CUSTOM_CARD_CODE)
    return codes


def construction_card(resources, code):
    card = resources.cards.get(code)
    if card is None:
        details = {"id": code, "name": f"Unknown card {code}", "description": "Card missing from the installed database.",
                   "image": "", "type_flags": 0, "type_line": "Unknown"}
    else:
        details = {"id": code, "name": card.name, "description": card.description,
                   "attack": card.attack, "defense": card.defense, "level": card.level & 0xFF,
                   "left_scale": (card.level >> 24) & 0xFF, "right_scale": (card.level >> 16) & 0xFF,
                   "image": resources.card_image(code),
                   "artwork_selected": resources.artwork.selected_path(code) is not None,
                   "anime_manga": bool(getattr(card, "ot", 0) & ANIME_MANGA_FLAG),
                   "attribute": getattr(card, "attribute", 0), "race": card.race,
                   "type_flags": card.type, "type_line": card_type_line(card.type, card.race)}
    return details


def deck_contents(resources, key):
    if not isinstance(key, str):
        raise ValueError("Choose an available deck.")
    if key in IMPORTED:
        entry = IMPORTED[key]
        name, main, extra = entry["name"], entry["main"], entry["extra"]
    elif key in KAIBA_DECKS or key in YUGI_DECKS:
        name, _, main, extra = (KAIBA_DECKS if key in KAIBA_DECKS else YUGI_DECKS)[key]
        main=historical_main(main,resources)
    elif key in TRAINING_DECK_INFO:
        name = TRAINING_DECK_INFO[key][0]
        # The training fixtures contain generated substitutions, including
        # an optional historical Crush Card Virus. Match actual duel contents.
        mains, extras, _ = make_decks((key,), resources, Random(0))
        main, extra = sorted(mains[0]), extras[0]
    else:
        raise ValueError("Choose an available deck.")

    return name, main, extra


def deck_view(resources, key):
    """Read-only deck contents, using the same artwork catalog as the duel."""
    if key == "":
        return {"type": "deck_view", "id": "", "name": "New Trunk Deck",
                "can_overwrite": False, "main": [], "extra": [], "side": [], "wc2004_trunk": True}
    name, main, extra = deck_contents(resources, key)

    def section(codes):
        # Keep duplicate copies adjacent, with monsters, Spells and Traps grouped.
        counts = Counter(codes)
        def category(code):
            card = resources.cards.get(code)
            flags = card.type if card is not None else 0
            return 0 if flags & 1 else 1 if flags & 2 else 2 if flags & 4 else 3
        result = []
        for code in sorted(counts, key=category):
            details = construction_card(resources, code)
            result.extend(details.copy() for _ in range(counts[code]))
        return result

    return {"type": "deck_view", "id": key, "name": name,
            "wc2004_trunk": IMPORTED.get(key, {}).get("kind") == "wc2004",
            "can_overwrite": key in read_entries(),
            "main": section(main), "extra": section(extra),
            "side": section(IMPORTED[key].get("side", []) if key in IMPORTED else read_entries().get(key, {}).get("side", []))}


class PlayableDuel:
    def __init__(self, core, resources, decks, seed, *, self_play=False, log_dir=None, detailed=True, policies=None, classic_field_spells=True, house_rules=None):
        player_deck, opposing_deck = decks
        if any(key not in DECK_INFO and key not in IMPORTED for key in decks):
            raise ValueError("Choose an available deck for each side.")
        self.core = core
        self.resources = resources
        self.deck_labels = [IMPORTED[key]['name'] if key in IMPORTED else DECK_INFO[key][0] for key in decks]
        self.opponent_deck = opposing_deck
        self.self_play = self_play
        self.classic_field_spells = bool(classic_field_spells)
        self.house_rules = {rule: not self_play and bool((house_rules or {}).get(rule)) for rule in HOUSE_RULES}
        self.native_house_rules = self.house_rules.copy()
        self.house_rules_revision = 0
        self.outside_card_rng = Random(seed ^ 0x59530041)
        self.outside_cards = () if self_play else outside_spell_trap_pool(resources)
        self.outside_card_in_transit = None
        self.grave_tribute_prompt = False
        self.ai_profiles = tuple(decks)
        self.ai_policies = tuple(policies or ("current", "current"))
        if any(policy not in ("current", "beatdown") for policy in self.ai_policies):
            raise ValueError("Unknown AI policy.")
        self.detailed_ai_logs = detailed
        self.decision_log = DecisionLog(opposing_deck, directory=log_dir, player=1 if self_play else None)
        self.decision_logs = (DecisionLog(player_deck, directory=log_dir, player=0) if self_play else None,
                              self.decision_log)
        self.ai_stolen_slots = set()
        self.ai_equipped_control_slots = set()
        self.ai_plan_intents = [{}, {}]
        self.ai_battle_allowed = [False,False]
        self.ai_lingering_roar = set()
        self.ai_lingering_waboku = set()
        self.ai_relinquished_used = set()
        self.forced_prompt_counts = Counter()
        orders, extra_decks, cards = make_decks(decks, resources, Random(seed))
        # Single-player Set #4 CPU only. Keep ordinary human shuffles and
        # self-play benchmarks unbiased. Use a separate deterministic RNG.
        if not self_play and opposing_deck == EXODIA_PROFILE and self.ai_policies[1] == "current":
            orders[1] = bias_exodia_order(orders[1], Random(seed ^ 0x45584F444941))
        self.ai_exodia_decks = tuple(EXODIA.issubset(order) for order in orders)
        self.deck_orders = tuple(tuple(order) for order in orders)
        self.initial_extra_decks = tuple(tuple(order) for order in extra_decks)
        self.state = NormalMonsterState(cards)
        self.ai_extra_by_seat = [tuple(cards[code] for code in extra) for extra in extra_decks]
        self.human_hand_order = HumanHandOrder()
        self.field_asset_queue = [resources.field_asset_card(code) for code in sorted(cards)
                                  if resources.cards[code].type & TYPE_FIELD]
        engine_rng = Random(seed)
        self.duel = Duel(core, resources, tuple(engine_rng.getrandbits(64) for _ in range(4)),
                         classic_field_spells=self.classic_field_spells)
        self.turn_player = 0
        self.phase = ("", "Duel in progress")
        self.announced_phase = None
        self.pending_tribute = False
        self.pending_tribute_code = 0
        self.activating_code = None
        self.deferred_tribute = None
        self.deferred_native_prompt = None
        self.special_summon_pending = False
        self.summon_tribute_picks = []
        self.identifier = 0
        self.frames_processed = 0
        self.waiting = None
        self.result = None
        self.debug_mode = False
        self.native_debug_mode = False
        self.events = deque(maxlen=30)
        self.visual_events = []
        self.spells = ({}, {})
        self.swords_counters = {}
        self.ai_wave_motion_turns = {}
        self.ai_wave_motion_standby = None
        self.announced_races = {}
        self.backrow_set_turn = {}
        self.normal_placements = set()
        self.last_normal_summon = None
        self.attacked_slots = set()
        self.attack_ready = []
        self.battle_survivors = set()
        self.battle_defeats = set()
        self.battle_source = None
        self.battle_target = None
        self.confirmed_battle_damage = {}
        self.in_damage_step = False
        self.defender_sweep = None
        self.defender_sweep_index = 0
        self.after_battle_damage = False
        self.stat_relationships = set()
        self.damage_calculation = False
        self.pending_battle_damage = {}
        self.previewed_battle_damage = set()
        self.pending_hand_additions = ({}, {})
        self.deferred_equip_activations = {}
        self.equip_activation_offer = None
        self.equip_preview = None
        self.resolving_chain_id = None
        self.position_locks = set()
        self.hand_activations = set()
        self.confirmed_targets = set()
        self.ai_capabilities = {}
        self.ai_disabled_backrow = set()
        self.ai_optional_repeats = Counter()
        self.ai_pending_gate_links = {}
        self.presentation_stats = {}
        self.presentation_base_stats = {}
        self.pending_attack_costs = []
        self.attack_cost_source = None
        self.ai_battle_protection = set()
        self.ai_attack_locks = set()
        self.ai_extra_tributes = set()
        self.crush_initial_links = set()
        self.crush_watches = {}
        self.crush_draws = {}
        self.crush_field_checked = set()
        self.resolving_chain = False
        self.effect_resolution = 0
        self.chain_spell_sources = {}
        self.chain_origins = {}
        self.chain_visual_links = {}
        self.ai_pronged_commitments = {}
        self.ai_pronged_plans = {}
        self.ai_pronged_selecting = None
        self.ai_removal_targets = set()
        self.ai_backrow_commitments = {}
        self.ai_backrow_pending = None
        self.ai_lock_commitments = {}
        self.ai_lock_pending = None
        self.ai_finished_defense_links = set()
        # Known pieces taken out of an AI's own hand by control/exchange.
        self.ai_exodia_transferred = (set(),set())
        self.chain_presented = False
        self.resolving_origin = None
        self.resolving_code = None
        self.coin_calls = {}
        self.resolving_spell = None
        self.negated_chains = set()
        self.activated_fields = {}
        self.field_scene = 0
        self.new_field = None
        self.chain_equips = []
        self.backrow_arrivals = {}
        self.revived_slots = set()
        self.ai_reborn_slots = set()
        self.ai_reborn_target = None
        self.decks_reversed = False
        self.visible_deck_cards = ({}, {})
        self.cyber_revealed = [None, None]
        self.returned_hand_seats = set()
        self.returning_spell_sources = set()
        self.revealed_hands = ({}, {})
        self.deck_sizes = [len(deck) for deck in orders]
        self.ai_deck_counts = [Counter(deck) for deck in orders]
        self.banished = ([], [])
        self.descriptions = {}
        self.fusion = None
        self.ritual = None
        self.fusion_material_prompt = False
        self.fusion_graves = ([], [])
        self.duel.__enter__()
        try:
            # Do not register human-only debug commands in self-play.
            scripts=("duel_presentation.lua",) if self.self_play else ("duel_debug.lua","duel_presentation.lua")
            for name in scripts:
                script = Path(__file__).with_name(name).read_bytes()
                if not self.core.load_script(self.duel.handle, script, len(script), name.encode("ascii")):
                    raise RuntimeError(f"Could not load {name}.")
            if not self.self_play:
                options = ", ".join(f"{key} = {str(value).lower()}" for key, value in self.house_rules.items())
                script = f"YugiohSimHouseRules = {{{options}}}\n".encode("ascii")
                # Original printed levels for named Fusion material checks.
                levels = ",".join(f"[{code}]={card.level & 0xFF}"
                                  for code, card in resources.cards.items()
                                  if card.type & 1 and not card.type & (0x800000 | 0x4000000)
                                  and 1 <= (card.level & 0xFF) <= 12)
                script += f"local YugiohSimFusionLevels = {{{levels}}}\n".encode("ascii")
                # Include alternate print IDs for the five named house-rule monsters.
                special_names = {
                    "metalzoa": "metal", "red-eyes black metal dragon": "metal",
                    "gate guardian": "guardian", "great moth": "moth",
                    "perfectly ultimate great moth": "ultimate_moth",
                }
                special_ids = ",".join(
                    f'[{code}]="{special_names[card.name.casefold()]}"'
                    for code, card in resources.cards.items()
                    if card.type & 1 and card.name.casefold() in special_names)
                script += f"local YugiohSimSpecialRules = {{{special_ids}}}\n".encode("ascii")
                script += Path(__file__).with_name("duel_house_rules.lua").read_bytes()
                if not self.core.load_script(self.duel.handle, script, len(script), b"duel_house_rules.lua"):
                    raise RuntimeError("Could not load duel house rules.")
            self.duel.check_errors()
            for player, deck in enumerate(orders):
                for code in reversed(deck):
                    self.duel.add(player, code)
                for code in reversed(extra_decks[player]):
                    self.duel.add(player, code, LOCATION_EXTRA)
                if self.count(player, LOCATION_DECK) != len(deck):
                    raise RuntimeError("The engine did not receive a complete deck.")
            self.core.start(self.duel.handle)
        except BaseException:
            self.close()
            raise

    def close(self):
        self.duel.close()

    def count(self, player, location):
        return self.core.count(self.duel.handle, player, location)

    def stamp_hand_events(self, before, after):
        # Keep the original dictionaries native-indexed for the engine adapter;
        # their visible copies are translated only when publishing a snapshot.
        for event in self.visual_events:
            if "_human_hand_before" not in event:
                event["_human_hand_before"] = before
                event["_human_hand_after"] = after

    def human_hand_token(self, location):
        if location is not None and tuple(location[:2]) == (0, LOCATION_HAND):
            return HumanHandOrder.token_at(self.human_hand_order.native, location[2])
        return None

    def record(self, kind, body):
        before = self.human_hand_order.snapshot()
        own_shuffle = kind == SHUFFLE_HAND and body[0] == 0
        old_codes = [card.code for card in self.state.hands[0]] if own_shuffle else ()
        self.record_engine_message(kind, body)
        new_codes = [card.code for card in self.state.hands[0]] if own_shuffle else ()
        self.human_hand_order.record(kind, body, old_codes, new_codes)
        after = self.human_hand_order.snapshot()
        if len(after) != len(self.state.hands[0]):
            raise RuntimeError("Displayed hand order disagrees with the tracked native hand size.")
        self.stamp_hand_events(before, after)

    def record_engine_message(self, kind, body):
        state = self.state
        if kind == RETRY:
            raise RuntimeError("The engine rejected the selected response.")
        if kind == WIN:
            for seat in (0, 1):
                self.conceal_hand(seat)
            winner, reason = unpack("<BB", body)
            self.result = {"winner": winner if winner < 2 else None, "reason": reason}
            return
        grave_departure = None
        if kind == MOVE:
            move = unpack("<IBBIIBBIII", body)
            code, old_player, old_location, slot, _, player, location, new_slot, _, reason = move
            self.ensure_tracked_card(code)
            used_for_fusion = (reason & REASON_FUSION_MATERIAL) == REASON_FUSION_MATERIAL
            if used_for_fusion and self.fusion is not None and not self.fusion.get("marks_cleared"):
                self.fusion["marks_cleared"] = True
                self.visual_events.append({"type": "fusion_marks_out", "player": self.fusion["player"],
                                           "locations": [target for target, _ in self.fusion["selected"]],
                                           "_human_hand_tokens": self.fusion.get("hand_tokens", {}).copy()})
            was_material = self.fusion_graves[old_player].pop(slot) if old_location == LOCATION_GRAVE else False
            if location == LOCATION_GRAVE:
                self.fusion_graves[player].insert(new_slot, used_for_fusion or
                                                 (old_location == LOCATION_GRAVE and was_material))
            if old_location == LOCATION_GRAVE and (player, location, new_slot) != (old_player, old_location, slot):
                grave_departure = self.record_grave_rise(old_player, code, slot)
        if kind == MOVE and self.resolving_chain_id in self.crush_initial_links and reason & REASON_DESTROY:
            self.record_crush_field_checks(self.resolving_origin[0])
        previous_lp = tuple(state.life) if kind == LPUPDATE else None
        if kind == DRAW:
            for code, _ in iter_unpack("<II", body[5:]):
                self.ensure_tracked_card(code)
        elif kind == SHUFFLE_HAND:
            for (code,) in iter_unpack("<I", body[5:]):
                self.ensure_tracked_card(code)
        state.record(kind, body)
        if kind == MOVE:
            # Track newly added instances by native hand index, including
            # inserts/removals before a later grouped CONFIRM_CARDS message.
            if old_location == LOCATION_HAND:
                pending = self.pending_hand_additions[old_player]
                shifted = {i - (i > slot): entry for i, entry in pending.items() if i != slot}
                pending.clear()
                pending.update(shifted)
            if location == LOCATION_HAND:
                pending = self.pending_hand_additions[player]
                shifted = {i + (i >= new_slot): entry for i, entry in pending.items()}
                pending.clear()
                pending.update(shifted)
        if kind == HINT:
            hint, player, value = unpack("<BBQ", body)
            if hint == 6 and self.resolving_origin is not None:
                seat, zone, slot = self.resolving_origin
                if zone == LOCATION_SZONE:
                    self.announced_races[seat, slot] = value
                    self.visual_events.append({"type": "race_badge", "player": seat, "slot": slot, "race_mask": value})
            elif hint == HINT_MESSAGE and value == 0x5953480000000000:
                self.ai_capabilities.clear()
                self.ai_disabled_backrow.clear()
                self.ai_battle_protection.clear()
                self.ai_attack_locks.clear()
                self.ai_extra_tributes.clear()
            elif hint == HINT_MESSAGE and value >> 40 == 0x59534f:
                self.ai_disabled_backrow.add(divmod(value & 0xFF,16))
            elif hint == HINT_MESSAGE and value >> 40 == 0x59534e:
                seat, slot = divmod((value >> 32) & 0xFF, 16)
                monster = state.monsters[seat].get(slot)
                if monster is not None and monster.face_up:
                    self.presentation_base_stats[seat, slot] = (monster.card.code, (value >> 16) & 0xFFFF, value & 0xFFFF)
            elif hint == HINT_MESSAGE and value >> 40 == 0x59534d:
                loc = (value >> 32) & 0xFF
                seat, slot = divmod(loc, 16)
                monster = state.monsters[seat].get(slot)
                if monster is not None and monster.face_up:
                    metadata = self.stat_metadata(seat, slot, monster.card.code)
                    current = (monster.card.code, (value >> 16) & 0xFFFF, value & 0xFFFF,
                               metadata["base_attack"], metadata["base_defense"])
                    previous = self.presentation_stats.get((seat, slot))
                    self.presentation_stats[seat, slot] = current
                    if previous != current:
                        self.visual_events.append({"type": "live_stats", "player": seat, "slot": slot,
                                                   "card_id": current[0], "attack": current[1], "defense": current[2],
                                                   "stat_resolution": self.effect_resolution,
                                                   "stat_chain_link": self.resolving_chain_id, **metadata})
            elif hint == HINT_MESSAGE and value >> 32 == 0x59534900:
                self.ai_capabilities[(value >> 16) & 0xFF] = value & 0xFFFF
            elif hint == HINT_MESSAGE and value >> 32 == 0x59534a00:
                self.ai_battle_protection.add(((value >> 8) & 0xFF, value & 0xFF))
            elif hint == HINT_MESSAGE and value >> 32 == 0x59534c00:
                self.ai_extra_tributes.add(((value >> 8) & 0xFF, value & 0xFF))
            elif hint == HINT_MESSAGE and value >> 32 == 0x59534b00:
                self.ai_attack_locks.add(((value >> 8) & 0xFF, value & 0xFF))
            elif hint == HINT_MESSAGE and value == 0x5953460000000000:
                self.stat_relationships.clear()
            elif hint == HINT_MESSAGE and value >> 32 == 0x59534700:
                edge = value & 0xFFFFFFFF
                def location(bits):
                    return (bits >> 8, (bits >> 4) & 15, bits & 15)
                source = location((edge >> 12) & 0xFFF)
                target = location(edge & 0xFFF)
                self.stat_relationships.add((source, target, "field" if edge >> 24 == 1 else "power"))
            elif hint == HINT_MESSAGE and value >> 32 == DAMAGE_PREVIEW_TAG >> 32:
                self.pending_battle_damage[player] = value & 0xFFFFFFFF
            elif hint == HINT_MESSAGE and value >> 32 == BATTLE_DAMAGE_TAG >> 32:
                self.confirmed_battle_damage[player] = value & 0xFFFFFFFF
            elif hint == HINT_EVENT and value == DAMAGE_CALCULATION_HINT:
                self.damage_calculation = True
            elif hint == HINT_EVENT and value == BATTLE_RESOLVED_HINT:
                self.finish_surviving_defender()
        elif kind == NEW_TURN:
            for seat in (0, 1):
                self.conceal_hand(seat)
            # Track the presentation window for native continuous draw confirmations.
            # Never reveal a card unless the core actually confirms it.
            for victim, watch in list(self.crush_watches.items()):
                if victim == self.turn_player and watch["remaining"] <= 0:
                    del self.crush_watches[victim]
            self.turn_player = body[0]
            self.crush_draws.clear()
            if self.turn_player in self.crush_watches:
                self.crush_watches[self.turn_player]["remaining"] -= 1
            self.normal_placements.clear()
            self.last_normal_summon = None
            self.forced_prompt_counts.clear()
            self.ai_optional_repeats.clear()
            self.ai_plan_intents = [{}, {}]
            self.ai_battle_allowed = [False,False]
            self.ai_lingering_roar.clear()
            self.ai_lingering_waboku.clear()
            self.ai_relinquished_used.clear()
            self.attacked_slots.clear()
            self.battle_source = self.battle_target = None
            self.confirmed_battle_damage.clear()
            self.battle_survivors.clear()
            self.defender_sweep = None
            self.position_locks.clear()
            self.events.append(f"Turn {state.turn} · {'You' if self.turn_player == 0 else 'Opponent'}")
            if state.turn > 1:
                self.visual_events.append({"type": "turn", "player": self.turn_player, "turn": state.turn})
        elif kind == NEW_PHASE:
            code, = unpack("<H", body)
            self.phase = PHASES.get(code, ("", "Duel in progress"))
            if self.phase[0]=="standby" and self.ai_wave_motion_standby!=state.turn:
                self.ai_wave_motion_standby=state.turn
                for seat,slot in tuple(self.ai_wave_motion_turns):
                    if seat==self.turn_player and self.spells[seat].get(slot)==(38992735,True):
                        self.ai_wave_motion_turns[seat,slot]+=1
            if self.phase[0] != "battle":
                self.attack_ready.clear()
            phase = (state.turn, self.phase[0])
            if phase[1] and phase != self.announced_phase:
                self.announced_phase = phase
                self.visual_events.append({"type": "phase", "player": self.turn_player,
                                           "phase": phase[1], "label": self.phase[1], "turn": state.turn})
        elif kind == CARD_HINT:
            player, location, slot, _, hint, value = unpack("<BBIIBQ", body)
            spell = self.spells[player].get(slot) if player in (0, 1) and location == LOCATION_SZONE else None
            if hint == 3 and location == LOCATION_SZONE:
                # CHINT_RACE is emitted by DNA Surgery during its activation
                # target procedure, before CHAIN_SOLVING.
                self.announced_races[player, slot] = value
                self.visual_events.append({"type": "race_badge", "player": player, "slot": slot, "race_mask": value})
            if hint == HINT_TURN_COUNTER and spell and spell[0] in (SWORDS_OF_REVEALING_LIGHT, COCOON_OF_EVOLUTION):
                key = (player, slot)
                previous = self.swords_counters.get(key, 0)
                self.swords_counters[key] = value
                if value > previous:
                    self.visual_events.append({"type": "swords_tick", "player": player, "slot": slot,
                                               "elapsed_turns": value})
        elif kind == CONFIRM_DECK_TOP:
            player, count = unpack_from("<BI", body)
            if self.resolving_code == 34124316:
                # The native script confirms a group, but the presentation
                # reveals individual cards when their actual destination is known.
                pass
            elif count:
                code, = unpack_from("<I", body, 5)
                card = self.decks_visible_card(code)
                if card is not None:
                    self.visual_events.append({"type": "deck_reveal", "player": player, "card": card})
        elif kind == CONFIRM_CARDS:
            viewer, count = unpack_from("<BI", body)
            revealed = ({}, {})
            checking = self.resolving_chain_id is not None and self.is_crush_card(self.resolving_code)
            initial = checking and self.resolving_chain_id in self.crush_initial_links
            if initial:
                self.record_crush_field_checks(self.resolving_origin[0])
            for index in range(count):
                code, player, location, slot = unpack_from("<IBBI", body, 5 + index * 10)
                draw = self.crush_draws.get(player)
                draw_check = (not initial and location == LOCATION_HAND and draw is not None
                              and draw["slots"].get(slot) == code and player in self.crush_watches)
                if (checking or draw_check) and location in (LOCATION_HAND, LOCATION_MZONE) and (viewer == 0 or player == 0):
                    card = self.decks_visible_card(code)
                    if card is not None:
                        if draw_check and not draw["shown"]:
                            watch = self.crush_watches[player]
                            if not checking:
                                self.visual_events.append({"type": "center_activate", "player": 1-player,
                                                           "card": self.decks_visible_card(watch["code"]), "monster": False})
                            draw["shown"] = True
                        if initial and location == LOCATION_MZONE and (player, slot) in self.crush_field_checked:
                            continue
                        self.visual_events.append({"type": "crush_check", "player": player,
                                                   "location": location, "slot": slot, "card": card,
                                                   "lingering": not initial})
                        if draw_check:
                            draw["slots"].pop(slot, None)
                    continue
                if (location == LOCATION_HAND and (viewer == 0 or player == 0)
                        and (card := self.decks_visible_card(code)) is not None):
                    revealed[player][slot] = card
            for player, cards in enumerate(revealed):
                if not cards:
                    continue
                # Confirmed search/recovery results use one reveal per arrival,
                # even if the core confirms several cards in a single message.
                for slot, card in tuple(cards.items()):
                    arrival = self.pending_hand_additions[player].get(slot)
                    if arrival is None or arrival[0] != card['id']:
                        continue
                    self.pending_hand_additions[player].pop(slot)
                    event = arrival[1]
                    if any(queued is event for queued in self.visual_events):
                        event['reveal_card'] = card
                    else:
                        self.visual_events.append({"type": "hand_reveal", "player": player, "slot": slot, "card": card})
                    cards.pop(slot)
                if not cards:
                    continue
                self.revealed_hands[player].update(cards)
                self.visual_events.append({"type": "hand_show", "player": player,
                                           "cards": [{"slot": slot, "card": card} for slot, card in cards.items()]})
        elif kind == REVERSE_DECK:
            self.decks_reversed = not self.decks_reversed
            for player in (0, 1):
                self.clear_deck_top(player)
        elif kind == SHUFFLE_DECK:
            player = body[0]
            self.conceal_hand(player)
            self.visible_deck_cards[player].clear()
            self.visual_events.append({"type": "deck_shuffle", "player": player,
                                       "count": self.deck_sizes[player]})
        elif kind == SHUFFLE_HAND:
            self.pending_hand_additions[body[0]].clear()
            self.conceal_hand(body[0])
            if body[0] in self.returned_hand_seats or self.resolving_code == 34124316:
                self.visual_events.append({"type": "hand_shuffle", "player": body[0]})
            self.returned_hand_seats.discard(body[0])
            if self.debug_mode and body[0] == 1:
                self.visual_events.append({"type": "debug_hand_refresh", "player": 1,
                    "cards": [self.describe(card) for card in state.hands[1]]})
        elif kind == DECK_TOP:
            player, depth, code, position = unpack("<BIII", body)
            cards = self.visible_deck_cards[player]
            if code and (self.decks_reversed or position & FACE_UP):
                cards[depth] = code
            else:
                cards.pop(depth, None)
            if depth == 0:
                self.visual_events.append({"type": "deck_top", "player": player, "card": self.deck_top(player)})
        elif kind == DRAW:
            player, count = unpack("<BI", body[:5])
            if count:
                self.deck_sizes[player] -= count
                hand = state.hands[player]
                self.ai_deck_counts[player].subtract(c.code for c in hand[-count:])
                if player in self.crush_watches:
                    self.crush_draws[player] = {"slots": {i: hand[i].code for i in range(len(hand)-count, len(hand))}, "shown": True}
                    watch = self.crush_watches[player]
                    self.visual_events.append({"type": "center_activate", "player": 1-player,
                                               "card": self.decks_visible_card(watch["code"]), "monster": False})
                cards = [self.describe(card) for card in hand[-count:]] if player == 0 or self.debug_mode else [None] * count
                visible = self.visible_deck_cards[player]
                flight_faces = [
                    self.describe(card) if self.decks_reversed or visible.get(index) == card.code else None
                    for index, card in enumerate(hand[-count:])
                ]
                # The core can announce the new top by depth before emitting DRAW.
                remaining = {depth - count: code for depth, code in visible.items() if depth >= count}
                visible.clear()
                visible.update(remaining)
                self.visual_events.append({"type": "draw", "player": player,
                                           "start_index": len(hand) - count, "cards": cards,
                                           "flight_faces": flight_faces, "deck_top": self.deck_top(player)})
        elif kind == TOSS_DICE:
            player, count = unpack_from("<BB", body)
            results = unpack_from(f"<{count}B", body, 2)
            self.visual_events.append({"type": "dice_toss", "player": player, "results": results,
                                       "origin": self.resolving_origin,
                                       "_human_hand_token": self.chain_visual_links.get(
                                           self.resolving_chain_id, {}).get("_human_hand_token")})
        elif kind == TOSS_COIN:
            player, count = unpack_from("<BB", body)
            results = unpack(f"<{count}B", body[2:])
            choice = self.coin_calls.pop(player, None)
            self.visual_events.append({"type": "coin_toss", "player": player, "results": results,
                                       "call": choice, "origin": self.resolving_origin,
                                       "_human_hand_token": self.chain_visual_links.get(
                                           self.resolving_chain_id, {}).get("_human_hand_token"),
                                       "success": results.count(1) >= 2 if self.resolving_code == BARREL_DRAGON else None})
        elif kind == LPUPDATE:
            player, new_lp = unpack("<BI", body)
            amount = abs(new_lp - previous_lp[player])
            if amount:
                self.visual_events.append({"type": "life_change", "player": player, "amount": amount,
                                           "lp": new_lp, "battle": False, "resolution": None})
        elif kind == PAY_LPCOST:
            player, amount = unpack("<BI", body)
            actor = "You" if player == 0 else "Opponent"
            self.events.append(f"{actor} paid {amount:,} LP.")
            if amount:
                event = {"type": "lp_cost", "player": player, "amount": amount,
                         "lp": state.life[player]}
                # Native attack costs are paid before MSG_ATTACK; only defer
                # presentation if the matching declaration actually arrives.
                if self.attack_cost_source is not None and self.attack_cost_source[0] == player and not self.resolving_chain:
                    self.pending_attack_costs.append(event)
                else:
                    self.visual_events.append(event)
        elif kind in (DAMAGE, RECOVER):
            player, amount = unpack("<BI", body)
            actor = "You" if player == 0 else "Opponent"
            if kind == RECOVER:
                self.events.append(f"{actor} recovered {amount:,} LP.")
            else:
                self.events.append(f"{actor} took {amount:,} damage.")
            if amount:
                role = self.confirmed_battle_damage.pop(player, None) if kind == DAMAGE else None
                battle_damage = kind == DAMAGE and role is not None
                self.after_battle_damage |= battle_damage
                event = {"type": "life_change", "player": player, "amount": amount,
                         "battle": battle_damage, "lp": state.life[player],
                         "resolution": self.effect_resolution if kind == DAMAGE and self.resolving_chain
                         and not battle_damage else None}
                if battle_damage:
                    self.previewed_battle_damage.discard(player)
                    damaged = self.battle_damage_location(player, role)
                    if damaged is not None:
                        event["damage_location"] = damaged
                    if self.defender_sweep is not None and damaged == (
                            self.defender_sweep["player"], self.defender_sweep["slot"]):
                        self.defender_sweep = None
                    if damaged in self.battle_survivors:
                        self.battle_survivors.discard(damaged)
                        event["shake_slot"] = damaged[1]
                    if damaged in self.battle_defeats:
                        event["defeat_slot"] = damaged[1]
                self.visual_events.append(event)
        elif kind == ATTACK:
            player, _, slot, _, target_player, target, target_slot, _ = unpack("<BBIIBBII", body)
            source = (player, slot)
            destination = (target_player, target_slot) if target else None
            redirected = self.battle_source == source and self.battle_target != destination
            self.battle_source, self.battle_target = source, destination
            self.attacked_slots.add((player, slot))
            if slot in self.attack_ready:
                self.attack_ready.remove(slot)
            self.battle_survivors.clear()
            self.battle_defeats.clear()
            self.defender_sweep = None
            self.after_battle_damage = False
            self.pending_battle_damage.clear()
            self.confirmed_battle_damage.clear()
            attacker = state.monsters[player][slot]
            name = self.resources.cards[attacker.card.code].name
            self.events.append(f"{name} attacked{' directly' if not target else ''}.")
            attack_event = {"type": "attack", "player": player, "slot": slot,
                            "target_player": target_player if target else 1 - player,
                            "target_slot": target_slot if target else None, "redirected": redirected}
            if self.pending_attack_costs and self.attack_cost_source == source and not redirected:
                attack_event["attack_costs"] = self.pending_attack_costs
                self.pending_attack_costs = []
            elif self.pending_attack_costs:
                self.visual_events.extend(self.pending_attack_costs)
                self.pending_attack_costs = []
            self.attack_cost_source = None
            self.visual_events.append(attack_event)
            state.attacker = None
        elif kind == BATTLE_RESULT:
            self.damage_calculation = False
            attacker, defender = iter_unpack("<BBIIIIB", body)
            # MSG_BATTLE captures the actual calculation-time stats, even
            # when a temporary modifier expires before the next snapshot.
            for seat, location, slot, position, attack, defense, _ in (attacker, defender):
                if location == LOCATION_MZONE and position & FACE_UP:
                    monster = state.monsters[seat].get(slot)
                    if monster is not None:
                        self.visual_events.append({"type": "battle_stats", "player": seat,
                            "slot": slot, "card_id": monster.card.code,
                            "attack": attack, "defense": defense,
                            **self.stat_metadata(seat, slot, monster.card.code)})
            if attacker[1] == defender[1] == LOCATION_MZONE:
                self.battle_survivors = {(seat, slot) for seat, _, slot, _, _, _, destroyed in (attacker, defender)
                                         if not destroyed}
                self.battle_defeats = {(seat, slot) for seat, _, slot, _, _, _, destroyed in (attacker, defender)
                                       if destroyed}
                if not defender[-1]:
                    # Survival alone does not tell us whether this side took battle damage.
                    self.defender_sweep = {"type": "battle_defender_survived", "player": defender[0],
                                           "slot": defender[2]}
                    self.defender_sweep_index = len(self.visual_events)
        elif kind == DAMAGE_STEP_START:
            self.in_damage_step = True
        elif kind == BATTLE_ATTACK_DISABLED:
            self.battle_source = None
            self.battle_target = None
        elif kind == DAMAGE_STEP_END:
            self.in_damage_step = False
            self.battle_source = None
            self.battle_target = None
            self.finish_surviving_defender()
            self.clear_prevented_damage()
            self.pending_battle_damage.clear()
            self.confirmed_battle_damage.clear()
            self.damage_calculation = False
            self.battle_survivors.clear()
            self.battle_defeats.clear()
            self.after_battle_damage = False
        elif kind == CHAINING:
            code, player, location, slot = unpack_from("<IBBI", body)
            self.activating_code = code
            if code in (83764718,83764719):
                self.ai_reborn_target = None
            if code==64631466 and location==LOCATION_MZONE:
                self.ai_relinquished_used.add((player,slot))
            chain_id, = unpack_from("<I", body, 28)
            self.chain_origins[chain_id] = (player, location, slot)
            pending=self.ai_backrow_pending
            if pending is not None and pending[:2]==(player,code):
                self.ai_backrow_commitments[chain_id]=pending[2]
                self.ai_backrow_pending=None
            pending_lock=self.ai_lock_pending
            if pending_lock is not None and pending_lock[:2]==(player,code):
                self.ai_lock_commitments[chain_id]=pending_lock[2]
                self.ai_lock_pending=None
            if code==4206964 and chain_id not in self.ai_lock_commitments and self.last_normal_summon is not None:
                if self.last_normal_summon[0]!=player:
                    self.ai_lock_commitments[chain_id]={self.last_normal_summon}
            if location==LOCATION_SZONE and (code in IMPERIAL_ORDER_PRINTS or code in (51452091,58921041,82732705)):
                self.ai_pending_gate_links[chain_id]=(player,slot,code)
            if location == LOCATION_SZONE:
                self.backrow_arrivals.pop((player, slot), None)
            self.chain_visual_links[chain_id] = {"link": chain_id, "player": player,
                                                "location": location, "slot": slot, "code": code,
                                                "_human_hand_token": self.human_hand_token((player, location, slot))}
            if location == LOCATION_GRAVE:
                self.record_grave_rise(player, code, slot)
            record = self.resources.cards.get(code)
            if record is not None and self.is_crush_card(code) and location == LOCATION_SZONE and self.spells[player].get(slot, (None,))[0] == code:
                self.crush_initial_links.add(chain_id)
            if record is not None and (location == 0 or (self.is_crush_card(code) and chain_id not in self.crush_initial_links)) and (location != LOCATION_SZONE or self.spells[player].get(slot, (None,))[0] != code):
                if not (self.is_crush_card(code) and self.crush_draws.get(1-player, {}).get("shown")):
                    self.visual_events.append({"type": "center_activate", "player": player,
                                               "card": self.decks_visible_card(code), "monster": bool(record.type & 1)})
            elif record is not None and (record.type & 0x1 or location == LOCATION_GRAVE):
                name = record.name
                effect = "Flip effect" if record.type & TYPE_FLIP else "effect"
                self.events.append(f"{name} activated its {effect}.")
                if self.equip_preview is not None and self.equip_preview["card"]["id"] == code and self.equip_preview["player"] == player:
                    # Already presented before the native target-selection prompt.
                    pass
                elif location == LOCATION_HAND and self.is_self_equip_candidate(code, location):
                    # Wait for the authoritative move into a backrow slot. A self-equipping
                    # monster flashes in that slot, not in the hand/monster zone.
                    self.deferred_equip_activations[chain_id] = self.monster_activation_event(
                        code, player, location, slot, effect)
                else:
                    self.record_monster_activation(code, player, location, slot, effect)
            elif code in state.cards and record is not None and record.type & 0x6:
                if location == LOCATION_SZONE and slot in self.spells[player]:
                    self.chain_spell_sources[chain_id] = (player, slot, code)
                    self.spells[player][slot] = (code, True)
                    self.backrow_set_turn.pop((player, slot), None)
                    name = self.resources.cards[code].name
                    self.events.append(f"{'You' if player == 0 else 'Opponent'} activated {name}.")
                    self.visual_events.append({"type": "spell_activate", "player": player, "slot": slot,
                                               "card": self.describe(state.cards[code]),
                                               "after_battle_damage": self.after_battle_damage,
                                               "from_hand": (player, slot) in self.hand_activations})
                    self.hand_activations.discard((player, slot))
        elif kind == RANDOM_SELECTED:
            selections = ([], [])
            for seat, location, slot, _ in iter_unpack("<BBII", body[5:]):
                if location == LOCATION_HAND:
                    selections[seat].append(slot)
            for seat, slots in enumerate(selections):
                if slots:
                    self.visual_events.append({"type": "random_hand_selection", "player": seat, "slots": slots})
        elif kind == BECOME_TARGET:
            targets = [(seat, zone, slot) for seat, zone, slot, _ in iter_unpack("<BBII", body[4:])]
            if self.activating_code in (83764718,83764719):
                for seat,zone,slot in targets:
                    if zone==LOCATION_GRAVE and 0<=slot<len(state.graves[seat]):
                        self.ai_reborn_target=state.graves[seat][slot]
            fresh = [location for location in targets if location not in self.confirmed_targets]
            self.confirmed_targets.difference_update(targets)
            if fresh:
                from ai.backrow_removal import SINGLE_DESTRUCTION
                source=self.activating_code
                pending=self.ai_backrow_pending
                if pending is not None and pending[1] in SINGLE_DESTRUCTION:
                    pending[2].update((seat,slot) for seat,zone,slot in fresh if zone in (LOCATION_SZONE,256))
                elif source in SINGLE_DESTRUCTION:
                    link=next((cid for cid,info in reversed(tuple(self.chain_visual_links.items()))
                               if info.get("code")==source),None)
                    if link is not None:
                        self.ai_backrow_commitments.setdefault(link,set()).update(
                            (seat,slot) for seat,zone,slot in fresh if zone in (LOCATION_SZONE,256))
            if fresh:
                self.record_effect_selection(self.turn_player,fresh)
        elif kind == CHAIN_SOLVING:
            self.activating_code = None
            if len(self.chain_visual_links) > 1 and not self.chain_presented:
                self.visual_events.append({"type": "chain_links", "player": self.turn_player,
                                           "links": list(self.chain_visual_links.values())})
                self.chain_presented = True
            if self.chain_presented:
                self.visual_events.append({"type": "chain_link_exit", "player": self.turn_player, "link": body[0]})
            self.resolving_chain = True
            self.resolving_chain_id = body[0]
            self.revived_slots.clear()
            self.effect_resolution += 1
            self.resolving_spell = self.chain_spell_sources.get(body[0])
            self.resolving_origin = self.chain_origins.get(body[0])
            self.resolving_code = self.chain_visual_links.get(body[0], {}).get("code")
            self.ai_pronged_selecting = None
            self.crush_field_checked.clear()
        elif kind in (CHAIN_NEGATED, CHAIN_DISABLED):
            self.flush_equip_activation(body[0])
            origin = self.chain_visual_links.get(body[0])
            if origin is not None and body[0] not in self.negated_chains:
                self.visual_events.append({"type": "chain_negate", **origin})
            self.negated_chains.add(body[0])
            self.ai_backrow_commitments.pop(body[0],None)
            self.ai_lock_commitments.pop(body[0],None)
            self.ai_finished_defense_links.add(body[0])
        elif kind == CHAIN_SOLVED:
            self.ai_pending_gate_links.pop(body[0],None)
            self.ai_backrow_commitments.pop(body[0],None)
            self.ai_lock_commitments.pop(body[0],None)
            self.ai_finished_defense_links.add(body[0])
            if body[0] not in self.negated_chains:
                link=self.chain_visual_links.get(body[0],{})
                seat,code=link.get("player"),link.get("code")
                if seat in (0,1):
                    if code==12607053:self.ai_lingering_waboku.add(seat)
                    elif code==36361633:self.ai_lingering_roar.add(seat)
            # A failed equip or a different Union effect still receives its normal flash.
            self.flush_equip_activation(body[0])
            if body[0] in self.crush_initial_links and body[0] not in self.negated_chains and self.resolving_origin is not None:
                self.record_crush_field_checks(self.resolving_origin[0])
                victim = 1 - self.resolving_origin[0]
                self.crush_watches[victim] = {"code": self.resolving_code, "remaining": 3}
            self.resolving_chain_id = None
            for seat in (0, 1):
                self.conceal_hand(seat)
                self.pending_hand_additions[seat].clear()
            source = self.chain_spell_sources.pop(body[0], None)
            if source is not None and body[0] not in self.negated_chains:
                seat, slot, code = source
                if code==38992735 and self.spells[seat].get(slot)==(code,True):
                    self.ai_wave_motion_turns.setdefault((seat,slot),0)
                if slot == FIELD_SLOT and self.resources.cards[code].type & TYPE_FIELD:
                    # Only introduce a field on its first successful activation.
                    # Later effects of the same face-up card still get their normal
                    # activation flash, but must not replay its title or change
                    # which player's field artwork is currently displayed.
                    # MOVE / POS_CHANGE clear activated_fields when the card leaves
                    # the field zone or becomes face-down, including same-ID replacements.
                    if (self.spells[seat].get(slot) == (code, True)
                            and self.activated_fields.get(seat) != code):
                        self.activated_fields.pop(seat, None)
                        self.activated_fields[seat] = code
                        self.new_field = (seat, code)
        elif kind == CHAIN_END:
            # Some scripts return cards without explicitly shuffling. Present
            # the PoC hand conceal/reappear animation once per affected seat.
            for seat in sorted(self.returned_hand_seats):
                self.visual_events.append({"type": "hand_shuffle", "player": seat})
            self.returned_hand_seats.clear()
            self.cyber_revealed = [None, None]
            self.equip_activation_offer = None
            self.equip_preview = None
            for chain_id in tuple(self.deferred_equip_activations):
                self.flush_equip_activation(chain_id)
            self.resolving_chain_id = None
            if self.chain_presented:
                self.visual_events.append({"type": "chain_clear", "player": self.turn_player})
            self.chain_presented = False
            self.chain_visual_links.clear()
            self.ai_pronged_commitments.clear()
            self.ai_pronged_plans.clear()
            self.ai_pronged_selecting = None
            self.ai_removal_targets.clear()
            self.ai_backrow_commitments.clear()
            self.ai_backrow_pending=None
            self.ai_lock_commitments.clear()
            self.ai_finished_defense_links.clear()
            self.ai_lock_pending=None
            self.crush_initial_links.clear()
            self.resolving_chain = False
            self.effect_resolution += 1
            self.resolving_spell = None
            self.resolving_origin = None
            self.resolving_code = None
            self.revived_slots.clear()
            self.chain_origins.clear()
            self.ai_pending_gate_links.clear()
            self.coin_calls.clear()
            self.chain_spell_sources.clear()
            self.negated_chains.clear()
            self.visual_events.extend(self.chain_equips)
            self.chain_equips.clear()
            self.confirmed_targets.clear()
            # Keep the field scene in native event order, before a later phase event.
            if self.new_field is not None:
                self.publish_field_scene()
        elif kind == EQUIP:
            player, location, slot, _, target_player, target, target_slot, _ = unpack("<BBIIBBII", body)
            if location == LOCATION_SZONE and target == LOCATION_MZONE:
                event = {"type": "equip", "player": player, "slot": slot,
                         "target_player": target_player, "target_slot": target_slot,
                         "after_revival": (target_player, target_slot) in self.revived_slots,
                         "stat_resolution": self.effect_resolution, "stat_chain_link": self.resolving_chain_id}
                # Some core builds report the equip after moving the monster.
                # In that case insert it before the matching control transfer,
                # using the original field coordinates.
                if self.spells[player].get(slot, (0, False))[0] == 45986603:
                    transfer = next((e for e in reversed(self.visual_events)
                                     if e["type"] == "control_transfer" and e["player"] == target_player
                                     and e["slot"] == target_slot and e["player"] == player), None)
                    if transfer is not None:
                        event.update(target_player=transfer["old_player"], target_slot=transfer["old_slot"])
                        self.visual_events.insert(self.visual_events.index(transfer), event)
                        return
                # A transfer paired with EQUIP is different from an already-activated Equip Spell.
                arrival = self.backrow_arrivals.pop((player, slot), None)
                if arrival is not None and not arrival.get("monster_equip_activation") and not arrival.get("self_equip_previewed"):
                    arrival.update(type="backrow_transfer", equip=event)
                    self.hand_activations.discard((player, slot))
                else:
                    # Self-equipping monsters use the standard arrival, then the yellow
                    # activation, then the normal equip-copy event, never a forced transfer.
                    if arrival is not None:
                        self.hand_activations.discard((player, slot))
                    (self.chain_equips if self.resolving_chain else self.visual_events).append(event)
        elif kind == POS_CHANGE:
            code, player, location, slot, previous, pos = unpack("<IBBBBB", body)
            if location == LOCATION_MZONE:
                reveal_in_battle = (self.in_damage_step and self.battle_target == (player, slot)
                                    and not previous & FACE_UP and bool(pos & FACE_UP))
                self.record_position(player, slot, pos, "reveal" if reveal_in_battle else "position")
            elif location == LOCATION_SZONE and slot in self.spells[player]:
                code, _ = self.spells[player][slot]
                face_up = bool(pos & FACE_UP)
                self.spells[player][slot] = (code, face_up)
                if code==38992735 and not face_up:
                    self.ai_wave_motion_turns.pop((player,slot),None)
                if slot == FIELD_SLOT and not face_up:
                    self.activated_fields.pop(player, None)
                if face_up != bool(previous & FACE_UP):
                    self.visual_events.append({"type": "backrow_position", "player": player, "slot": slot,
                                               "face_up": face_up,
                                               "card": self.describe(state.cards[code]) if face_up else None})
            elif location == LOCATION_REMOVED and slot < len(self.banished[player]):
                self.banished[player][slot] = (code, bool(pos & FACE_UP))
        elif kind == FLIP_SUMMONING:
            code, player, location, slot, pos = unpack("<IBBII", body)
            name = self.resources.cards[code].name
            self.events.append(f"{'You' if player == 0 else 'Opponent'} Flip Summoned {name}.")
            if location == LOCATION_MZONE:
                self.position_locks.add((player, slot))
                self.record_position(player, slot, pos, "flip_summon", opening_stats=True)
        elif kind == MOVE:
            code, old_player, old_location, slot, previous, player, location, new_slot, pos, reason = move
            if code in EXODIA and old_player != player and old_location in (LOCATION_HAND,LOCATION_MZONE,LOCATION_DECK):
                if self.ai_exodia_decks[old_player]:
                    self.ai_exodia_transferred[old_player].add(code)
                if self.ai_exodia_decks[player] and location in (LOCATION_HAND,LOCATION_DECK):
                    self.ai_exodia_transferred[player].discard(code)
            cyber_departure = self.resolving_code == 34124316 and old_location == LOCATION_DECK and location in (LOCATION_MZONE, LOCATION_HAND, LOCATION_GRAVE)
            if cyber_departure:
                self.reveal_cyber_card(old_player, code)
                self.cyber_revealed[old_player] = None
            backrow_move = location == LOCATION_SZONE and (old_player, old_location, slot) != (player, location, new_slot)
            # Match the actual moving monster to its own resolving chain, never just the card type.
            activation = self.take_equip_activation(code, old_player, old_location, slot)
            staged = self.equip_preview if self.equip_preview is not None and self.equip_preview['player'] == old_player and self.equip_preview['card']['id'] == code and self.equip_preview['location'] == old_location else None
            if staged is not None:
                self.equip_preview = None
            if activation is not None and (not backrow_move or not pos & FACE_UP):
                self.visual_events.append(activation)
                activation = None
            visible_deck_source = cyber_departure or (old_location == LOCATION_DECK and slot == self.deck_sizes[old_player] - 1
                                   and self.visible_deck_cards[old_player].get(0) == code)
            if old_location == LOCATION_DECK:
                self.deck_sizes[old_player] -= 1
                self.ai_deck_counts[old_player][code] -= 1
            if location == LOCATION_DECK:
                self.deck_sizes[player] += 1
                self.ai_deck_counts[player][code] += 1
            if old_location == LOCATION_HAND and location != LOCATION_HAND:
                if location == LOCATION_DECK:
                    revealed = self.revealed_hands[old_player]
                    revealed.pop(slot, None)
                    remaining = {index - int(index > slot): entry for index, entry in revealed.items()}
                    revealed.clear()
                    revealed.update(remaining)
                    self.visual_events.append({"type": "hand_to_deck", "player": old_player, "slot": slot,
                                               "deck_player": player, "deck_count": self.deck_sizes[player]})
                else:
                    self.conceal_hand(old_player)
            elif location == LOCATION_HAND:
                self.conceal_hand(player)
            for deck_player in {seat for seat, zone in ((old_player, old_location), (player, location))
                                if zone == LOCATION_DECK}:
                self.clear_deck_top(deck_player)
            from_grave = None
            if grave_departure is not None and location not in (LOCATION_HAND, LOCATION_REMOVED):
                grave = state.graves[old_player]
                from_grave = {
                    "grave_player": old_player, "grave_count": len(grave),
                    "card": self.describe(grave[-1]) if grave else None,
                    "grave_source_slot": slot,
                }
            revival = from_grave is not None and location == LOCATION_MZONE and reason & REASON_SPSUMMON
            if old_location==LOCATION_MZONE and (old_player,slot) in self.ai_reborn_slots:
                self.ai_reborn_slots.discard((old_player,slot))
                if location==LOCATION_MZONE:
                    self.ai_reborn_slots.add((player,new_slot))
            if revival and self.resolving_code in (83764718,83764719):
                self.ai_reborn_slots.add((player,new_slot))
            if revival and self.resolving_chain:
                self.revived_slots.add((player, new_slot))
            if from_grave is not None and not revival and not backrow_move:
                self.visual_events.append({
                    **from_grave, "type": "grave_departure", "player": old_player, "destination": location,
                    "destination_player": player, "slot": new_slot, "face_up": bool(pos & FACE_UP),
                    "card": grave_departure, "grave_top": from_grave["card"],
                    "deck_count": self.deck_sizes[player], "deck_top": new_slot == self.deck_sizes[player] - 1,
                })
            if old_location == LOCATION_SZONE:
                self.backrow_arrivals.pop((old_player, slot), None)
                if slot == FIELD_SLOT and (old_player, old_location, slot) != (player, location, new_slot):
                    self.activated_fields.pop(old_player, None)
                self.hand_activations.discard((old_player, slot))
                self.chain_equips[:] = [event for event in self.chain_equips
                                        if (event["player"], event["slot"]) != (old_player, slot)]
                if (old_player, old_location, slot) != (player, location, new_slot):
                    self.announced_races.pop((old_player, slot), None)
                    self.swords_counters.pop((old_player, slot), None)
                    self.ai_wave_motion_turns.pop((old_player,slot),None)
                    self.spells[old_player].pop(slot, None)
                    self.backrow_set_turn.pop((old_player, slot), None)
                    for targets in self.ai_backrow_commitments.values():
                        targets.discard((old_player,slot))
                    if self.ai_backrow_pending is not None:
                        self.ai_backrow_pending[2].discard((old_player,slot))
            if old_location == LOCATION_MZONE:
                self.presentation_stats.pop((old_player, slot), None)
                self.presentation_base_stats.pop((old_player, slot), None)
                if (old_player, old_location, slot) != (player, location, new_slot):
                    self.ai_stolen_slots.discard((old_player, slot))
                    self.ai_equipped_control_slots.discard((old_player, slot))
                    self.ai_removal_targets.discard((1-old_player, slot))
                    for targets in self.ai_lock_commitments.values():
                        targets.discard((old_player,slot))
                    if self.ai_lock_pending is not None:
                        self.ai_lock_pending[2].discard((old_player,slot))
                    self.revived_slots.discard((old_player, slot))
                    attacked = (old_player, slot) in self.attacked_slots
                    locked = (old_player, slot) in self.position_locks
                    self.attacked_slots.discard((old_player, slot))
                    self.position_locks.discard((old_player, slot))
                    if location == LOCATION_MZONE:
                        if attacked:
                            self.attacked_slots.add((player, new_slot))
                        if locked:
                            self.position_locks.add((player, new_slot))
                # A control-changing equip must land on the original monster
                # before its control-transfer animation. Do not discard it.
                if location == LOCATION_MZONE and old_player != player:
                    for equip in self.chain_equips:
                        if ((equip["target_player"], equip["target_slot"]) == (old_player, slot)
                                and equip["player"] == player
                                and self.spells[player].get(equip["slot"], (0, False))[0] == 45986603):
                            self.visual_events.append(equip)
                self.chain_equips[:] = [event for event in self.chain_equips
                                        if (event["target_player"], event["target_slot"]) != (old_player, slot)]
            if old_location == LOCATION_REMOVED:
                self.banished[old_player].pop(slot)
                if (location, player) != (old_location, old_player) and not backrow_move:
                    self.visual_events.append({"type": "banish_count", "player": old_player,
                                               "count": len(self.banished[old_player]), "slot": slot})
            if location == LOCATION_DECK and old_location in (LOCATION_GRAVE, LOCATION_REMOVED):
                # Dedicated pile-return event used by the debug pile shuffle.
                # It keeps the card face-up while leaving the GY/banished pile,
                # then the frontend flips it face-down during deck travel.
                grave_count = len(state.graves[old_player]) if old_location == LOCATION_GRAVE else None
                grave_top = self.describe(state.graves[old_player][-1]) if old_location == LOCATION_GRAVE and state.graves[old_player] else None
                self.visual_events.append({"type": "pile_to_deck", "player": old_player,
                    "source_location": old_location, "source_slot": slot,
                    "card": self.describe(state.cards[code]), "deck_player": player,
                    "deck_count": self.deck_sizes[player],
                    "deck_top": new_slot == self.deck_sizes[player] - 1,
                    "grave_count": grave_count, "grave_top": grave_top,
                    "banished_count": len(self.banished[old_player]) if old_location == LOCATION_REMOVED else None})
            if location == LOCATION_REMOVED:
                self.banished[player].insert(new_slot, (code, bool(pos & FACE_UP)))
                if (old_location, old_player) != (location, player):
                    self.record_banish(code, old_player, old_location, slot, player, pos, visible_deck_source)
                    if reason & 0x100008 == 0x100008:
                        self.visual_events[-1]["ritual_material"] = True
            elif location == LOCATION_GRAVE and old_location == LOCATION_DECK:
                card = self.describe(state.graves[player][new_slot])
                self.visual_events.append({"type": "deck_to_grave", "player": old_player,
                                           "destroyed": bool(reason & REASON_DESTROY),
                                           "deck_count": self.deck_sizes[old_player], "grave_player": player,
                                           "grave_count": len(state.graves[player]), "card": card,
                                           "source_card": card if visible_deck_source else None})
            elif location == LOCATION_GRAVE and old_location in (LOCATION_HAND, LOCATION_MZONE) and used_for_fusion:
                self.visual_events.append({"type": "fusion_to_grave", "player": old_player,
                                           "location": old_location, "slot": slot, "hand_index": slot,
                                           "grave_player": player, "grave_count": len(state.graves[player]),
                                           "card": self.describe(state.graves[player][new_slot])})
            elif (not backrow_move and old_location in (LOCATION_MZONE, LOCATION_SZONE) and reason & REASON_DESTROY
                    and not reason & (REASON_BATTLE | REASON_RELEASE)):
                event = {"type": "effect_destroy", "player": old_player, "slot": slot,
                         "location": old_location, "resolution": self.effect_resolution,
                         "source_spell": self.resolving_spell}
                if old_location == LOCATION_SZONE and reason & REASON_LOST_TARGET:
                    event["lost_equip_target"] = True
                # Trap Master / Reaper reveal the selected card before
                # destruction, including the opponent's previously hidden set.
                if old_location==LOCATION_SZONE and not previous & FACE_UP and self.resolving_code in (46461247,33066139):
                    event["reveal_before_destroy"]=self.describe(state.cards[code])
                if location == LOCATION_GRAVE:
                    card = self.describe(state.graves[player][-1])
                    self.events.append(f"{card['name']} went to the Graveyard.")
                    event.update(grave_player=player, grave_count=len(state.graves[player]), card=card)
                self.visual_events.append(event)
            elif backrow_move:
                face_up = bool(pos & FACE_UP)
                if face_up and old_location == LOCATION_HAND:
                    self.hand_activations.add((player, new_slot))
                elif not face_up:
                    self.backrow_set_turn[player, new_slot] = state.turn
                self.spells[player][new_slot] = (code, face_up)
                event = {"type": "spell_arrive" if old_location == LOCATION_HAND else "backrow_transfer",
                         "player": player, "slot": new_slot, "source": (old_player, old_location, slot),
                         "hand_index": slot, "face_up": face_up,
                         "card": self.describe(state.cards[code]) if face_up or player == 0 else None}
                if old_location == LOCATION_DECK:
                    event["deck_count"] = self.deck_sizes[old_player]
                if old_location == LOCATION_REMOVED:
                    event["banished_count"] = len(self.banished[old_player])
                if visible_deck_source or (old_location == LOCATION_REMOVED and previous & FACE_UP):
                    event["source_face"] = self.describe(state.cards[code])
                if from_grave is not None:
                    event.update(grave_count=from_grave["grave_count"], grave_top=from_grave["card"])
                if staged is not None:
                    event['equip_preview_slot'] = staged['preview_slot']
                    event['self_equip_previewed'] = True
                    self.hand_activations.discard((player, new_slot))
                if activation is not None:
                    # The UI transfers the card first, plays its yellow monster flash in
                    # the real S/T slot, then uses the existing equip-copy animation.
                    event["monster_equip_activation"] = {
                        **activation, "player": player, "location": LOCATION_SZONE, "slot": new_slot}
                    self.hand_activations.discard((player, new_slot))
                self.visual_events.append(event)
                self.backrow_arrivals[player, new_slot] = event
            elif location == LOCATION_GRAVE and old_location == LOCATION_SZONE:
                self.visual_events.append({"type": "spell_to_grave", "player": old_player, "slot": slot,
                                           "grave_player": player, "grave_count": len(state.graves[player]),
                                           "card": self.describe(state.cards[code]),
                                           "after_return_shuffle": (old_player, slot, code) in self.returning_spell_sources})
            elif old_location == location == LOCATION_MZONE and old_player != player:
                self.ai_stolen_slots.discard((old_player, slot))
                if self.resolving_code in (4031928, 87910978):
                    self.ai_stolen_slots.add((player, new_slot))
                if self.resolving_code == 45986603:
                    self.ai_equipped_control_slots.add((player, new_slot))
                face_up = bool(pos & FACE_UP)
                monster = state.monsters[player][new_slot]
                card = self.describe_field_monster(player, monster) if face_up or player == 0 else None
                self.visual_events.append({"type": "control_transfer", "player": player, "slot": new_slot,
                                           "old_player": old_player, "old_slot": slot, "face_up": face_up,
                                           "attack": bool(pos & IN_ATTACK), "card": card})
            elif location == LOCATION_MZONE and (old_location == LOCATION_HAND
                    or (old_location != LOCATION_MZONE and reason & REASON_SPSUMMON)):
                face_up = bool(pos & FACE_UP)
                special = bool(reason & REASON_SPSUMMON)
                self.position_locks.add((player, new_slot))
                if not special:
                    self.normal_placements.add(player)
                    if face_up:
                        self.last_normal_summon = (player, new_slot)
                if player != 0 and not face_up:
                    self.events.append("Opponent set a monster.")
                else:
                    name = self.resources.cards[code].name
                    actor = "You" if player == 0 else "Opponent"
                    verb = "Special Summoned" if special else ("summoned" if face_up else "set")
                    self.events.append(f"{actor} {verb} {name}.")
                monster = state.monsters[player][new_slot]
                card = self.describe_field_monster(player, monster) if face_up or player == 0 else None
                if old_location == LOCATION_EXTRA:
                    remaining = list(self.ai_extra_by_seat[old_player])
                    candidate = next((c for c in remaining if c.code == code), None)
                    if candidate is not None:
                        remaining.remove(candidate)
                        self.ai_extra_by_seat[old_player] = tuple(remaining)
                fusion_summon = special and old_location == LOCATION_EXTRA and self.is_fusion_result(player, code)
                if fusion_summon:
                    self.fusion["code"] = code
                    self.queue_fusion_scene()
                    self.fusion = None
                self.visual_events.append({"type": "summon", "player": player, "slot": new_slot,
                                           "hand_index": slot if old_location == LOCATION_HAND else -1,
                                           "face_up": face_up, "card": card,
                                           "attack": bool(pos & IN_ATTACK), "special": special, "fusion": fusion_summon,
                                           "special_tribute": special and self.special_summon_pending
                                           and self.has_field_tribute_picks(),
                                           "grave_source": from_grave if revival else None,
                                           "deck_source": old_player if old_location == LOCATION_DECK else None,
                                           "cyber_jar": cyber_departure,
                                           "deck_count": self.deck_sizes[old_player] if old_location == LOCATION_DECK else None})
                if old_location == LOCATION_HAND and player == self.turn_player:
                    self.pending_tribute = False
                    self.special_summon_pending = False
            elif location == LOCATION_GRAVE and old_location == LOCATION_MZONE:
                name = self.resources.cards[code].name
                self.events.append(f"{name} went to the Graveyard.")
                tribute = bool(reason & REASON_RELEASE)
                battle = bool(reason & REASON_BATTLE)
                if battle:
                    self.clear_prevented_damage()
                if tribute or reason & REASON_DESTROY:
                    card = self.describe(state.graves[player][-1])
                    event = {"type": "tribute" if tribute else "destroy", "player": old_player, "slot": slot,
                             "grave_player": player, "grave_count": len(state.graves[player]),
                             "card": card, "attack": bool(previous & IN_ATTACK), "battle": battle}
                    if battle and len(self.battle_defeats) == 2:
                        event["mutual_battle"] = [list(location) for location in sorted(self.battle_defeats)]
                    material = (old_player, old_location, slot)
                    if tribute and material in self.summon_tribute_picks:
                        event["tribute_order"] = self.summon_tribute_picks.index(material)
                    self.visual_events.append(event)
            elif location == LOCATION_HAND and old_location in (LOCATION_MZONE, LOCATION_SZONE) and reason & REASON_EFFECT:
                self.returned_hand_seats.add(player)
                if self.resolving_spell is not None:
                    self.returning_spell_sources.add(tuple(self.resolving_spell))
                returned = state.hands[player][new_slot]
                public = old_player == 0 or bool(previous & FACE_UP)
                name = self.resources.cards[code].name if public or player == 0 else "A face-down monster"
                self.events.append(f"{name} returned to the hand.")
                self.visual_events.append({"type": "return_to_hand", "player": old_player, "slot": slot,
                                           "hand_player": player, "hand_index": new_slot,
                                           "location": old_location, "attack": bool(previous & IN_ATTACK) if old_location == LOCATION_MZONE else True,
                                           "face_up": bool(previous & FACE_UP),
                                           "card": self.describe(returned) if public or player == 0 or self.debug_mode else None})
            elif location == LOCATION_HAND and old_location == 0 and player == 0 and code == self.outside_card_in_transit:
                self.outside_card_in_transit = None
                card = self.describe(state.hands[player][new_slot])
                self.events.append(f"{card['name']} was added from outside the duel.")
                self.visual_events.append({"type": "return_to_hand", "outside_game": True,
                                           "player": player, "slot": -1, "location": 0,
                                           "hand_player": player, "hand_index": new_slot, "card": card})
            elif location == LOCATION_HAND and old_location in (LOCATION_DECK, LOCATION_GRAVE, LOCATION_EXTRA):
                event = {"type": "add_to_hand", "player": player, "old_player": old_player,
                         "old_location": old_location, "start_index": new_slot,
                         "card": self.describe(state.hands[player][new_slot]) if player == 0 or self.debug_mode else None,
                         "source_card": self.describe(state.hands[player][new_slot])
                         if old_location == LOCATION_GRAVE or cyber_departure else None}
                if old_location == LOCATION_GRAVE:
                    grave = state.graves[old_player]
                    event.update(grave_player=old_player, grave_count=len(grave),
                                 grave_top=self.describe(grave[-1]) if grave else None, grave_source_slot=slot)
                self.visual_events.append(event)
                self.pending_hand_additions[player][new_slot] = (code, event)
            elif location == LOCATION_GRAVE and old_location == LOCATION_HAND:
                card = self.describe(state.graves[player][-1])
                if reason & REASON_DISCARD:
                    self.events.append(f"{'You' if old_player == 0 else 'Opponent'} discarded {card['name']}.")
                self.visual_events.append({"type": "hand_destroy" if reason & REASON_DESTROY else "discard",
                                           "player": old_player, "hand_index": slot,
                                           "grave_player": player, "grave_count": len(state.graves[player]),
                                           "cost": bool(reason & REASON_COST), "card": card})

    def battle_damage_location(self, player, role):
        if role == 1:
            return self.battle_source
        if role == 2:
            return self.battle_target
        return next((location for location in (self.battle_source, self.battle_target)
                     if location is not None and location[0] == player), None)

    def finish_surviving_defender(self):
        if self.defender_sweep is None:
            return
        # Keep a prevented-damage popup from lingering through the sweep and its pauses.
        event_index = self.clear_prevented_damage(self.defender_sweep_index)
        self.visual_events.insert(event_index, self.defender_sweep)
        if not self.after_battle_damage:
            self.visual_events.insert(event_index + 1, {"type": "battle_no_damage", "player": self.turn_player})
        self.defender_sweep = None

    def clear_prevented_damage(self, event_index=None):
        if event_index is None:
            event_index = len(self.visual_events)
        events = [{"type": "battle_damage_clear", "player": player}
                  for player in sorted(self.previewed_battle_damage)]
        self.visual_events[event_index:event_index] = events
        self.previewed_battle_damage.clear()
        return event_index + len(events)

    def record_crush_field_checks(self, activating_seat):
        victim = 1 - activating_seat
        for slot, monster in sorted(self.state.monsters[victim].items()):
            if not monster.face_up or (victim, slot) in self.crush_field_checked:
                continue
            self.crush_field_checked.add((victim, slot))
            self.visual_events.append({"type": "crush_check", "player": victim,
                                       "location": LOCATION_MZONE, "slot": slot,
                                       "card": self.describe(monster.card), "lingering": False})

    @staticmethod
    def order_crush_checks(events):
        # Presentation only. Reconstruct the original hand positions from each
        # native departure, then replay checks in screen order. The core has
        # already resolved the actual effect and determines which cards die.
        result = []
        i = 0
        while i < len(events):
            if events[i]["type"] != "crush_check":
                result.append(events[i])
                i += 1
                continue
            j = i
            allowed = {"crush_check", "hand_destroy", "effect_destroy", "hand_conceal"}
            while j < len(events) and events[j]["type"] in allowed:
                j += 1
            batch = events[i:j]
            checks = {}
            deaths = {}
            removed = {0: [], 1: []}
            for event in batch:
                kind, seat = event["type"], event["player"]
                if kind == "hand_conceal":
                    continue
                zone = LOCATION_HAND if kind == "hand_destroy" else event.get("location")
                slot = event["hand_index"] if kind == "hand_destroy" else event["slot"]
                if zone == LOCATION_HAND:
                    for prior in sorted(removed[seat]):
                        if prior <= slot:
                            slot += 1
                key = (seat, zone, slot)
                if kind == "crush_check":
                    checks[key] = event
                else:
                    deaths[key] = event
                    if zone == LOCATION_HAND:
                        removed[seat].append(slot)
            # Do not silently drop unrelated destruction (e.g. lost equips).
            keys = sorted(checks, key=lambda k: (k[0], k[1] == LOCATION_HAND, k[2]))
            # Native monster slots and both hand strips run in controller order:
            # player 0 left-to-right, player 1 right-to-left on screen.
            emitted = {0: [], 1: []}
            grave_updates = {}
            for event in deaths.values():
                if "grave_player" in event:
                    grave_updates.setdefault(event["grave_player"], []).append(event["grave_count"])
            for counts in grave_updates.values():
                counts.sort()
            for key in keys + [k for k in deaths if k not in checks]:
                seat, zone, slot = key
                current = slot - sum(p < slot for p in emitted[seat]) if zone == LOCATION_HAND else slot
                death = deaths.get(key)
                check = checks.get(key)
                if check is not None:
                    result.append({**check, "slot": current, "destroy_follows": death is not None})
                if death is not None:
                    death = dict(death)
                    if check is not None:
                        death["crush_destruction"] = True
                    if zone == LOCATION_HAND:
                        death["hand_index"] = current
                        emitted[seat].append(slot)
                    if "grave_player" in death:
                        death["grave_count"] = grave_updates[death["grave_player"]].pop(0)
                    result.append(death)
            for seat in sorted({k[0] for k in checks if k[1] == LOCATION_HAND}):
                if j >= len(events) or events[j].get("type") != "hand_shuffle" or events[j].get("player") != seat:
                    result.append({"type": "hand_shuffle", "player": seat})
            i = j
        return result

    def is_crush_card(self, code):
        record = self.resources.cards.get(code)
        return record is not None and record.name.lower().startswith("crush card virus")

    def is_self_equip_candidate(self, code, location):
        record = self.resources.cards.get(code)
        return (record is not None and location in (LOCATION_HAND, LOCATION_MZONE)
                and (code == COCOON_OF_EVOLUTION or bool(record.type & TYPE_UNION)))

    def take_equip_activation(self, code, player, location, slot):
        chain = self.resolving_chain_id
        pending = self.deferred_equip_activations.get(chain)
        if pending is None or self.resolving_code != code or self.resolving_origin is None:
            return None
        # A core hand shuffle may change the sequence before the resolving MOVE.
        # Only the resolving self-equip card is eligible; field slots must still match.
        origin = self.resolving_origin
        if origin[:2] != (player, location) or (location != LOCATION_HAND and origin[2] != slot):
            return None
        return self.deferred_equip_activations.pop(chain)

    def flush_equip_activation(self, chain):
        pending = self.deferred_equip_activations.pop(chain, None)
        if pending is not None:
            self.visual_events.append(pending)

    def monster_activation_event(self, code, player, location, slot, effect="effect"):
        card = self.state.cards.get(code)
        record = self.resources.cards[code]
        return {"type": "monster_activate", "player": player, "name": record.name,
                "location": location, "slot": slot, "effect": effect,
                "monster": bool(record.type & 0x1),
                "battle_destroyed": location == LOCATION_MZONE and (player, slot) in self.battle_defeats,
                "after_battle_damage": self.after_battle_damage,
                "_human_hand_token": self.human_hand_token((player, location, slot)),
                "card": self.describe(card) if card is not None else None}

    def record_monster_activation(self, code, player, location, slot, effect="effect"):
        self.visual_events.append(self.monster_activation_event(code, player, location, slot, effect))

    def record_effect_selection(self,player,locations):
        # The selected grave card is displayed on top before the target
        # flash. This is purely visual: native grave indices are unchanged.
        # Inherent summon grave materials rise on MOVE without a target flash.
        if self.special_summon_pending:
            locations = [target for target in locations if target[1] != LOCATION_GRAVE]
        for seat,zone,slot in locations:
            if zone==LOCATION_GRAVE and 0<=slot<len(self.state.graves[seat]):
                self.record_grave_rise(seat,self.state.graves[seat][slot].code,slot)
        if locations:
            self.visual_events.append({"type":"effect_targets","player":player,"locations":list(locations)})

    def record_grave_rise(self, player, code, slot):
        grave = self.state.graves[player]
        if not 0 <= slot < len(grave) or grave[slot].code != code:
            return None
        card = self.describe(grave[slot])
        self.visual_events.append({"type": "grave_rise", "player": player, "card": card, "slot": slot,
                                   "grave_count": len(grave), "grave_top_id": grave[-1].code})
        return card

    def record_banish(self, code, source, location, slot, owner, pos, visible_deck_source):
        card = self.decks_visible_card(code) if pos & FACE_UP else None
        self.events.append(f"{card['name'] if card else 'A card'} was banished.")
        event = {"type": "banish", "player": source, "location": location, "slot": slot,
                 "owner": owner, "count": len(self.banished[owner]), "card": card}
        if location == LOCATION_GRAVE:
            grave = self.state.graves[source]
            event.update(grave_count=len(grave), grave_top=self.describe(grave[-1]) if grave else None)
        elif location == LOCATION_DECK:
            event["deck_count"] = self.deck_sizes[source]
            if visible_deck_source:
                event["source_card"] = self.decks_visible_card(code)
        self.visual_events.append(event)

    def reveal_cyber_card(self, player, code):
        if self.cyber_revealed[player] == code:
            return
        card = self.decks_visible_card(code)
        if card is not None:
            self.cyber_revealed[player] = code
            self.visual_events.append({"type": "deck_reveal", "player": player, "card": card,
                                       "keep_visible": True})

    def catalog_card(self, code):
        card = self.state.cards.get(code)
        if card is None:
            record = self.resources.cards.get(code)
            if record is not None:
                card = Card(code, record.attack, record.defense, record.level & 0xFF)
        return card

    def ensure_tracked_card(self, code):
        # Actual native moves/draws may introduce script-created cards or
        # alternate passcodes that were not in the initial deck lists.
        if code and code not in self.state.cards:
            card = self.catalog_card(code)
            if card is None:
                raise RuntimeError(f"Native engine returned unknown card {code}.")
            self.state.cards[code] = card

    def decks_visible_card(self, code):
        card = self.catalog_card(code)
        return self.describe(card) if card is not None else None

    def conceal_hand(self, player):
        self.state.known_hand[1-player].clear()
        revealed = self.revealed_hands[player]
        if revealed:
            self.visual_events.append({"type": "hand_conceal", "player": player, "slots": list(revealed)})
            revealed.clear()

    def deck_top(self, player):
        return self.decks_visible_card(self.visible_deck_cards[player].get(0))

    def clear_deck_top(self, player):
        visible = self.visible_deck_cards[player]
        if 0 in visible:
            self.visual_events.append({"type": "deck_top", "player": player, "card": None})
        visible.clear()

    def record_position(self, player, slot, pos, kind, opening_stats=False):
        face_up = bool(pos & FACE_UP)
        monster = self.state.monsters[player][slot]
        card = None
        if face_up or player == 0:
            card = self.describe_field_monster(player, monster) if opening_stats else self.describe(monster.card)
        self.visual_events.append({"type": kind, "player": player, "slot": slot,
                                   "battle_flip": kind == "reveal" and bool(
                                       self.resources.cards[monster.card.code].type & TYPE_FLIP),
                                   "card": card, "face_up": face_up, "attack": bool(pos & IN_ATTACK)})

    def has_field_tribute_picks(self):
        return bool(self.summon_tribute_picks) and all(
            location == LOCATION_MZONE for _, location, _ in self.summon_tribute_picks)

    def is_ai(self, player):
        return player == 1 or self.self_play

    def advance(self):
        """Process to a human decision, an AI animation beat, or the result."""
        if self.result or self.waiting:
            return self.snapshot()
        if self.deferred_tribute is not None:
            player, choice, action = self.deferred_tribute
            self.deferred_tribute = None
            self.respond(player, choice, action)
        if self.frames_processed == 0:
            self.visual_events.append({"type": "duel_start", "player": self.turn_player})
        while self.frames_processed < 12000:
            if self.deferred_native_prompt is not None:
                # The core is still waiting for this exact prompt. Do not process
                # it again or record its messages twice after the visual barrier.
                batch = [self.deferred_native_prompt]
                self.deferred_native_prompt = None
                status = AWAITING
            else:
                self.frames_processed += 1
                status, data = self.duel.process()
                batch = list(messages(data))
                for kind, body in batch:
                    self.record(kind, body)
                    if self.result:
                        return self.snapshot()
                if not self.resolving_chain and self.new_field is not None:
                    self.publish_field_scene()
                if not self.self_play and any(event["type"] == "field_scene" for event in self.visual_events):
                    if status == AWAITING and batch:
                        self.deferred_native_prompt = batch[-1]
                        return self.snapshot()
                    if status == CONTINUE:
                        return self.snapshot()
            if status == CONTINUE and any(event["type"] == "turn" for event in self.visual_events):
                # Publish the completed End Phase resets before the next turn's actions.
                return self.snapshot()
            if status == CONTINUE and not self.resolving_chain and any(
                    event["type"] == "equip" or (event["type"] == "backrow_transfer" and "equip" in event)
                    for event in self.visual_events):
                # Publish resolved equipment and live stats before the AI can
                # submit another action (particularly a phase change).
                return self.snapshot()
            if status != AWAITING:
                if status == CONTINUE:
                    continue
                raise RuntimeError(f"The duel stopped without a result (status {status}).")
            if not batch:
                raise RuntimeError("The engine requested a response without a prompt.")
            kind, body = batch[-1]
            player, actions = decode_prompt(kind, body, include_cancel=True)
            if kind in (IDLE, BATTLE) and player == 0 and self.refresh_house_rules(actions):
                continue
            if kind in (IDLE, BATTLE) and not self.is_ai(player) and self.debug_mode != self.native_debug_mode:
                # A UI request may arrive during a chain or the opponent's turn.
                # Apply the native rule change at the first legal command, never
                # inject a response into an unrelated selection prompt.
                label = "debug_enable" if self.debug_mode else "debug_disable"
                toggle = next((action for action in actions if action.label == label), None)
                if toggle is not None:
                    self.core.respond(self.duel.handle, toggle.response, len(toggle.response))
                    self.native_debug_mode = self.debug_mode
                    continue
            if kind == SORT_CHAIN:
                # The engine requires rank bytes for simultaneous effects.
                # Preserve native order for both seats.
                response = actions[0].response
                self.core.respond(self.duel.handle, response, len(response))
                continue
            if self.self_play:
                # The human debug menu is never a legal AI policy choice.
                actions = [action for action in actions
                           if not action.debug_reposition and not action.label.startswith("debug_")]
                if not actions:
                    raise RuntimeError(f"No non-debug actions for native prompt {kind}.")
            if kind == SELECT_POSITION and self.resolving_code == 34124316 and actions:
                self.reveal_cyber_card(player, actions[0].code)
            field_tributes = [pick for pick in self.summon_tribute_picks if pick[1] == LOCATION_MZONE]
            if kind == PLACE and field_tributes:
                index = -1 if self.special_summon_pending else 0
                seat, _, slot = field_tributes[index]
                if (self.pending_tribute or self.special_summon_pending) and seat == player:
                    preferred = bytes((player, LOCATION_MZONE, slot))
                    if any(action.response == preferred for action in actions):
                        self.core.respond(self.duel.handle, preferred, len(preferred))
                        continue
            if self.is_ai(player) and self.attack_cost_source is not None and self.attack_cost_source[0]==player and kind not in (IDLE,BATTLE):
                # An attack already chosen must pay its mandatory release cost.
                # Restrict to Panther Warrior and native own-monster candidates.
                source_slot=self.attack_cost_source[1]
                source=self.state.monsters[player].get(source_slot)
                if source and source.card and source.card.code==42035044:
                    offers=[a for a in actions if a.target and a.target[:2]==(player,LOCATION_MZONE)
                            and a.target[2]!=source_slot and a.label in ("select_card","select_toggle")]
                    if offers and any(a.label in ("cancel_selection","finish_selection") for a in actions):
                        def sacrifice(a):
                            m=self.state.monsters[player].get(a.target[2])
                            return (0 if (player,a.target[2]) in self.ai_stolen_slots else 1,
                                    max(m.card.attack,m.card.defense) if m and m.card else 0)
                        chosen=min(offers,key=sacrifice)
                        self.core.respond(self.duel.handle,chosen.response,len(chosen.response))
                        continue
            if kind == BATTLE:
                self.visual_events.extend(self.pending_attack_costs)
                self.pending_attack_costs = []
                self.attack_cost_source = None
                self.state.attacker = None
                self.attack_ready = [action.origin[2] for action in actions if action.label == "attack"]
                for event in reversed(self.visual_events):
                    if event["type"] == "phase" and event["phase"] == "battle":
                        event["attack_slots"] = self.attack_ready.copy()
                        break
            if kind == ANNOUNCE_NUMBER and self.resolving_code == BIG_EYE:
                # The imported script asks for a count but always sorts the whole group.
                choice = max(actions, key=lambda action: action.code)
                self.core.respond(self.duel.handle, choice.response, len(choice.response))
                continue
            if kind in (IDLE, BATTLE):
                self.last_normal_summon = None
                self.pending_tribute = False
                self.pending_tribute_code = 0
                self.ai_plan_intents[player] = {}
                self.activating_code = None
                self.special_summon_pending = False
                self.summon_tribute_picks.clear()
                self.confirmed_targets.clear()
                self.fusion = None
            hint = self.state.selection_hints.pop(player, None)
            if (self.is_ai(player) and kind == SELECT_CARD and hint == ATTACK_TARGET_HINT
                    and self.battle_source is not None and self.battle_source[0] == player):
                # The first attack announcement cleared the attacker's selection state.
                # During a replay, rank the newly offered targets as battle choices.
                targets = [action for action in actions if action.label == "select_card"]
                if targets:
                    self.state.attacker = self.battle_source
                    actions = targets
            view = self.state.observe(player)
            if self.is_ai(player):
                # Query effective Levels of our own hand monsters when Ocean is
                # present. Keep the printed card catalog immutable.
                if any(code==295517 and face for row in self.spells
                       for code,face in row.values()):
                    def effective_hand_level(card,slot):
                        if not self.resources.cards[card.code].type&1:
                            return card
                        level=self.duel.card_level(player,LOCATION_HAND,slot)
                        return replace(card,level=level) if level is not None else card
                    view=replace(view,hand=tuple(effective_hand_level(c,i) for i,c in enumerate(view.hand)))
                # Predict from actual public combat stats, including equipment.
                # Never query an unknown opposing monster for hidden information.
                def current_stats(monster, seat):
                    if monster.card is None or not monster.face_up:
                        return monster
                    stats = self.duel.monster_stats(seat, monster.slot)
                    loc = seat * 16 + monster.slot
                    flags = self.ai_capabilities.get(loc, 0)
                    card = replace(monster.card, attack=stats[0], defense=stats[1]) if stats is not None else monster.card
                    return replace(monster, card=card, cannot_attack=bool(flags & 1),
                                   cannot_change_position=bool(flags & 2), disabled=bool(flags & 4),
                                   cannot_direct_attack=bool(flags & 8), battle_target_restricted=bool(flags & 16),
                                   effect_target_restricted=bool(flags & 32), effect_protection=bool(flags & 64),
                                   battle_protection=bool(flags & 128),
                                   protected_against=tuple(other % 16 for source, other in self.ai_battle_protection if source == loc),
                                   capabilities_known=loc in self.ai_capabilities)
                view = replace(view,
                               own=tuple(current_stats(m, player) for m in view.own),
                               opposing=tuple(current_stats(m, 1-player) for m in view.opposing),
                               attacking=current_stats(view.attacking, player) if view.attacking else None,
                               attack_lock_sources=tuple((source // 16 != player, source % 16, victim % 16)
                                   for victim, source in self.ai_attack_locks if victim // 16 == player))
            if kind != CHAIN and len(view.hand) != self.count(player, LOCATION_HAND):
                raise RuntimeError("Tracked hand size differs from the engine.")
            self.grave_tribute_prompt = player == 0 and kind == SELECT_UNSELECT and hint == GRAVE_TRIBUTE_HINT
            grave_procedure = next((action for action in actions
                                    if action.label == "select_option" and action.code == GRAVE_TRIBUTE_PROCEDURE), None)
            if (player == 0 and grave_procedure is not None
                    and all(action.code in (1, GRAVE_TRIBUTE_PROCEDURE) for action in actions)):
                self.core.respond(self.duel.handle, grave_procedure.response, len(grave_procedure.response))
                continue
            offer = self.equip_activation_offer
            if hint == 518 and offer is not None and offer["player"] == player:
                self.equip_activation_offer = None
                vacant = next((slot for slot in range(5) if slot not in self.spells[player]), None)
                if vacant is not None:
                    self.equip_preview = {**offer, "preview_slot": vacant}
                    self.visual_events.append({"type": "self_equip_preview", **self.equip_preview})
            if kind in (IDLE, BATTLE):
                self.ritual = None
                self.equip_activation_offer = None
                self.equip_preview = None
            summon_tribute = (self.special_summon_pending and kind == SELECT_UNSELECT
                              and hint == RELEASE_SELECTION_HINT)
            choices = scoped_choices(view, player, actions, self.pending_tribute, hint, self.state.cards,
                                     self.resources.cards, summon_tribute=summon_tribute)
            if self.grave_tribute_prompt:
                choices = tuple(replace(choice, action=(
                    "tribute" if actions[choice.index].label == "select_toggle" else "untribute"
                ) if actions[choice.index].target[1] == LOCATION_MZONE else actions[choice.index].label)
                    if actions[choice.index].label in ("select_toggle", "unselect_toggle") else choice
                    for choice in choices)
            # The native summon/set hint distinguishes a monster to summon
            # from an ordinary hand selection (which may be a discard).
            if hint in (508, 509, 510):
                choices = tuple(replace(c, action="effect_summon_target", card=view.hand[actions[c.index].target[2]])
                    if actions[c.index].label == "select_card" and actions[c.index].target
                    and actions[c.index].target[:2] == (player, LOCATION_HAND) else c for c in choices)
            if hint == 509:
                converted = []
                for c in choices:
                    raw = actions[c.index]
                    target = raw.target
                    candidate = (view.hand[target[2]] if target and target[:2] == (player, LOCATION_HAND)
                                 else self.state.cards.get(raw.code))
                    if raw.label == "select_card" and candidate and self.resources.cards[candidate.code].type & 0x80:
                        c = replace(c, action="ritual_target", card=candidate)
                    converted.append(c)
                choices = tuple(converted)
            if self.is_ai(player) and not any(c.action == "ritual_target" for c in choices) and any(c.action == "effect_summon_target" for c in choices):
                choice = max((c for c in choices if c.action == "effect_summon_target"),
                             key=lambda c: max(c.card.attack, c.card.defense))
                self.respond(player, choice, actions[choice.index])
                continue
            if self.is_ai(player) and any(c.action == "ritual_target" for c in choices):
                intent=self.ai_plan_intents[player]
                choice = max((c for c in choices if c.action == "ritual_target"),
                             key=lambda c:(intent.get("role")=="ritual" and c.card.code==intent.get("code"),
                                           c.card.attack+(2000 if c.card.code==64631466 and view.opposing else 0)))
                self.respond(player, choice, actions[choice.index])
                continue
            if kind == SELECT_SUM:
                raw = actions[0]
                groups = list(sum_combinations(raw))
                if not groups:
                    raise RuntimeError("No valid material sum in native prompt.")
                if self.is_ai(player):
                    from ai.ritual_policy import RITUAL, BOSS_RITUALS, view_material_cost
                    def cost(group):
                        if self.resolving_code in (RITUAL, CUSTOM_CARD_CODE, *BOSS_RITUALS):
                            return sum(view_material_cost(view,self.state.cards.get(raw.candidate_codes[i]),
                                                         raw.targets[i][1],raw.targets[i][2]) for i in group)
                        return sum(hand_value(self.state.cards[raw.candidate_codes[i]], view)
                                   if raw.candidate_codes[i] in self.state.cards else 20 for i in group)
                    chosen = min(groups, key=cost)
                    intent=self.ai_plan_intents[player]
                    if intent.get("role")=="ritual" and self.resolving_code==intent.get("source"):
                        from ai.predictive import fusion_group_indices
                        expected=fusion_group_indices(intent,raw.targets,raw.candidate_codes,player,(1,len(raw.targets)))
                        if expected is not None:
                            chosen=next((g for g in groups if set(g)==set(expected)),chosen)
                    self.core.respond(self.duel.handle, action_response(raw, chosen), len(action_response(raw, chosen)))
                    continue
            self.fusion_material_prompt = hint == FUSION_MATERIAL_HINT
            if self.fusion_material_prompt:
                if self.fusion is None or self.fusion["player"] != player:
                    self.start_fusion(player, 0)
                self.fusion["minimum"] = unpack_from("<I", body, 3)[0] if kind == SELECT_UNSELECT else 0
            if kind == SELECT_POSITION and self.is_fusion_result(player, actions[0].code):
                self.fusion["code"] = actions[0].code
                self.queue_fusion_scene()
            # Damage-calculation chain windows precede final battle damage.
            # ATK changes, prevention and redirection can invalidate the
            # preliminary amount and even change which player takes damage.
            # Only confirmed DAMAGE normally publishes a popup; Kuriboh's
            # decision window below explicitly requests the native preview.
            if not self.is_ai(player) and kind != CHAIN:
                available = [self.present(choice, actions[choice.index], hint) for choice in choices
                             if choice.action in PRESENT_ACTIONS
                             and (not actions[choice.index].debug_reposition or self.native_debug_mode)
                             and (choice.action != "add_random_spell_trap" or self.outside_cards)]
                if not available:
                    raise RuntimeError(f"This build cannot present engine prompt {kind}.")
                self.identifier += 1
                self.waiting = (kind, actions, choices, available)
                return self.snapshot()
            if not self.is_ai(player) and kind == CHAIN:
                # A forced MSG_SELECT_CHAIN has no pass response. Let the core
                # dictate legality and ordering, including off-field triggers.
                forced_chains = [choice for choice in choices if choice.action == "chain"]
                if forced_chains and not any(choice.action == "pass_chain" for choice in choices):
                    # Global/engine bookkeeping effects have no physical card
                    # (code and location zero). They still require a native
                    # response, but are not player-facing chain-order choices.
                    visible_chains = [choice for choice in forced_chains
                                      if not (actions[choice.index].code == 0
                                              and actions[choice.index].origin[1] == 0)]
                    if len(visible_chains) <= 1:
                        # Keep native order, including internal effects; the core
                        # will issue another prompt for any remaining triggers.
                        choice = forced_chains[0]
                        self.respond(player, choice, actions[choice.index])
                        continue
                    available = []
                    for choice in visible_chains:
                        action = actions[choice.index]
                        presented = self.present(choice, action)
                        record = self.resources.cards.get(action.code)
                        presented["mandatory_chain_order"] = True
                        presented["card_name"] = record.name if record is not None else str(action.code)
                        available.append(presented)
                    self.identifier += 1
                    self.waiting = (kind, actions, choices, available)
                    return self.snapshot()
                # MSG_SELECT_CHAIN begins with player, special-count, forced.
                # Preserve native timing and let the UI choose its response policy.
                pass_choice = next((choice for choice in choices if choice.action == "pass_chain"), None)
                player_chains = [choice for choice in choices if choice.action == "chain"
                                 and actions[choice.index].code in self.resources.cards]
                if pass_choice is not None:
                    if not player_chains:
                        self.respond(player, pass_choice, actions[pass_choice.index])
                        continue
                    available = [self.present(choice, actions[choice.index]) for choice in player_chains]
                    # Kuriboh specifically needs the native preliminary damage
                    # displayed before the decision, without deducting any LP.
                    # Do not publish speculative previews for other chain windows.
                    if any(actions[choice.index].code == 40640057 for choice in player_chains):
                        amount = self.pending_battle_damage.get(player, 0)
                        if amount > 0 and player not in self.previewed_battle_damage:
                            preview = {"type": "battle_damage_preview", "player": player, "amount": amount}
                            damaged = self.battle_damage_location(player, 0)
                            if damaged is not None:
                                preview["damage_location"] = damaged
                            self.visual_events.append(preview)
                            self.previewed_battle_damage.add(player)
                    passing = self.present(pass_choice, actions[pass_choice.index])
                    passing["chain_special_count"] = body[1]
                    available.append(passing)
                    self.identifier += 1
                    self.waiting = (kind, actions, choices, available)
                    return self.snapshot()
            if self.is_ai(player):
                # Query the public equip relationship as well as recorded moves:
                # control can be applied on a later adjust, after chain resolution.
                equip_links=[]
                snatch_targets=set()
                absorbed={}
                for seat in (0,1):
                    for slot,(code,face) in self.spells[seat].items():
                        target=self.duel.equip_target(seat,slot)
                        if target is None:continue
                        row=view.own if target[0]==player else view.opposing
                        monster=next((m for m in row if m.slot==target[1]),None)
                        record=self.resources.cards.get(code)
                        is_absorbed=bool(monster and monster.card and monster.card.code==64631466 and
                                         ((not face) or (record and record.type&1)))
                        if is_absorbed:
                            visible_code=code if face or seat==player else 0
                            absorbed[target]=visible_code
                            equip_links.append((seat!=player,target[0]!=player,target[1],visible_code))
                        elif face:
                            equip_links.append((seat!=player,target[0]!=player,target[1],code))
                            if code==45986603:snatch_targets.add(target)
                view=replace(view,own=tuple(replace(m,absorbed_card=absorbed.get((player,m.slot),-1)) for m in view.own),
                             opposing=tuple(replace(m,absorbed_card=absorbed.get((1-player,m.slot),-1)) for m in view.opposing))
                if kind==IDLE:
                    self.ai_battle_allowed[player]=any(choice.action=="battle_phase" for choice in choices)
                pending=set(self.ai_pending_gate_links.values())
                active_backrows=tuple(tuple(code for slot,(code,face) in self.spells[seat].items()
                                           if face and (seat,slot,code) not in pending)
                                      for seat in (player,1-player))
                set_spells=tuple((slot,code) for slot,(code,face) in self.spells[player].items()
                                 if not face and code in self.resources.cards and self.resources.cards[code].type&2)
                # The native engine enforces the actual next-own-turn rule.
                # Old set spells are only projected during our own main phase.
                ready_spells=tuple(self.state.cards[code] for slot,code in set_spells
                                   if code in self.state.cards and self.turn_player==player
                                   and self.backrow_set_turn.get((player,slot),-1)<self.state.turn)
                # Decree/Jinzo disabled traps can become active after the
                # suppressor leaves; don't label those permanently disabled.
                from ai.floodgates import JINZO, ROYAL_DECREE, BACKROW_GATES
                jinzo_live=any(m.face_up and m.card and m.card.code==JINZO and not m.disabled
                               for m in (*view.own,*view.opposing))
                decree_live=any(code==ROYAL_DECREE and face and (seat,slot) not in self.ai_disabled_backrow
                                and (seat,slot,code) not in pending
                                for seat in (0,1) for slot,(code,face) in self.spells[seat].items())
                disabled=tuple(code for seat,slot in self.ai_disabled_backrow
                               for code,face in (self.spells[seat].get(slot,(0,False)),)
                               if face and code in BACKROW_GATES and not (jinzo_live or decree_live and code!=ROYAL_DECREE))
                commitments = [entry for key,entry in self.ai_pronged_commitments.items()
                               if key[0] == player and (kind in (CHAIN,IDLE,BATTLE) or key != self.ai_pronged_selecting)]
                current_key=self.ai_pronged_selecting
                active_plan=(current_key is not None and current_key[0]==player and kind not in (CHAIN,IDLE,BATTLE))
                pronged_plan=self.ai_pronged_plans.get(current_key,((),None)) if active_plan else ((),None)
                pronged_selected=self.ai_pronged_commitments.get(current_key,(set(),set())) if active_plan else (set(),set())
                from ai.simon_exodia import viable
                lost_pieces = self.ai_exodia_transferred[player] | {code for code,_ in self.banished[player]}
                exodia_live = self.ai_exodia_decks[player] and viable(
                    self.ai_deck_counts[player], (c.code for c in view.hand),
                    (c.code for c in self.state.graves[player]),
                    (m.card.code for m in view.own if m.card),
                    (code for code,_ in self.spells[player].values()), lost_pieces)
                view = replace(view,
                               exodia_possible=exodia_live,
                               reserved_removal_slots=tuple(sorted(slot for seat,slot in self.ai_removal_targets if seat == player)),
                               end_phase=self.phase[0]=="end",
                               pending_attack_lock_slots=tuple(sorted({slot for cid,targets in self.ai_lock_commitments.items()
                                   if self.chain_visual_links.get(cid,{}).get("player")==player
                                   and self.chain_visual_links.get(cid,{}).get("code") in (18807108,18807109,29267084)
                                   and cid not in self.ai_finished_defense_links
                                   and not any(later>cid and info.get("player")!=player
                                               and later not in self.ai_finished_defense_links
                                               for later,info in self.chain_visual_links.items())
                                   for seat,slot in targets if seat!=player})),
                               pending_defensive_links=tuple(
                                   (info["code"],tuple(sorted((seat!=player,slot)
                                      for seat,slot in self.ai_lock_commitments.get(cid,()))))
                                   for cid,info in self.chain_visual_links.items()
                                   if info.get("player")==player and info.get("code")
                                   and cid not in self.ai_finished_defense_links
                                   and not any(later>cid and other.get("player")!=player
                                               and later not in self.ai_finished_defense_links
                                               for later,other in self.chain_visual_links.items())),
                               reserved_backrow_targets=tuple(sorted({(seat!=player,slot) for targets in self.ai_backrow_commitments.values()
                                   for seat,slot in targets})),
                               threatened_own_backrow_slots=tuple(sorted({slot for cid,targets in self.ai_backrow_commitments.items()
                                   if self.chain_visual_links.get(cid,{}).get("player")!=player
                                   for seat,slot in targets if seat==player})),
                               pronged_reserved_own=tuple(sorted({slot for entry in commitments for slot in entry[0]})),
                               pronged_reserved_enemy=tuple(sorted({slot for entry in commitments for slot in entry[1]})),
                               pronged_unconfirmed=any(len(entry[0]) != 2 or len(entry[1]) != 1 for entry in commitments),
                               pronged_plan_own=pronged_plan[0],
                               pronged_plan_enemy=pronged_plan[1],
                               pronged_selected_own=tuple(sorted(pronged_selected[0])),
                               pronged_selected_enemy=tuple(sorted(pronged_selected[1])),
                               classic_field_spells=self.classic_field_spells,
                               active_own_backrow=active_backrows[0],active_opposing_backrow=active_backrows[1],
                               disabled_floodgates=disabled,
                               set_spell_codes=tuple(code for _,code in set_spells),
                               ready_set_spells=ready_spells,
                               opposing_newly_set_backrow_slots=tuple(sorted(slot for slot,(_,face) in self.spells[1-player].items()
                                    if not face and self.backrow_set_turn.get((1-player,slot))==self.state.turn)),
                                newly_set_backrow_slots=tuple(slot for slot,code in set_spells
                                                           if self.backrow_set_turn.get((player,slot))==self.state.turn), own_grave=tuple(self.state.graves[player]),
                               opposing_grave=tuple(self.state.graves[1-player]),
                               own_backrow=tuple(code for code, _ in self.spells[player].values()),
                               opposing_backrow=tuple(code if face else None for code, face in self.spells[1-player].values()),
                               effect_code=self.resolving_code or self.activating_code or 0,
                               normal_available=player not in self.normal_placements and self.turn_player == player,
                               battle_available=self.turn_player == player and self.phase[0] == "main" and self.ai_battle_allowed[player],
                               equip_links=tuple(sorted(equip_links)),
                               attack_declarations_blocked=1-player in self.ai_lingering_roar,
                               opposing_battle_protected=1-player in self.ai_lingering_waboku,
                               own_battle_protected=player in self.ai_lingering_waboku,
                               opposing_attack_declarations_blocked=player in self.ai_lingering_roar,
                               # An older set MST/Dust Tornado is a real
                               # chain-window answer even if not offered in
                               # the current idle command list.
                               battle_removal_available=any(
                                   code in (5318639,60082869) and not face and
                                   self.backrow_set_turn.get((player,slot),-1)<self.state.turn
                                   for slot,(code,face) in self.spells[player].items())
                                   and any(m.card and m.in_attack and m.card.attack>1000 for m in view.own),
                               swords_locked_slots=tuple(m.slot for m in view.own if m.cannot_attack and
                                   any(victim==player*16+m.slot and source//16!=player and
                                       self.spells[1-player].get(source%16)==(SWORDS_OF_REVEALING_LIGHT,True)
                                       for victim,source in self.ai_attack_locks)
                                   and all(self.spells[source//16].get(source%16)==(SWORDS_OF_REVEALING_LIGHT,True)
                                           for victim,source in self.ai_attack_locks if victim==player*16+m.slot)),
                               deck_count=self.deck_sizes[player],
                               own_deck_counts=tuple(sorted((code,n) for code,n in self.ai_deck_counts[player].items() if n>0)),
                               races=tuple((code, self.resources.cards[code].race) for code in self.state.cards),
                               stolen_slots=tuple(m.slot for m in view.own if
                                   ((player,m.slot) in self.ai_stolen_slots or self.ai_capabilities.get(player*16+m.slot, 0) & 256)
                                   and self.duel.card_owner(player, LOCATION_MZONE, m.slot) == 1-player),
                               equipped_control_slots=tuple(m.slot for m in view.own if
                                   ((player,m.slot) in self.ai_equipped_control_slots or (player,m.slot) in snatch_targets)
                                   and self.duel.card_owner(player, LOCATION_MZONE, m.slot) == 1-player),
                               opposing_deck_count=self.deck_sizes[1-player],
                               extra_cards=self.ai_extra_by_seat[player],
                               card_types=tuple((code, self.resources.cards[code].type) for code in self.state.cards),
                               card_attributes=tuple((code,self.resources.cards[code].attribute) for code in self.state.cards),
                               crush_card_codes=tuple(code for code in self.state.cards if self.is_crush_card(code)),
                               original_attacks=tuple((code, self.resources.cards[code].attack) for code in self.state.cards),
                               original_defenses=tuple((code,self.resources.cards[code].defense) for code in self.state.cards),
                               relinquished_used_slots=tuple(slot for seat,slot in self.ai_relinquished_used if seat==player),
                               own_face_up_backrow=tuple(code for code, face in self.spells[player].values() if face),
                               opponent_turn=self.turn_player != player,
                               main_phase_2=self.phase[0] == "main2",
                               known_opposing_hand=tuple(self.state.cards[code] for code in self.state.known_hand[player].values() if code in self.state.cards),
                               battle_active=self.phase[0] == 'battle',
                               selection_hint=hint,
                               damage_step=self.in_damage_step,
                               battle_damage_resolved=self.after_battle_damage,
                               pending_battle_damage=self.pending_battle_damage.get(player),
                               opposing_attacked_slots=tuple(sorted(slot for seat,slot in self.attacked_slots if seat!=player)),
                               ready_trap_codes=tuple(code for slot,(code,face) in self.spells[player].items()
                                   if not face and self.resources.cards.get(code) is not None
                                   and self.resources.cards[code].type&4
                                   and self.backrow_set_turn.get((player,slot),-1)<self.state.turn),
                               incoming_attacker_slot=self.battle_source[1] if self.battle_source and self.battle_source[0]!=player else None,
                               incoming_target_slot=self.battle_target[1] if self.battle_target and self.battle_target[0]==player else None,
                               own_attacker_slot=self.battle_source[1] if self.battle_source and self.battle_source[0]==player else None,
                               own_attack_target_slot=self.battle_target[1] if self.battle_target and self.battle_target[0]!=player else None,
                               battle_ready_slots=tuple(self.attack_ready) if self.phase[0]=='battle' else None,
                               chain_code=next(reversed(self.chain_visual_links.values()), {}).get('code', 0),
                               chain_origin_zone=next(reversed(self.chain_visual_links.values()), {}).get('location',0),
                               backrow_slots=tuple((seat!=player,slot,code if face or seat==player else None,face)
                                                   for seat in (player,1-player)
                                                   for slot,(code,face) in sorted(self.spells[seat].items())),
                               chain_sources=tuple((link["player"]!=player,link["location"],link["slot"],link["code"])
                                                   for link in self.chain_visual_links.values()
                                                   if link.get("player") in (0,1) and link.get("location") is not None
                                                   and link.get("slot") is not None and link.get("code")),
                               chain_is_own=next(reversed(self.chain_visual_links.values()), {}).get('player') == player,
                               position_locks=tuple(slot for seat, slot in self.position_locks if seat == player),
                               extra_tribute_slots=tuple(slot for seat, slot in self.ai_extra_tributes if seat == player),
                               wave_motion_turns=tuple((seat!=player,slot,n) for (seat,slot),n in self.ai_wave_motion_turns.items() if self.spells[seat].get(slot)==(38992735,True)),
                               opposing_normal_summon_slot=(self.last_normal_summon[1] if self.last_normal_summon is not None
                                   and self.last_normal_summon[0] != player else None))
                choices = tuple(self.yugi_choice(choice, actions[choice.index], player, view) for choice in choices)
                darkness=next((c for c in choices if c.action in ('activate','chain') and (c.card.code if c.card else c.source_code)==78637313),None)
                if darkness is not None and view.chain_code in (83764718,83764719) and not view.chain_is_own:
                    from ai.floodgates import from_view
                    target=self.ai_reborn_target
                    stronger=any(m.card and (player,m.slot) in self.ai_reborn_slots and (target is None or m.card.attack>target.attack) for m in view.own)
                    if not stronger and not from_view(view).trap_negated and not from_view(view).trap_prohibited:
                        from ai.decks.beatdown import ScoredChoice
                        ranked=[ScoredChoice(c,{'call_of_darkness_reborn_response':100 if c.index==darkness.index else -100}) for c in choices]
                        self.decision_logs[player].record(view,choices,ranked,darkness,self.phase,kind,False,self.resources)
                        self.respond(player,darkness,actions[darkness.index])
                        continue
                if any(c.action=='select_option' for c in choices) and (self.resolving_code or self.activating_code)==86198326:
                    # The script requests ATK (option zero) or DEF (option one)
                    # after selecting the equipped Machine.
                    targets=[slot for seat,zone,slot in self.confirmed_targets if seat==player and zone==LOCATION_MZONE]
                    target=next((m for m in view.own if m.slot in targets),None)
                    if target is None:
                        target=next((m for m in view.own if any(not enemy and not victim_enemy and slot==m.slot and code==86198326 for enemy,victim_enemy,slot,code in view.equip_links)),None)
                    option=1 if target and not target.in_attack else 0
                    wanted=next((c for c in choices if actions[c.index].code==(86198326<<20)+option),None)
                    if wanted is not None:
                        self.respond(player,wanted,actions[wanted.index])
                        continue
                # A replay is optional: legality alone does not justify
                # continuing an attack after the opponent changes the field.
                if kind==YES_NO and actions[0].description==ATTACK_REPLAY_QUESTION:
                    from ai.predictive import possible_targets, stat, initial, attack_step, battle_reward
                    from ai.decks.beatdown import ScoredChoice
                    source=self.battle_source or self.state.attacker
                    attacker=next((m for m in view.own if source and source[0]==player and m.slot==source[1] and m.card),None)
                    worthwhile=False
                    if attacker is not None and not view.opposing_battle_protected:
                        from ai.predictive import metalmorph_slots, pendant_links, morph_targets, dynamic_battle_context
                        state=initial(view)
                        for target in possible_targets(attacker,view.opposing):
                            # Never crash into a known superior monster just
                            # because another attacker could profit afterward.
                            if target is not None and target.card is None and stat(attacker,True)<=1000:
                                continue
                            outcome=attack_step(state.own,state.opp,state.life,state.enemy_life,attacker,target,
                                morph_targets(state),state.own_battle_protected,metalmorph_slots(state),
                                pendant_links(state),dynamic_battle_context(state),toon_cost_paid=True)
                            if outcome.life<=0:continue
                            if outcome.enemy_life<=0 or (battle_reward(outcome,view.life,view.opposing_life)>0
                                and (outcome.enemy_life<view.opposing_life or len(outcome.opp)<len(view.opposing) or outcome.gain>0)):
                                worthwhile=True
                                break
                    wanted=next((c for c in choices if c.action==("yes" if worthwhile else "no")),None)
                    if wanted is not None:
                        ranked=[ScoredChoice(c,{"reevaluate_attack_replay":100 if c.index==wanted.index else -100}) for c in choices]
                        self.decision_logs[player].record(view,choices,ranked,wanted,self.phase,kind,False,self.resources)
                        self.respond(player,wanted,actions[wanted.index])
                        continue
                # Core description 31 asks whether to bypass opposing monsters.
                if kind==YES_NO and actions[0].description==31 and self.attack_cost_source is not None and self.attack_cost_source[0]==player:
                    attacker=next((m for m in view.own if m.slot==self.attack_cost_source[1] and m.card),None)
                    if attacker is not None:
                        # Direct damage is normally preferable; take a safe
                        # profitable removal instead only if direct is not lethal.
                        from ai.predictive import stat
                        atk=stat(attacker,True)
                        remove=any(m.face_up and m.card and not m.battle_protection and not m.battle_target_restricted
                                   and atk>stat(m,m.in_attack) and m.card.attack>=max(1800,atk)
                                   for m in view.opposing)
                        yes=atk>=view.opposing_life or not remove
                        wanted=next((c for c in choices if c.action==("yes" if yes else "no")),None)
                        if wanted is not None:
                            self.respond(player,wanted,actions[wanted.index])
                            continue
                # Fairy Box upkeep is distinct from its battle coin prompts.
                if (self.phase[0]=="standby" and not view.opponent_turn
                        and (view.effect_code==21598948 or (
                            not view.effect_code and kind==YES_NO and actions[0].description is not None
                            and actions[0].description in ((21598948<<20)+1,(21598948<<4)+1))
                            or (not view.effect_code and any(c.source_code==21598948 for c in choices)))
                        and 21598948 in view.own_face_up_backrow
                        and {c.action for c in choices}=={"yes","no"}):
                    from ai.odion_policy import maintain_fairy_box
                    keep=maintain_fairy_box(view)
                    wanted=next((c for c in choices if c.action==("yes" if keep else "no")),None)
                    if wanted is not None:
                        from ai.decks.beatdown import ScoredChoice
                        ranked=[ScoredChoice(c,{"fairy_box_maintenance":100 if c.index==wanted.index else -100}) for c in choices]
                        self.decision_logs[player].record(view,choices,ranked,wanted,self.phase,kind,False,self.resources)
                        self.respond(player,wanted,actions[wanted.index])
                        continue
                # Mask of Brutality's native upkeep uses Stringid(id,0).
                if (self.phase[0]=="standby" and not view.opponent_turn
                        and (view.effect_code==82432018 or (
                            not view.effect_code and kind==YES_NO and actions[0].description is not None
                            and actions[0].description in (82432018<<20,82432018<<4))
                            or (not view.effect_code and any(c.source_code==82432018 for c in choices)))
                        and 82432018 in view.own_face_up_backrow
                        and {c.action for c in choices}=={"yes","no"}):
                    from ai.seto_shadi_policy import maintain_brutality
                    keep=maintain_brutality(view)
                    wanted=next((c for c in choices if c.action==("yes" if keep else "no")),None)
                    if wanted is not None:
                        from ai.decks.beatdown import ScoredChoice
                        ranked=[ScoredChoice(c,{"mask_of_brutality_maintenance":100 if c.index==wanted.index else -100}) for c in choices]
                        self.decision_logs[player].record(view,choices,ranked,wanted,self.phase,kind,False,self.resources)
                        self.respond(player,wanted,actions[wanted.index])
                        continue
                # Mirror Wall's script asks for 2000 LP at our standby.
                if (self.phase[0]=="standby" and not view.opponent_turn
                        and view.effect_code==22359980
                        and 22359980 in view.own_face_up_backrow
                        and {c.action for c in choices}=={"yes","no"}):
                    from ai.joey_pegasus_policy import maintain_wall
                    keep=maintain_wall(view)
                    wanted=next((c for c in choices if c.action==("yes" if keep else "no")),None)
                    if wanted is not None:
                        from ai.decks.beatdown import ScoredChoice
                        ranked=[ScoredChoice(c,{"mirror_wall_maintenance":100 if c.index==wanted.index else -100}) for c in choices]
                        self.decision_logs[player].record(view,choices,ranked,wanted,self.phase,kind,False,self.resources)
                        self.respond(player,wanted,actions[wanted.index])
                        continue
                profile = self.ai_profiles[player]
                planning = kind == IDLE and profile not in RULE_PILOTS and (profile in YUGI_DECKS or profile in KAIBA_DECKS or profile in IMPORTED or profile.startswith("ydke_"))
                predictions = {} if self.detailed_ai_logs else None
                plan_intents = {}
                if self.ai_policies[player] == "beatdown":
                    planning = False
                    ranked = score_choices(view, choices)
                    if not ranked:
                        ranked = score_early(view, choices, profile, planning=False)
                else:
                    ranked = score_early(view, choices, profile, planning=planning, diagnostics=predictions,plan_intents=plan_intents)
                    if not planning and self.ai_plan_intents[player]:
                        from ai.predictive import intent_matches, fusion_material_priority, fusion_group_indices
                        intent=self.ai_plan_intents[player]
                        # Never force an illegal response. A vanished or
                        # changed target simply falls back to native ranking.
                        if (intent.get("role")=="tribute" and self.pending_tribute or
                            intent.get("role")!="tribute" and view.effect_code==intent.get("source")):
                            ranked=[replace(item,contributions={**item.contributions,"continue_predicted_plan":1000000})
                                    if (intent_matches(item.choice,intent) and
                                        not (intent.get("role")=="remove_backrow_lock" and item.score<=-1000)) or
                                    (self.fusion_material_prompt and self.fusion is not None and
                                     self.fusion["code"] in (0,intent.get("code")) and
                                     fusion_material_priority(intent,item.choice,self.fusion["selected"],player))
                                    else item for item in ranked]
                            if ((self.fusion_material_prompt and intent.get("role")=="fusion" and self.fusion is not None and self.fusion["code"] in (0,intent["code"])) or intent.get("role")=="ritual"):
                                # Some scripts request the complete group
                                # instead of one material at a time.
                                for i,item in enumerate(ranked):
                                    raw=actions[item.choice.index]
                                    if item.choice.action!="select_group" or raw.selection_bounds is None:continue
                                    indices=fusion_group_indices(intent,raw.targets,raw.candidate_codes,player,raw.selection_bounds)
                                    if indices is not None:
                                        ranked[i]=replace(item,choice=replace(item.choice,slots=indices),
                                            contributions={**item.contributions,"continue_predicted_plan":1000000})
            else:
                ranked = score_choices(view, choices)
            if not ranked:
                raise RuntimeError(f"Beatdown cannot answer engine prompt {kind}.")
            if self.is_ai(player) and kind==CHAIN and not any(action.label=="pass_chain" for action in actions):
                # Required operations are not optional ignition effects.
                # Prefer a physical card's operation over anonymous bookkeeping.
                forced=[item for item in ranked if actions[item.choice.index].label=="chain"]
                if forced:
                    first=min(forced,key=lambda item:(not bool(actions[item.choice.index].code),item.choice.index))
                    ranked=[replace(item,contributions={**item.contributions,"mandatory_chain_order":2000000})
                            if item.choice.index==first.choice.index else item for item in ranked]
                signature=(player,self.phase[0],bytes(body),tuple(self.state.life),tuple(self.deck_sizes),
                           tuple(tuple(c.code for c in hand) for hand in self.state.hands),
                           tuple(tuple((slot,m.card.code,m.face_up,m.in_attack) for slot,m in sorted(row.items())) for row in self.state.monsters),
                           tuple(tuple(sorted(row.items())) for row in self.spells))
                self.forced_prompt_counts[signature]+=1
                if self.forced_prompt_counts[signature]>24:
                    raise RuntimeError(f"Repeated mandatory chain without state progress: turn={self.state.turn}, player={player}, phase={self.phase[0]}, prompt={body.hex()}")
            # A native prompt can offer an optional effect whose resolution
            # changes nothing. Repeated identical legal choices must not stall
            # a turn. Keep the guard separate from mandatory-chain ordering.
            repeat_signature=None
            if self.is_ai(player) and kind in (IDLE,CHAIN,BATTLE) and any(x.choice.action in ("end_phase","battle_phase","main_phase_2","pass_chain") for x in ranked):
                repeat_signature=(self.state.turn,player,self.phase[0],bytes(body),view.life,view.opposing_life,view.deck_count,
                                  view.opposing_deck_count,tuple(c.code for c in view.hand),
                                  tuple((m.slot,m.card.code if m.card else 0,m.face_up,m.in_attack,
                                         m.card.attack if m.card else 0,m.card.defense if m.card else 0)
                                        for row in (view.own,view.opposing) for m in row),
                                  tuple(tuple(sorted(row.items())) for row in self.spells),
                                  tuple(c.code for c in view.own_grave),tuple(c.code for c in view.opposing_grave),
                                  tuple((link.get("player"),link.get("code")) for link in self.chain_visual_links.values()))
                ranked=[replace(item,contributions={"repeated_optional_activation_no_progress":-1000000000})
                        if item.choice.action in ("activate","chain") and
                           self.ai_optional_repeats[repeat_signature,actions[item.choice.index].response]>=2
                        else item for item in ranked]
            if self.is_ai(player):
                # Apply after all pilot/predictive scores and continuation
                # bonuses, but never alter the native candidate list.
                ranked = apply_shared_preferences(view, ranked, profile=self.ai_profiles[player],plan_intents=plan_intents)
                if self.ai_exodia_decks[player] and self.ai_policies[player]=="current":
                    from ai.simon_exodia import apply as apply_exodia
                    ranked = apply_exodia(view, ranked)
                # Nimble Momonga's battle-destruction effect explicitly
                # permits up to two copies to be Special Summoned from the
                # Deck.  This is a mandatory AI preference: accept the
                # optional summon and fill the native group with the maximum
                # number of legal Momongas, rather than relying on the
                # generic minimum-selection fallback.
                if (self.resolving_code or self.activating_code or view.effect_code) == 22567609:
                    adjusted = []
                    for item in ranked:
                        raw = actions[item.choice.index]
                        choice = item.choice
                        if choice.action == "yes":
                            item = replace(item, contributions={**item.contributions,
                                "nimble_momonga_summon": 10000000})
                        elif choice.action == "select_group" and raw.selection_bounds is not None:
                            lo, hi = raw.selection_bounds
                            candidates = tuple(i for i, code in enumerate(raw.candidate_codes)
                                               if code == 22567609 and raw.targets[i][:2] == (player, LOCATION_DECK))
                            if len(candidates) >= lo:
                                picked = candidates[:min(hi, len(candidates))]
                                item = replace(item, choice=replace(choice, slots=picked),
                                    contributions={**item.contributions,
                                        "nimble_momonga_summon": 10000000 + len(picked)})
                        adjusted.append(item)
                    ranked = adjusted
            if repeat_signature is not None:
                ranked=[replace(item,contributions={"repeated_attack_no_progress":-1000000000})
                        if item.choice.action=="attack" and self.ai_optional_repeats[repeat_signature,actions[item.choice.index].response]>=2
                        else item for item in ranked]
            tribute_priority = None
            destiny_clearance=False
            if self.is_ai(player) and self.pending_tribute and self.ai_profiles[player]=="kaiba_j":
                from ai.kaiba_destiny import needs_equip_clearance
                destiny_clearance=needs_equip_clearance(view)
            if self.is_ai(player) and self.pending_tribute and (view.extra_tribute_slots or view.stolen_slots or view.life<=2500 or self.pending_tribute_code==52675689 or any(m.card and m.card.code==64631466 for m in view.own) or destiny_clearance):
                # Native legal groups are authoritative. Safety comes before
                # the saved plan and before the preference for enemy bodies.
                from ai.consequences import unsafe_materials
                def tribute_priority(option):
                    raw = actions[option.choice.index]
                    targets = raw.targets or ((raw.target,) if raw.target else ())
                    own=tuple(t[2] for t in targets if t[0]==player and t[1]==LOCATION_MZONE)
                    enemy=tuple(t[2] for t in targets if t[0]==1-player and t[1]==LOCATION_MZONE)
                    if option.choice.action not in ("tribute","tribute_group"):return 100
                    old_own=tuple(t[2] for t in self.summon_tribute_picks if t[0]==player and t[1]==LOCATION_MZONE)
                    old_enemy=tuple(t[2] for t in self.summon_tribute_picks if t[0]==1-player and t[1]==LOCATION_MZONE)
                    safe=not unsafe_materials(view,set(own+old_own),set(enemy+old_enemy))
                    from ai.ritual_policy import relinquished_tribute_allowed
                    from ai.early_rules import boosted, temporary_tribute
                    summoned=self.state.cards.get(self.pending_tribute_code)
                    if summoned is not None:
                        summoned=boosted(summoned,view)
                        if any(not relinquished_tribute_allowed(m,summoned,view.opposing,view.life,temporary_tribute(view,m))
                               for m in view.own if m.slot in own+old_own):
                            return -10000000
                    if self.pending_tribute_code==52675689:
                        from ai.early_rules import invitation_tribute_allowed
                        if any(not invitation_tribute_allowed(m) for m in view.own if m.slot in own+old_own):
                            return -10000000
                    external=sum(i in view.extra_tribute_slots for i in enemy)
                    temporary=sum(i in view.stolen_slots and i not in view.equipped_control_slots for i in own)
                    clearance=0
                    if safe and destiny_clearance:
                        # Keep the exact safe clearance group chosen before
                        # the summon; native prompts may offer other groups.
                        intent=self.ai_plan_intents[player]
                        planned=set(intent.get("slots",())) if intent.get("role")=="tribute" else set()
                        picked=set(own+old_own)
                        if planned and picked and picked.issubset(planned):
                            clearance=6
                    return 100*int(safe)+10*external+temporary+clearance
                best = max(ranked, key=lambda option: (tribute_priority(option), option.score, -(option.choice.slot or 0))).choice
            else:
                best = max(ranked, key=lambda option: (option.score, -(option.choice.slot or 0))).choice
            if self.is_ai(player):
                raw_best=actions[best.index]
                if best.action in ("activate","chain") and raw_best.code==TWO_PRONGED and raw_best.origin:
                    options=pronged_exchange(view)
                    key=(player,raw_best.origin[2])
                    self.ai_pronged_plans.pop(key,None)
                    if options:
                        _,materials,target=options[0]
                        self.ai_pronged_plans[key]=(materials,target.slot)
                if repeat_signature is not None and best.action in ("activate","chain","attack"):
                    self.ai_optional_repeats[repeat_signature,actions[best.index].response]+=1
                if planning or (self.ai_policies[player] == "current" and profile in RULE_PILOTS and kind == IDLE):
                    intent=plan_intents.get(best.index,{})
                    self.ai_plan_intents[player]={**intent,"source":best.card.code if best.card else best.source_code} if intent else {}
                self.decision_logs[player].record(view, choices, ranked, best, self.phase, kind, planning, self.resources, tribute_priority, predictions)
            if (not self.self_play and player == 1 and best.action == "tribute" and hint == RELEASE_SELECTION_HINT
                    and self.resolving_code == SHARE_THE_PAIN
                    and any(event["type"] == "tribute" and event["player"] == 0 for event in self.visual_events)):
                # Let the human tribute finish playing before submitting the opponent's choice.
                self.deferred_tribute = (player, best, actions[best.index])
                return self.snapshot()
            self.respond(player, best, actions[best.index])
            if best.action in ("normal_summon", "special_summon", "set_monster", "reposition", "attack", "end_phase"):
                return self.snapshot()
        raise RuntimeError("The duel reached the processing limit.")

    def yugi_choice(self, choice, raw, player, view):
        card = choice.card
        if raw.origin and raw.origin[0] == player and raw.label in ("activate", "chain", "set_spell_trap"):
            if raw.origin[1] in (LOCATION_HAND, LOCATION_SZONE, LOCATION_MZONE) or (
                    raw.code == CUSTOM_CARD_CODE and raw.origin[1] in (LOCATION_DECK, LOCATION_GRAVE)):
                card = self.state.cards.get(raw.code, card)
        if raw.label.startswith("summon_"):
            card = self.state.cards.get(raw.code, card)
        slots = choice.slots
        if raw.target:
            controller, zone, target_slot = raw.target
            if zone == LOCATION_MZONE:
                board = view.own if controller == player else view.opposing
                card = next((m.card for m in board if m.slot == target_slot), None)
            elif zone == LOCATION_HAND and controller == player:
                card = view.hand[target_slot]
            elif zone == LOCATION_HAND and controller != player:
                # A confirmed reveal, not the native hidden hand, supplies identity.
                code = self.state.known_hand[player].get(target_slot)
                card = self.state.cards.get(code)
            elif zone == LOCATION_SZONE:
                record=self.spells[controller].get(target_slot)
                # The AI can identify its own and publicly face-up backrow,
                # never a hidden opponent card just because the core offered it.
                card=self.state.cards.get(record[0]) if record and (controller==player or record[1]) else None
            elif zone == LOCATION_GRAVE:
                grave = view.own_grave if controller == player else view.opposing_grave
                card = grave[target_slot] if 0 <= target_slot < len(grave) else card
        if raw.label == "effect_group":
            slots = tuple(target[2] for target in raw.targets)
        if raw.label == "select_group" and view.pronged_plan_enemy is not None and raw.targets and all(t[1]==LOCATION_MZONE for t in raw.targets):
            wanted={(player,LOCATION_MZONE,slot) for slot in view.pronged_plan_own if slot not in view.pronged_selected_own}
            if view.pronged_plan_enemy not in view.pronged_selected_enemy:
                wanted.add((1-player,LOCATION_MZONE,view.pronged_plan_enemy))
            matched=tuple(i for i,t in enumerate(raw.targets) if t in wanted)
            lo,hi=raw.selection_bounds
            if lo<=len(matched)<=hi:
                slots=matched
        if raw.label == "select_group" and (self.resolving_code or self.activating_code) in (83011277,83011278,95178994,26202165,78010363) and raw.targets and all(t[:2]==(player,LOCATION_DECK) for t in raw.targets):
            from ai.kaiba_blueeyes import recruiter_rank
            from ai.search_policy import search_rank
            source=self.resolving_code or self.activating_code
            lo,hi=raw.selection_bounds
            candidates=[i for i,code in enumerate(raw.candidate_codes) if code in self.state.cards]
            if len(candidates)>=lo:
                available=tuple(self.state.cards[raw.candidate_codes[i]] for i in candidates)
                from ai.simon_exodia import deck_rank
                def rank_candidate(i):
                    target=self.state.cards[raw.candidate_codes[i]]
                    base=recruiter_rank(target,view,source) if source in (83011277,83011278,95178994) else search_rank(target,view,self.ai_profiles[player],source,available)
                    return deck_rank(target,view,source,base) if self.ai_exodia_decks[player] else base
                order=sorted(candidates,key=rank_candidate,reverse=True)
                count=max(lo,min(hi,5-len(view.own))) if source==95178994 else max(lo,min(1,hi))
                slots=tuple(order[:count])
        if raw.label == "select_group" and view.effect_code in (17375316,42829885) and raw.targets and all(t[:2]==(1-player,LOCATION_HAND) for t in raw.targets):
            # Score only confirmed revealed identities, never the native
            # candidate codes of a still-hidden hand.
            from ai.kaiba_hand import hand_target_rank
            lo,hi=raw.selection_bounds
            revealed=tuple(self.state.cards.get(self.state.known_hand[player].get(t[2])) for t in raw.targets)
            slots=tuple(sorted(range(len(raw.targets)),
                         key=lambda i:hand_target_rank(revealed[i],view,tuple(c for c in revealed if c),view.effect_code),
                         reverse=True)[:lo])
        if raw.label=="select_group" and raw.selection_bounds is not None and raw.targets and all(t[1] in (LOCATION_SZONE,256) for t in raw.targets):
            from ai.backrow_removal import SINGLE_DESTRUCTION, target_value, records
            if view.effect_code in SINGLE_DESTRUCTION:
                lo,hi=raw.selection_bounds
                row={(enemy,slot):(k,face) for enemy,slot,k,face in records(view)}
                def backrow_rank(i):
                    seat,_,slot=raw.targets[i]
                    k,face=row.get((seat!=player,slot),(None,False))
                    return target_value(view.effect_code,seat!=player,slot,k,face,view)
                slots=tuple(sorted(range(len(raw.targets)),key=backrow_rank,reverse=True)[:lo])
        if raw.label=="select_group" and view.effect_code in (81480460,81480461) and raw.targets and all(t[1]==LOCATION_MZONE for t in raw.targets):
            from ai.kaiba_mixed import barrel_target_rank
            lo,hi=raw.selection_bounds
            row={m.slot:m for m in view.opposing}
            slots=tuple(sorted(range(len(raw.targets)),key=lambda i:barrel_target_rank(
                view,row.get(raw.targets[i][2]) if raw.targets[i][0]!=player else None),reverse=True)[:lo])
        if raw.label=="select_group" and view.effect_code==64631466 and raw.targets and all(t[1]==LOCATION_MZONE for t in raw.targets):
            from ai.ritual_policy import absorption_rank
            lo,hi=raw.selection_bounds
            row={m.slot:m for m in view.opposing}
            slots=tuple(sorted(range(len(raw.targets)),key=lambda i:absorption_rank(
                row.get(raw.targets[i][2]) if raw.targets[i][0]!=player else None,
                view.original_attacks,view.original_defenses),reverse=True)[:lo])
        if raw.label == "select_group" and view.effect_code in (25880422,79759861,56830749) and raw.targets and all(t[1]==LOCATION_MZONE for t in raw.targets):
            from ai.kaiba_position import block_target_rank, doomed_target_rank, share_material_rank, SHARE_PAIN
            from ai.early_rules import material_cost
            from ai.consequences import unsafe_materials
            lo,hi=raw.selection_bounds
            own={m.slot:m for m in view.own}
            opposing={m.slot:m for m in view.opposing}
            def position_rank(i):
                seat,_,slot=raw.targets[i]
                if view.effect_code==SHARE_PAIN:
                    m=own.get(slot) if seat==player else None
                    if m is None or unsafe_materials(view,(slot,)):return -10000000
                    rank=share_material_rank(view,m) if not view.opponent_turn else -material_cost(m,view)
                    if self.ai_profiles[player]=="kaiba_j" and not view.opponent_turn:
                        from ai.kaiba_destiny import clearance_share_rank
                        rank=max(rank,clearance_share_rank(view,m))
                    return rank if rank>-10000 else -20000-min(10000,max(-100,material_cost(m,view)))
                m=opposing.get(slot) if seat!=player else None
                return block_target_rank(view,m) if view.effect_code==25880422 else doomed_target_rank(view,m)
            slots=tuple(sorted(range(len(raw.targets)),key=position_rank,reverse=True)[:lo])
        if raw.label == "select_group" and view.effect_code==54912977 and raw.targets and all(t[:2]==(1-player,LOCATION_MZONE) for t in raw.targets):
            from ai.kaiba_original import redirect_rank
            lo,hi=raw.selection_bounds
            row={m.slot:m for m in view.opposing}
            slots=tuple(sorted(range(len(raw.targets)),
                         key=lambda i:redirect_rank(view,row.get(raw.targets[i][2])),reverse=True)[:lo])
        if raw.label == "select_group" and (self.resolving_code or self.activating_code)==31786629 and raw.targets and all(t[:2]==(player,LOCATION_DECK) for t in raw.targets):
            lo,hi=raw.selection_bounds
            candidates=tuple(i for i,code in enumerate(raw.candidate_codes) if code==31786629)
            if len(candidates)>=lo:
                slots=candidates[:min(hi,2)]
        if raw.label == "select_group" and (self.resolving_code or self.activating_code) in view.crush_card_codes and raw.targets and all(t[:2]==(player,LOCATION_MZONE) for t in raw.targets):
            # Some core/script versions use a group prompt for a single
            # tribute cost. Rank the actual legal candidates, not deck IDs.
            from ai.kaiba_deck_destruction import crush_material_rank
            from ai.early_rules import material_cost
            row={monster.slot:monster for monster in view.own}
            lo,hi=raw.selection_bounds
            def crush_cost(i):
                monster=row.get(raw.targets[i][2])
                if monster is None:
                    return -10000
                rank=crush_material_rank(monster.card,view)
                return rank if rank>0 else 100-material_cost(monster,view)
            slots=tuple(sorted(range(len(raw.targets)),key=crush_cost,reverse=True)[:max(lo,min(1,hi))])
        if raw.label=="select_group" and view.effect_code==94212438 and raw.targets and all(
                t[0]==player and t[1] in (LOCATION_HAND,LOCATION_DECK) for t in raw.targets):
            # The Lua script supplies only the next required letter.
            # Prefer the copy in hand to a duplicate in our Deck.
            lo,hi=raw.selection_bounds
            slots=tuple(sorted(range(len(raw.targets)),key=lambda i:raw.targets[i][1]!=LOCATION_HAND)[:lo])
        if raw.label=="select_group" and self.ai_exodia_decks[player] and view.exodia_possible and raw.selection_bounds is not None:
            from ai.simon_exodia import BACKUP, HEAD, PENGUIN
            lo,hi=raw.selection_bounds
            if view.effect_code==BACKUP and all(t[:2]==(player,LOCATION_GRAVE) for t in raw.targets):
                limbs=[i for i,code in enumerate(raw.candidate_codes) if code in EXODIA and code!=HEAD]
                if limbs:
                    slots=tuple((limbs+[i for i in range(len(raw.targets)) if i not in limbs])[:max(lo,min(hi,len(limbs)))])
            elif view.effect_code==PENGUIN:
                pieces=[i for i,t in enumerate(raw.targets) if t[:2]==(player,LOCATION_MZONE)
                        and raw.candidate_codes[i] in EXODIA]
                if pieces:
                    slots=tuple((pieces+[i for i in range(len(raw.targets)) if i not in pieces and raw.targets[i][0]!=player])[:max(lo,min(hi,len(pieces)))])
        if raw.label=="select_group" and view.effect_code==90219263 and raw.targets and raw.selection_bounds:
            lo,hi=raw.selection_bounds
            candidates=[i for i,t in enumerate(raw.targets) if t[0]==player and raw.candidate_codes[i] in (76812113,12206212)]
            if len(candidates)>=lo:
                order=sorted(candidates,key=lambda i:(raw.candidate_codes[i]==12206212,raw.targets[i][1]==LOCATION_DECK),reverse=True)
                slots=tuple(order[:lo])
        if raw.label == "discard_group":
            slots = best_discards(view, (target[2] for target in raw.targets), raw.selection_count)
        source=raw.code if raw.label == "select_option" or (raw.origin and raw.origin[0] == player) else 0
        if raw.label in ("yes","no") and raw.description is not None and not source:
            from ai.kaiba_mixed import imperial_order_prompt_source
            source=imperial_order_prompt_source(raw.description,self.phase[0],view,
                                                self.ai_profiles[player],self.resources.cards)
        return replace(choice, card=card, slot=raw.target[2] if raw.target else choice.slot, slots=slots, source_code=source,
                       target_zone=raw.target[1] if raw.target else 0,
                       origin_zone=raw.origin[1] if raw.origin else 0,
                       origin_slot=raw.origin[2] if raw.origin else None,
                       origin_face_up=bool(raw.origin and raw.origin[1]==LOCATION_SZONE and
                                           self.spells[raw.origin[0]].get(raw.origin[2],(0,False))[1]),
                       opposing_target=raw.target[0] != player if raw.target else choice.opposing_target)

    def present(self, choice, action, selection_hint=None):
        label = choice.action
        if label == "normal_summon" and choice.card and choice.card.level > 4:
            label = "tribute_summon"
        if label == "set_monster" and choice.card and choice.card.level > 4:
            label = "tribute_set"
        if label == "chain":
            label = "activate"
        location = action.target or action.origin
        if choice.action == "place":
            location = tuple(action.response)
        presented = {"id": choice.index, "action": label, "location": location}
        if label == "activate" and location is not None and location[0] == 0:
            record = self.resources.cards.get(action.code)
            if (record is not None and record.type & 1 and location[1] in (LOCATION_HAND, LOCATION_MZONE, LOCATION_SZONE)
                    and not self.is_self_equip_candidate(action.code, location[1])):
                presented["activation_flash_card"] = action.code
        if label == "effect_summon_target":
            presented["summon_modes"] = (["set"] if selection_hint == 510 else
                ["summon", "set"] if 80921533 in (self.activating_code, self.resolving_code)
                else ["summon"])
            presented["summon_notice"] = True
            presented["effect_special_summon"] = selection_hint == 509
        if (label == "tribute" and selection_hint == RELEASE_SELECTION_HINT
                and SHARE_THE_PAIN in (self.activating_code, self.resolving_code)):
            presented["tribute_notice"] = True
        if choice.action == "special_summon" and location is not None and location[:2] == (0, LOCATION_DECK):
            presented["card"] = self.decks_visible_card(action.code)
        if label == "activate" and location is not None and location[0] == 0 and location[1] in (LOCATION_DECK, LOCATION_GRAVE):
            # A legal native ignition offer identifies only its own card.
            # Do not expose the remaining hidden Deck contents.
            presented["card"] = self.decks_visible_card(action.code)
            presented["effect_text"] = ("Add this card to your hand by banishing 1 card from your hand."
                if action.code == CUSTOM_CARD_CODE and location[1] == LOCATION_DECK else
                "Add this card to your hand by banishing 2 other cards from your GY."
                if action.code == CUSTOM_CARD_CODE else "")
        if choice.action in ("fusion_target", "ritual_target") and choice.card is not None:
            presented["card"] = self.describe(choice.card)
        if choice.action in ("tribute_group", "discard_group", "effect_group", "hand_to_deck_group"):
            presented["targets"] = action.targets
        if action.selection_count:
            presented["count"] = action.selection_count
        if choice.action == "search_card" and choice.card is not None:
            presented["card"] = self.describe(choice.card)
        if choice.action in ("effect_target", "grave_target", "equip_target", "opponent_hand_target", "hand_to_deck_target"):
            presented["card"] = self.selection_card(action.code, action.target)
        if choice.action == "sort_deck":
            presented["cards"] = [self.decks_visible_card(code) for code in action.order_cards]
        if choice.action in ("select_group", "select_sum"):
            presented["minimum"], presented["maximum"] = action.selection_bounds
            presented["targets"] = action.targets
            presented["cards"] = [self.selection_card(code, target)
                                  for code, target in zip(action.candidate_codes, action.targets)]
        if choice.action == "select_sum":
            groups = list(sum_combinations(action))
            presented["valid_groups"] = groups
            presented["required"] = action.sum_requirement
            presented["values"] = [max(v & 0xffff, v >> 16) for v in action.sum_values]
            presented["mandatory_total"] = sum(max(v & 0xffff, v >> 16) for v in action.sum_mandatory)
            presented["unit"] = "ATK" if action.sum_requirement > 12 else "Level"
            if self.ritual is not None:
                presented["ritual"] = self.ritual
        if choice.action in ("select_toggle", "unselect_toggle"):
            presented["card"] = self.selection_card(action.code, action.target)
        if action.variable_selection:
            presented["variable_selection"] = True
        if choice.action == "select_option":
            code, index = divmod(action.code, 1 << 20)
            if action.code == GRAVE_TRIBUTE_PROCEDURE:
                presented["option_text"] = "Tribute from the field or Graveyard"
            elif code == 80921533 and index in (1, 2):
                presented["option_text"] = f"{index * 1000} Life Points"
                presented["option_question"] = "Choose amount of Life Points to pay"
            else:
                presented["option_text"] = self.resources.option_text(action.code) or f"Option {choice.index + 1}"
                presented["option_question"] = "Choose an option."
        if choice.action == "announce_race":
            presented["race_mask"] = action.code
            presented["race_name"] = " / ".join(name for i, name in enumerate(MONSTER_RACES) if action.code & (1 << i))
        if choice.action == "announce_number":
            presented["number"] = action.code
        if choice.action == "sort_deck" and self.resolving_code == BIG_EYE:
            presented["partial"] = True
        if choice.action == "chain" and action.code in self.resources.cards:
            presented["damage_calculation"] = self.damage_calculation
            presented["card_id"] = action.code
            presented["card_name"] = self.resources.cards[action.code].name
        if choice.action == "yes" and action.origin is not None and action.code in self.resources.cards:
            presented["card_name"] = self.resources.cards[action.code].name
        if choice.action == "debug_take_card":
            presented["card"] = (self.describe_grave_card(location[0], location[2])
                                 if location[1] == LOCATION_GRAVE else self.decks_visible_card(action.code))
        if choice.action == "effect_target" and selection_hint == 502:
            presented["prompt_text"] = "Designate a monster that you wish to destroy."
        return presented

    def selection_card(self, code, target):
        seat, location, slot = target
        if location == LOCATION_GRAVE:
            return self.describe_grave_card(seat, slot)
        if location == LOCATION_HAND and seat == 1:
            return self.revealed_hands[seat].get(slot)
        if location == LOCATION_REMOVED:
            if 0 <= slot < len(self.banished[seat]):
                code, face_up = self.banished[seat][slot]
                if seat == 0 or face_up:
                    return self.decks_visible_card(code)
            return None
        if location == LOCATION_EXTRA:
            entry = self.duel.extra_card(seat, slot)
            if entry is not None and (seat == 0 or entry[1] & FACE_UP):
                record = self.resources.cards.get(entry[0])
                if record is not None:
                    return self.describe(Card(record.code, record.attack, record.defense, record.level & 0xFF))
            return None
        if location == LOCATION_MZONE:
            monster = self.state.monsters[seat].get(slot)
            if monster is not None and (seat == 0 or monster.face_up):
                return self.describe(monster.card)
        if location == LOCATION_SZONE:
            spell_code, face_up = self.spells[seat].get(slot, (0, False))
            if seat == 0 or face_up:
                return self.decks_visible_card(spell_code)
        return self.decks_visible_card(code) if seat == 0 else None

    def respond(self, player, choice, raw, slots=None):
        order = self.human_hand_order.snapshot()
        self.respond_native(player, choice, raw, slots)
        self.stamp_hand_events(order, order)

    def respond_native(self, player, choice, raw, slots=None):
        if choice.action == "add_random_spell_trap":
            self.prepare_outside_card(self.outside_card_rng.choice(self.outside_cards))
        if self.grave_tribute_prompt:
            if choice.action in ("tribute", "select_toggle"):
                self.summon_tribute_picks.append(raw.target)
            elif choice.action in ("untribute", "unselect_toggle") and raw.target in self.summon_tribute_picks:
                self.summon_tribute_picks.remove(raw.target)
        if (self.pending_tribute or self.special_summon_pending) and not self.grave_tribute_prompt:
            if choice.action == "tribute":
                self.summon_tribute_picks.append(raw.target)
            elif choice.action == "tribute_group" and self.is_ai(player):
                # Equal zone indices on opposite fields are distinct tributes.
                self.summon_tribute_picks[:] = list(raw.targets)
            elif choice.action == "tribute_group":
                targets = {target[2]: target for target in raw.targets}
                order = slots if player == 0 and slots is not None else tuple(targets)
                if (not isinstance(order, (list, tuple)) or len(order) != len(targets)
                        or any(type(slot) is not int for slot in order) or set(order) != targets.keys()):
                    raise ValueError("Choose each of the required tributes exactly once.")
                self.summon_tribute_picks[:] = [targets[slot] for slot in order]
            elif choice.action == "untribute" and raw.target in self.summon_tribute_picks:
                self.summon_tribute_picks.remove(raw.target)
            elif choice.action == "cancel_selection":
                self.summon_tribute_picks.clear()
        if choice.action == "ritual_target":
            self.ritual = self.describe(choice.card)
        if choice.action == "fusion_target":
            self.start_fusion(player, raw.code)
        elif self.fusion_material_prompt and choice.action=="select_group":
            picked=choice.slots if self.is_ai(player) else slots
            self.fusion["selected"]=[(raw.targets[i],raw.candidate_codes[i]) for i in picked]
        elif self.fusion_material_prompt and choice.action in ("select_toggle", "unselect_toggle"):
            if choice.action == "select_toggle":
                self.fusion["selected"].append((raw.target, raw.code))
                token = self.human_hand_token(raw.target)
                if token is not None:
                    self.fusion.setdefault("hand_tokens", {})[tuple(raw.target)] = token
            else:
                self.fusion["selected"] = [entry for entry in self.fusion["selected"] if entry[0] != raw.target]
                self.fusion.get("hand_tokens", {}).pop(tuple(raw.target), None)
        if choice.action == "sort_deck" and not self.is_ai(player) and self.resolving_code == BIG_EYE:
            if (not isinstance(slots, (tuple, list))
                    or any(type(index) is not int or not 0 <= index < len(raw.order_cards) for index in slots)
                    or len(slots) != len(set(slots))):
                raise ValueError("Choose different cards from the current deck list.")
            slots = [*slots, *(index for index in range(len(raw.order_cards)) if index not in slots)]
        response = action_response(raw, choice.slots if self.is_ai(player) else slots)
        if choice.action in ("activate", "chain"):
            self.activating_code = raw.code
            from ai.backrow_removal import SINGLE_DESTRUCTION
            self.ai_backrow_pending=(player,raw.code,set()) if raw.code in SINGLE_DESTRUCTION else None
            if raw.code == TWO_PRONGED and raw.origin and self.is_ai(player):
                key = (player, raw.origin[2])
                self.ai_pronged_commitments[key] = (set(), set())
                self.ai_pronged_selecting = key
            else:
                self.ai_pronged_selecting = None
        elif self.ai_pronged_selecting is not None and self.ai_pronged_selecting[0] == player:
            if choice.action in ("effect_target", "select_card", "select_toggle", "effect_group", "select_group"):
                targets = (tuple(raw.targets[i] for i in choice.slots) if choice.action == "select_group"
                           else raw.targets or ((raw.target,) if raw.target else ()))
                entry = self.ai_pronged_commitments[self.ai_pronged_selecting]
                for seat, zone, slot in targets:
                    if zone == LOCATION_MZONE:
                        entry[int(seat != player)].add(slot)
            elif choice.action == "unselect_toggle" and raw.target:
                seat, zone, slot = raw.target
                if zone == LOCATION_MZONE:
                    self.ai_pronged_commitments[self.ai_pronged_selecting][int(seat != player)].discard(slot)
        if choice.action in ("activate", "chain"):
            if raw.origin and raw.origin[1] == LOCATION_HAND and self.is_self_equip_candidate(raw.code, raw.origin[1]):
                self.equip_activation_offer = self.monster_activation_event(raw.code, player, raw.origin[1], raw.origin[2])
                self.equip_activation_offer.pop("type", None)
        if choice.action == "sort_deck" and self.is_ai(player):
            self.visual_events.append({"type": "opposing_deck_order", "player": player,
                                       "count": len(raw.order_cards)})
        if choice.action in ("coin_heads", "coin_tails"):
            self.coin_calls[player] = int(choice.action == "coin_heads")
        if choice.action in ("effect_target","select_toggle","select_card","select_group","effect_group") and not self.fusion_material_prompt:
            from ai.backrow_removal import SINGLE_DESTRUCTION
            from ai.chain_defense import TRACKED_TARGETS
            source=self.activating_code or self.resolving_code
            if source in TRACKED_TARGETS:
                if choice.action=="select_group":
                    selected=choice.slots if self.is_ai(player) else (slots or ())
                    locs=tuple(raw.targets[i] for i in selected)
                else:
                    locs=raw.targets or ((raw.target,) if raw.target else ())
                targets={(seat,slot) for seat,zone,slot in locs if zone==LOCATION_MZONE}
                if targets:
                    link=next((cid for cid,info in reversed(tuple(self.chain_visual_links.items()))
                               if info.get("player")==player and info.get("code")==source
                               and cid not in self.ai_finished_defense_links),None)
                    if link is not None and (link not in self.ai_lock_commitments
                                             or self.ai_lock_commitments[link]==targets):
                        self.ai_lock_commitments.setdefault(link,set()).update(targets)
                    else:self.ai_lock_pending=(player,source,targets)
            if source in SINGLE_DESTRUCTION:
                if choice.action=="select_group":
                    selected=choice.slots if self.is_ai(player) else (slots or ())
                    locs=tuple(raw.targets[i] for i in selected)
                else:
                    locs=raw.targets or ((raw.target,) if raw.target else ())
                targets={(seat,slot) for seat,zone,slot in locs if zone in (LOCATION_SZONE,256)}
                if targets:
                    pending=self.ai_backrow_pending
                    if pending is not None and pending[:2]==(player,source):
                        pending[2].update(targets)
                    else:
                        link=next((cid for cid,info in reversed(tuple(self.chain_visual_links.items()))
                                   if info.get("player")==player and info.get("code")==source),None)
                        if link is not None:self.ai_backrow_commitments.setdefault(link,set()).update(targets)
                        else:self.ai_backrow_pending=(player,source,targets)
        if choice.action in TARGET_ACTIONS or (choice.action == "select_toggle" and not self.fusion_material_prompt and not self.grave_tribute_prompt):
            locations = raw.targets or (raw.target,)
            if self.is_ai(player) and self.ai_profiles[player] in RULE_PILOTS and (
                    self.resolving_code or self.activating_code) in FLIP_REMOVAL | {TWO_PRONGED}:
                for location in locations:
                    if location and location[:2] == (1-player, LOCATION_MZONE):
                        self.ai_removal_targets.add((player,location[2]))
            self.confirmed_targets.update(locations)
            self.record_effect_selection(player,[target for target in locations if target is not None])
        if choice.action == "select_group" and not self.fusion_material_prompt:
            picked=choice.slots if self.is_ai(player) else (slots or ())
            grave_targets=[raw.targets[index] for index in picked if raw.targets[index][1]==LOCATION_GRAVE]
            self.confirmed_targets.update(grave_targets)
            if grave_targets:
                self.record_effect_selection(player,grave_targets)
        if choice.action in ("hand_to_deck_target", "hand_to_deck_group", "opponent_hand_target"):
            picked = choice.slots if self.is_ai(player) else slots
            locations = [target for target in raw.targets if target[2] in picked] if raw.targets else [raw.target]
            self.visual_events.append({"type": "hand_selection", "player": player, "locations": locations})
        if choice.action in ("debug_enable", "debug_disable"):
            self.debug_mode = choice.action == "debug_enable"
            self.native_debug_mode = self.debug_mode
        if choice.action == "attack":
            self.state.attacker = (player, choice.slot)
            self.attack_cost_source = (player, choice.slot)
            self.battle_source = None
            self.battle_target = None
        if choice.action == "reposition":
            self.position_locks.add((player, choice.slot))
        if choice.action == "special_summon":
            self.special_summon_pending = True
        if choice.action in ("normal_summon", "set_monster") and choice.card and choice.card.level > 4:
            self.pending_tribute = True
            self.pending_tribute_code = choice.card.code
        self.core.respond(self.duel.handle, response, len(response))

    def outside_card_command(self):
        if self.result is not None or self.self_play or self.waiting is None:
            raise ValueError("No outside-card action is available.")
        kind, actions, choices, available = self.waiting
        if kind not in (IDLE, BATTLE):
            raise ValueError("Add a card at a normal turn command, not during a selection.")
        choice = next((choice for choice in choices if choice.action == "add_random_spell_trap"), None)
        if choice is None:
            raise ValueError("No outside-card action is available.")
        return actions[choice.index]

    def outside_catalog(self):
        self.outside_card_command()
        return {"type": "outside_catalog", "cards": [
            {"id": code, "name": card.name,
             "extra": bool(card.type & (0x40 | 0x2000 | 0x800000 | 0x4000000))}
            for code, card in sorted(self.resources.cards.items(), key=lambda entry: (entry[1].name.casefold(), entry[0]))
            if card.type & 7 and not card.type & 0x4000
        ]}

    def prepare_outside_card(self, code):
        script = f"YugiohSimOutsideCard = {code}".encode("ascii")
        if not self.core.load_script(self.duel.handle, script, len(script), b"outside_spell_trap.lua"):
            raise RuntimeError("Could not prepare an outside card.")
        self.duel.check_errors()
        self.outside_card_in_transit = code

    def add_outside_card(self, code):
        raw = self.outside_card_command()
        card = self.resources.cards.get(code) if type(code) is int else None
        if card is None or not card.type & 7 or card.type & 0x4000:
            raise ValueError("Choose a supported non-Token card.")
        if (not card.type & 0x10 or card.type & 0x1000000) and not self.resources.script_bytes(card.script_name):
            raise ValueError(f"No installed effect script for {card.name}.")
        self.prepare_outside_card(code)
        self.core.respond(self.duel.handle, raw.response, len(raw.response))
        self.waiting = None
        return self.advance()

    def act(self, prompt, index, slots=None):
        if self.waiting is None or prompt != self.identifier:
            raise ValueError("That choice is no longer available.")
        _, actions, choices, available = self.waiting
        if not any(item["id"] == index for item in available):
            raise ValueError("Choose one of the highlighted actions.")
        choice = choices[index]
        # Group discard/return requests use visible hand slots; all other
        # responses either use a choice ID or an unchanged candidate-list index.
        if choice.action in ("discard_group", "hand_to_deck_group") and isinstance(slots, (tuple, list)):
            slots = [self.human_hand_order.native_slot(slot) for slot in slots]
        self.respond(0, choice, actions[index], slots)
        self.waiting = None
        return self.advance()

    def debug_hand(self):
        return ({slot: self.describe_owned_card(card, 1, LOCATION_HAND, slot)
                 for slot, card in enumerate(self.state.hands[1])}
                if self.debug_mode else self.revealed_hands[1].copy())

    def refresh_house_rules(self, actions):
        if self.native_house_rules == self.house_rules:
            return False
        command = next((action for action in actions if action.label == "refresh_house_rules"), None)
        if command is None:
            return False
        self.core.respond(self.duel.handle, command.response, len(command.response))
        self.native_house_rules = self.house_rules.copy()
        return True

    def set_house_rules(self, rules):
        if (self.result is not None or self.self_play or not isinstance(rules, dict)
                or set(rules) != set(HOUSE_RULES) or any(type(value) is not bool for value in rules.values())):
            raise ValueError("Invalid house rules for this duel.")
        if rules != self.house_rules:
            # Publish only booleans. Any changes to native summon procedures
            # occur in the refresh command, never within a suspended selection.
            script = "\n".join(f"YugiohSimHouseRules.{key} = {str(value).lower()}"
                               for key, value in rules.items()).encode("ascii")
            self.house_rules_revision += 1
            name = f"house_rules_update_{self.house_rules_revision}.lua".encode("ascii")
            if not self.core.load_script(self.duel.handle, script, len(script), name):
                raise RuntimeError("Could not update duel house rules.")
            self.duel.check_errors()
            self.house_rules = rules.copy()
            self.native_house_rules["draw_two"] = rules["draw_two"]
        if self.waiting is not None:
            kind, actions, _, _ = self.waiting
            if kind in (IDLE, BATTLE) and self.refresh_house_rules(actions):
                self.waiting = None
                return self.advance()
        return {"type": "house_rules_state", "house_rules": self.house_rules,
                "native_house_rules": self.native_house_rules}

    def set_debug_mode(self, enabled):
        """Change inspection immediately; change native rules only at a legal prompt."""
        if type(enabled) is not bool or self.result is not None or self.self_play:
            raise ValueError("Debug Mode requires an active interactive duel.")
        self.debug_mode = enabled
        if self.native_debug_mode != enabled and self.waiting is not None:
            kind, _, _, available = self.waiting
            label = "debug_enable" if enabled else "debug_disable"
            toggle = next((item for item in available if item["action"] == label), None)
            if kind in (IDLE, BATTLE) and toggle is not None:
                return self.act(self.identifier, toggle["id"])
        return {"type": "debug_state", "debug_mode": self.debug_mode,
                "native_debug_mode": self.native_debug_mode,
                "revealed_opposing_hand": self.debug_hand()}

    def surrender(self):
        if self.debug_mode:
            raise ValueError("Surrender is unavailable in Debug Mode.")
        if self.result is None:
            self.waiting = None
            self.result = {"winner": 1, "reason": 0, "surrendered": True}
        return self.snapshot()

    def describe(self, card):
        if card.code in self.descriptions:
            return self.descriptions[card.code]
        record = self.resources.cards[card.code]
        details = {"id": card.code, "name": record.name, "description": record.description,
                   "attack": card.attack, "defense": card.defense, "level": card.level,
                   "image": self.resources.card_image(card.code),
                   "artwork_selected": self.resources.artwork.selected_path(card.code) is not None,
                   "anime_manga": bool(record.ot & ANIME_MANGA_FLAG),
                   "flip": card.code in FLIP_MONSTERS, "effect_monster": bool(record.type & 0x20),
                   "original_attack": record.attack, "original_defense": record.defense,
                   "spell": bool(record.type & 0x2), "trap": bool(record.type & 0x4), "type_flags": record.type,
                   "type_line": card_type_line(record.type, record.race)}
        self.descriptions[card.code] = details
        return details

    def stat_metadata(self, seat, slot, code):
        record = self.resources.cards[code]
        base = self.presentation_base_stats.get((seat, slot))
        attack, defense = base[1:] if base and base[0] == code else (record.attack, record.defense)
        return {"original_attack": record.attack, "original_defense": record.defense,
                "base_attack": attack, "base_defense": defense}

    def describe_field_monster(self, seat, monster):
        if monster.card is None:
            return None
        details = self.describe_owned_card(monster.card, seat, LOCATION_MZONE, monster.slot)
        if not monster.face_up:
            return details
        race = self.duel.monster_race(seat, monster.slot)
        original_race = self.resources.cards[monster.card.code].race
        if race is not None and race != original_race:
            details = {**details, "changed_race": race}
        stats = self.duel.monster_stats(seat, monster.slot)
        if stats is None:
            return details
        return {**details, "attack": stats[0], "defense": stats[1],
                **self.stat_metadata(seat, monster.slot, monster.card.code)}

    def describe_owned_card(self, card, seat, location, slot):
        owner = self.duel.card_owner(seat, location, slot)
        return {**self.describe(card), "owner": seat if owner is None else owner}

    def describe_grave_card(self, seat, slot):
        details = self.describe(self.state.graves[seat][slot])
        return {**details, "list_properties": ["material"]} if self.fusion_graves[seat][slot] else details

    def queue_fusion_scene(self):
        if self.fusion["shown"]:
            return
        self.fusion["shown"] = True
        self.visual_events.append({
            "type": "fusion_scene", "player": self.fusion["player"],
            "card": self.decks_visible_card(self.fusion["code"]),
            "materials": [self.decks_visible_card(code) for _, code in self.fusion["selected"]],
        })

    def start_fusion(self, player, code):
        self.fusion = {"player": player, "code": code, "selected": [], "shown": False, "minimum": 0}

    def is_fusion_result(self, player, code):
        if self.fusion is None or self.fusion["player"] != player:
            return False
        if self.fusion["code"] == code:
            return True
        record = self.resources.cards.get(code)
        return bool(self.fusion["code"] == 0 and self.fusion.get("marks_cleared")
                    and record and record.type & TYPE_FUSION)

    def visible_extra_deck(self, seat, count):
        cards = []
        for slot in range(count):
            card = self.duel.extra_card(seat, slot)
            if card is None:
                continue
            code, position = card
            face_up = bool(position & FACE_UP)
            if seat == 1 and not self.debug_mode and not face_up:
                continue
            record = self.resources.cards[code]
            details = self.describe(Card(code, record.attack, record.defense, record.level & 0xFF))
            cards.append({"face_up": face_up, "card": details})
        return cards

    def publish_field_scene(self):
        for seat, code in list(self.activated_fields.items()):
            if self.spells[seat].get(FIELD_SLOT) != (code, True):
                del self.activated_fields[seat]
        seat = next(reversed(self.activated_fields), self.turn_player)
        code = self.activated_fields.get(seat, 0)
        activated = code != 0 and self.new_field == (seat, code)
        # A replacement can send the old card away before the new chain link resolves.
        # Keep the old artwork during that window so the two fields transition directly.
        if code != self.field_scene and not activated and any(
                chain not in self.negated_chains and slot == FIELD_SLOT
                and self.resources.cards[candidate].type & TYPE_FIELD
                and self.spells[player].get(slot) == (candidate, True)
                for chain, (player, slot, candidate) in self.chain_spell_sources.items()):
            return
        if code != self.field_scene or activated:
            self.field_scene = code
            self.visual_events.append({"type": "field_scene", "player": seat, "code": code, "activated": activated,
                                       "card": self.resources.field_asset_card(code) if code else None})
        self.new_field = None

    def snapshot(self):
        if self.after_battle_damage:
            self.finish_surviving_defender()
        self.publish_field_scene()
        # Presentation only: a returning Field Spell's painting clears before
        # hand shuffle, and the resolving Spell leaves after the shuffle.
        events = self.visual_events
        # Within a lingering confirmation batch, pair each reveal with its own
        # authoritative destruction. Native hand indices are translated below.
        shuffles = [i for i, event in enumerate(events) if event["type"] == "hand_shuffle"]
        if shuffles:
            field = [event for event in events if event["type"] == "field_scene" and not event["activated"]]
            delayed = [event for event in events if event.get("after_return_shuffle")]
            if field or delayed:
                events[:] = [event for event in events if event not in field and event not in delayed]
                first = next(i for i, event in enumerate(events) if event["type"] == "hand_shuffle")
                events[first:first] = field
                last = max(i for i, event in enumerate(events) if event["type"] == "hand_shuffle")
                events[last+1:last+1] = delayed
        if not self.resolving_chain:
            self.returning_spell_sources.clear()
        if self.self_play:
            # Preserve the same engine/event processing but do not build a
            # renderer snapshot, query artwork/equip links or send JSON to Godot.
            self.visual_events.clear()
            self.defender_sweep_index = 0
            self.backrow_arrivals.clear()
            self.field_asset_queue.clear()
            for logger in self.decision_logs:
                logger.drain()
            return {"result": self.result, "turn": self.state.turn,
                    "lp": list(self.state.life), "frames": self.frames_processed}
        view = self.state.observe(0)
        hand_order = self.human_hand_order.snapshot()
        prompt = None
        if self.waiting:
            kind, _, _, available = self.waiting
            prompt = {"id": self.identifier, "kind": kind,
                      "actions": [HumanHandOrder.action(action, hand_order) for action in available]}
            if self.grave_tribute_prompt:
                prompt["grave_tribute"] = True
                prompt["tribute_materials"] = [pick for pick in self.summon_tribute_picks if pick[1] == LOCATION_MZONE]
                prompt["grave_tribute_slots"] = [slot for seat, location, slot in self.summon_tribute_picks
                                                 if seat == 0 and location == LOCATION_GRAVE]
            if kind == PLACE and self.resolving_chain:
                prompt["effect_placement"] = True
            if kind == SELECT_POSITION:
                code = self.waiting[1][0].code
                card = self.state.cards.get(code)
                if card is None:
                    record = self.resources.cards.get(code)
                    if record is not None:
                        card = Card(code, record.attack, record.defense, record.level & 0xFF)
                prompt["position_card"] = self.describe(card) if card is not None else None
            if self.special_summon_pending and any(choice["action"] == "tribute" for choice in available):
                prompt["tribute_materials"] = self.summon_tribute_picks.copy()
            if self.fusion is not None and self.fusion["player"] == 0:
                if self.fusion_material_prompt:
                    prompt["fusion"] = {"stage": "materials", "minimum": self.fusion["minimum"],
                                        "selected": [HumanHandOrder.location(target, hand_order,
                                            self.fusion.get("hand_tokens", {}).get(tuple(target)))
                                            for target, _ in self.fusion["selected"]]}
                elif kind == SELECT_POSITION and self.fusion["shown"]:
                    prompt["fusion"] = {"stage": "position", "card": self.decks_visible_card(self.fusion["code"])}
        equips = {}
        links = set()
        public_cards = set()
        for seat, monsters in enumerate((view.own, view.opposing)):
            public_cards.update((seat, LOCATION_MZONE, monster.slot) for monster in monsters if monster.face_up)
        for seat, row in enumerate(self.spells):
            for slot, (_, face_up) in row.items():
                if not face_up:
                    continue
                source = (seat, LOCATION_SZONE, slot)
                public_cards.add(source)
                if (target := self.duel.equip_target(seat, slot)) is not None:
                    equips.setdefault(target, []).append((seat, slot))
                    links.add((source, (target[0], LOCATION_MZONE, target[1]), "equip"))
        for source in public_cards:
            seat, zone, slot = source
            if zone == LOCATION_SZONE:
                code = self.spells[seat][slot][0]
                record = self.resources.cards[code]
                if record.type & 0x40000:
                    continue
                if not record.type & 0x20000:
                    continue
                kind = "conti"
            elif zone == LOCATION_MZONE:
                monster = self.state.monsters[seat][slot]
                if monster.card.code != 52675689:
                    continue
                kind = "rusi"
            else:
                continue
            links.update((source, target, kind) for target in self.duel.card_targets(*source) if target != source)
        links.update(self.stat_relationships)
        public_links = sorted({(*sorted((source, target)), kind) for source, target, kind in links
                               if source in public_cards and target in public_cards})
        board = [
            [{"slot": monster.slot, "attack": monster.in_attack, "face_up": monster.face_up,
              "card": self.describe_field_monster(seat, monster),
              "attacked": (seat, monster.slot) in self.attacked_slots,
              "position_locked": (seat, monster.slot) in self.position_locks,
              "equips": equips.get((seat, monster.slot), []) if monster.face_up else []}
             for monster in row]
            for seat, row in enumerate((view.own, view.opposing))
        ]
        self.stamp_hand_events(hand_order, hand_order)
        visual_events = [HumanHandOrder.event(event, event["_human_hand_before"], event["_human_hand_after"])
                         for event in self.visual_events]
        visual_events = order_equip_stat_events(self.order_crush_checks(visual_events))
        self.visual_events = []
        self.defender_sweep_index = 0
        self.backrow_arrivals.clear()
        asset_queue, self.field_asset_queue = self.field_asset_queue, []
        extra_counts = [self.count(seat, LOCATION_EXTRA) for seat in (0, 1)]
        return {"type": "duel", "turn": view.turn, "turn_player": self.turn_player,
                "phase": self.phase, "decks": self.deck_labels,
                "attack_slots": self.attack_ready,
                "hand": [self.describe_owned_card(view.hand[slot], 0, LOCATION_HAND, slot)
                         for slot in self.human_hand_order.native_slots_in_display_order()],
                "opposing_hand": view.opposing_hand_count, "board": board,
                "revealed_opposing_hand": self.debug_hand(),
                "card_links": public_links,
                "equip_preview": ({**self.equip_preview, "slot": HumanHandOrder.location((self.equip_preview["player"], self.equip_preview["location"], self.equip_preview["slot"]), hand_order, self.equip_preview.get("_human_hand_token"))[2]} if self.equip_preview is not None else None),
                "spells": [[{"slot": slot, "face_up": face_up,
                             "elapsed_turns": self.swords_counters.get((seat, slot), 0),
                             "race_mask": self.announced_races.get((seat, slot), 0) if face_up else 0,
                             "set_this_turn": self.backrow_set_turn.get((seat, slot)) == view.turn,
                             "card": self.describe(self.state.cards[code]) if face_up or seat == 0 else None}
                            for slot, (code, face_up) in row.items()] for seat, row in enumerate(self.spells)],
                "lp": [view.life + sum(e['amount'] for e in self.pending_attack_costs if e['player'] == 0), view.opposing_life + sum(e['amount'] for e in self.pending_attack_costs if e['player'] == 1)], "deck_counts": [self.count(p, LOCATION_DECK) for p in (0, 1)],
                "deck_tops": [self.decks_visible_card(self.cyber_revealed[p]) or self.deck_top(p) for p in (0, 1)],
                "field_scene": self.field_scene,
                "field_assets": asset_queue,
                "extra_counts": extra_counts,
                "extra": [self.visible_extra_deck(seat, count) for seat, count in enumerate(extra_counts)],
                "banished_counts": [len(row) for row in self.banished],
                "banished": [[{"face_up": face_up,
                               "card": self.decks_visible_card(code) if face_up or seat == 0 else None}
                              for code, face_up in row] for seat, row in enumerate(self.banished)],
                "grave": [[self.describe_grave_card(seat, slot) for slot in range(len(row))]
                          for seat, row in enumerate(self.state.graves)],
                "events": list(self.events), "visual_events": visual_events,
                "ai_log_id": self.decision_log.id, "ai_log_path": str(self.decision_log.path),
                "ai_log_error": self.decision_log.error, "ai_decisions": self.decision_log.drain(),
                "prompt": prompt, "result": self.result, "debug_mode": self.debug_mode,
                "native_debug_mode": self.native_debug_mode,
                "classic_field_spells": self.classic_field_spells,
                "house_rules": self.house_rules, "native_house_rules": self.native_house_rules,
                "in_damage_step": self.in_damage_step,
                "normal_placement_used": 0 in self.normal_placements}

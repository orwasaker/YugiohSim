"""Bounded Normal Monster duel for exercising the real core protocol."""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from random import Random
from struct import error as StructError, calcsize, pack, unpack_from

from .core import AWAITING, CONTINUE, Duel, LOCATION_DECK, LOCATION_EXTRA, LOCATION_GRAVE, LOCATION_HAND, LOCATION_MZONE


RETRY, WIN, NEW_TURN, DAMAGE = 1, 5, 40, 91
RECOVER = 92
LPUPDATE = 94
PAY_LPCOST = 100
BATTLE, IDLE, EFFECT_YES_NO, YES_NO = 10, 11, 12, 13
SELECT_OPTION = 14
SELECT_CARD, CHAIN, PLACE = 15, 16, 18
SELECT_POSITION = 19
TRIBUTE = 20
SORT_CHAIN = 21
SELECT_SUM = 23
SORT_CARD = 25
SELECT_UNSELECT = 26
ANNOUNCE_RACE, ANNOUNCE_NUMBER = 140, 143
SEED = (1, 2, 3, 4)
DEBUG_DESCRIPTIONS = {
    0x59530001: "debug_enable", 0x59530002: "debug_disable",
    0x59530003: "debug_deck", 0x59530004: "debug_grave",
    0x59530040: "refresh_house_rules", 0x59530041: "add_random_spell_trap",
    0x59530042: "shuffle_grave_banish_to_deck",
}
DEBUG_REPOSITION_BASE = 0x59530020
DEBUG_COIN_OPTIONS = {0x59530010: "debug_coin_heads", 0x59530011: "debug_coin_tails"}
DEBUG_PILE_CANCEL = 0x59530012
# Thirteen playsets and one copy of the last card, 40 cards per side.
DECKS = (
    (7359741, 11321183, 14531242, 23771716, 30532390, 97590747, 5053103,
     48305365, 50930991, 51934376, 75953262, 24611934, 91939608, 66672569),
    (32274490, 38916461, 55550921, 49417509, 76184692, 90357090, 68516705,
     76812113, 92667214, 91152256, 84990171, 5434080, 1784619, 67724379),
)


@dataclass(frozen=True)
class Action:
    label: str
    response: bytes
    code: int = 0
    target: tuple[int, int, int] | None = None
    origin: tuple[int, int, int] | None = None
    direct: bool = False
    targets: tuple[tuple[int, int, int], ...] = ()
    selection_count: int = 0
    order_cards: tuple[int, ...] = ()
    selection_bounds: tuple[int, int] | None = None
    candidate_codes: tuple[int, ...] = ()
    variable_selection: bool = False
    debug_reposition: bool = False
    sum_requirement: int = 0
    sum_mode: int = 0
    sum_values: tuple[int, ...] = ()
    sum_mandatory: tuple[int, ...] = ()
    # Generic yes/no messages carry a description rather than a card location.
    description: int | None = None


def valid_sum(action, slots):
    if any(type(i) is not int or not 0 <= i < len(action.targets) for i in slots) or len(set(slots)) != len(slots):
        return False
    values = action.sum_mandatory + tuple(action.sum_values[i] for i in slots)
    if not values:
        return False
    pairs = [(v & 0xffff, v >> 16) for v in values]
    if action.sum_mode:
        lows = [min(a,b) if b else a for a,b in pairs]
        highs = [max(a,b) for a,b in pairs]
        return sum(highs) >= action.sum_requirement and sum(lows)-min(lows) < action.sum_requirement
    minimum, maximum = action.selection_bounds
    if not minimum <= len(slots) <= maximum:
        return False
    sums = {0}
    for a,b in pairs:
        sums = {x+y for x in sums for y in ((a,b) if b else (a,)) if x+y <= action.sum_requirement}
    return action.sum_requirement in sums


def sum_combinations(action):
    # Enumerate native candidate indices; never substitute displayed hand slots.
    minimum, maximum = action.selection_bounds
    for count in range(0 if action.sum_mandatory else 1, len(action.targets)+1):
        if not action.sum_mode and not minimum <= count <= maximum:
            continue
        for indices in combinations(range(len(action.targets)), count):
            if valid_sum(action, indices):
                yield indices


def action_response(action, slots=None):
    if action.label == "select_sum":
        if not isinstance(slots, (list, tuple)) or not valid_sum(action, slots):
            raise ValueError("Choose materials satisfying the required sum.")
        return pack(f"<{len(slots)+2}I", 0, len(slots), *slots)
    if action.order_cards:
        count = len(action.order_cards)
        if (not isinstance(slots, (list, tuple)) or len(slots) != count
                or any(type(slot) is not int for slot in slots) or set(slots) != set(range(count))):
            raise ValueError("Choose each card exactly once, starting with the top card.")
        ranks = bytearray(count)
        for rank, index in enumerate(slots):
            ranks[index] = rank
        return bytes(ranks)
    if action.selection_bounds is not None:
        minimum, maximum = action.selection_bounds
        if (not isinstance(slots, (list, tuple)) or not minimum <= len(slots) <= maximum
                or any(type(index) is not int or not 0 <= index < len(action.targets) for index in slots)
                or len(set(slots)) != len(slots)):
            raise ValueError(f"Choose between {minimum} and {maximum} available cards.")
        return pack(f"<{len(slots) + 2}I", 0, len(slots), *slots)
    if not action.selection_count:
        return action.response
    if (not isinstance(slots, (list, tuple)) or len(slots) != action.selection_count
            or any(type(slot) is not int for slot in slots) or len(set(slots)) != len(slots)):
        raise ValueError(f"Choose {action.selection_count} different cards to discard.")
    indices = {slot: index for index, (_, _, slot) in enumerate(action.targets)}
    if any(slot not in indices for slot in slots):
        raise ValueError("Choose cards in the current hand.")
    return pack(f"<{len(slots) + 2}I", 0, len(slots), *(indices[slot] for slot in slots))


class Cursor:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def read(self, fmt):
        result = unpack_from("<" + fmt, self.data, self.offset)
        self.offset += calcsize("<" + fmt)
        return result

    def entries(self, fmt):
        count, = self.read("I")
        if count > (len(self.data) - self.offset) // calcsize("<" + fmt):
            raise RuntimeError("Invalid choice count in core prompt.")
        return [self.read(fmt) for _ in range(count)]

    def finish(self):
        if self.offset != len(self.data):
            raise RuntimeError("Unexpected trailing bytes in core prompt.")


def messages(data):
    cursor = Cursor(data)
    while cursor.offset < len(data):
        length, = cursor.read("I")
        end = cursor.offset + length
        if not length or end > len(data):
            raise RuntimeError(f"Invalid core message length {length}.")
        yield data[cursor.offset], data[cursor.offset + 1:end]
        cursor.offset = end


def numbered_actions(command, label, entries):
    actions = []
    for index, entry in enumerate(entries):
        response = pack("<I", index << 16 | command)
        debug = DEBUG_DESCRIPTIONS.get(entry[4]) if label == "activate" and entry[0] == 0 else None
        if (label == "activate" and command == 5 and entry[0] == 0
                and DEBUG_REPOSITION_BASE <= entry[4] < DEBUG_REPOSITION_BASE + 7):
            slot = entry[4] - DEBUG_REPOSITION_BASE
            actions.append(Action("reposition", response, origin=(0, LOCATION_MZONE, slot),
                                  debug_reposition=True))
        elif debug:
            actions.append(Action(debug, response))
        else:
            actions.append(Action(label, response, entry[0], origin=tuple(entry[1:4]),
                                  direct=label == "attack" and bool(entry[4])))
    return actions


def decode_prompt(kind, body, *, include_cancel=False):
    cursor = Cursor(body)
    player, = cursor.read("B")
    if player not in (0, 1):
        raise RuntimeError(f"Unexpected prompt player {player}.")
    choices = []
    if kind == IDLE:
        labels = ("normal_summon", "special_summon", "reposition", "set_monster",
                  "set_spell_trap", "activate")
        for command, label in enumerate(labels):
            # This Win32 binary sends the one-byte reposition sequence read by
            # EDOPro 41.0.2, even though the linked source writes uint32_t.
            fmt = {"reposition": "IBBB", "activate": "IBBIQB"}.get(label, "IBBI")
            choices.extend(numbered_actions(command, label, cursor.entries(fmt)))
        for command, label in enumerate(("battle_phase", "end_phase", "shuffle_hand"), 6):
            if cursor.read("B")[0]:
                choices.append(Action(label, pack("<I", command)))
    elif kind == BATTLE:
        choices.extend(numbered_actions(0, "activate", cursor.entries("IBBIQB")))
        choices.extend(numbered_actions(1, "attack", cursor.entries("IBBBB")))
        for command, label in enumerate(("main_phase_2", "end_phase"), 2):
            if cursor.read("B")[0]:
                choices.append(Action(label, pack("<I", command)))
    elif kind == CHAIN:
        _, forced, _, _ = cursor.read("BBII")
        entries = cursor.entries("IBBIIQB")
        choices.extend(Action("chain", pack("<i", index), entry[0], origin=tuple(entry[1:4]))
                       for index, entry in enumerate(entries))
        if not forced:
            choices.append(Action("pass_chain", pack("<i", -1)))
    elif kind == PLACE:
        count, blocked = cursor.read("BI")
        if count != 1:
            raise RuntimeError(f"Smoke controller only supports single-zone placement, got {count}.")
        for side in (0, 1):
            for location, shift, slots in ((4, 0, 7), (8, 8, 8)):
                for slot in range(slots):
                    if not blocked & (1 << (16 * side + shift + slot)):
                        choices.append(Action("place", bytes((player ^ side, location, slot))))
    elif kind == SELECT_POSITION:
        code, positions = cursor.read("IB")
        for mask, label in [(1, "summon_attack"), (2, "summon_set_attack"),
                            (4, "summon_defense"), (8, "summon_set_defense")]:
            if positions & mask:
                choices.append(Action(label, pack("<I", mask), code))
    elif kind in (SELECT_CARD, TRIBUTE):
        cancelable, minimum, maximum = cursor.read("BII")
        entries = cursor.entries("IBBIB" if kind == TRIBUTE else "IBBII")
        if kind == TRIBUTE and 1 <= minimum <= maximum <= 2 and maximum > 1:
            # The core expects a single response listing the indices of the chosen group.
            for count in range(1, maximum + 1):
                for indices in combinations(range(len(entries)), count):
                    if sum(entries[i][-1] for i in indices) < minimum:
                        continue
                    targets = tuple(tuple(entries[i][1:4]) for i in indices)
                    choices.append(Action("tribute_group", pack(f"<{count + 2}I", 0, count, *indices),
                                          targets=targets))
        elif (kind == SELECT_CARD and 1 < minimum == maximum <= len(entries)
              and all(entry[1:3] == (player, LOCATION_HAND) for entry in entries)):
            targets = tuple(tuple(entry[1:4]) for entry in entries)
            choices.append(Action("discard_group", b"", targets=targets, selection_count=minimum))
        elif (kind == SELECT_CARD and minimum == maximum == 2
              and all(entry[1:3] == (player, LOCATION_MZONE) for entry in entries)):
            for first, second in combinations(range(len(entries)), 2):
                targets = (tuple(entries[first][1:4]), tuple(entries[second][1:4]))
                choices.append(Action("effect_group", pack("<4I", 0, 2, first, second), targets=targets))
        elif kind == SELECT_CARD and minimum <= maximum and (minimum != maximum or minimum > 1):
            choices.append(Action("select_group", b"", targets=tuple(tuple(entry[1:4]) for entry in entries),
                                  selection_bounds=(minimum, min(maximum, len(entries))),
                                  candidate_codes=tuple(entry[0] for entry in entries)))
        elif minimum == 1 and maximum == 1:
            # Own-deck search candidates and Graveyard cards are visible to the chooser.
            label = "tribute" if kind == TRIBUTE else "select_card"
            choices.extend(Action(label, pack("<III", 0, 1, index),
                                  code=code if kind == SELECT_CARD and
                                  (location == LOCATION_GRAVE or
                                   (controller == player and location in (LOCATION_DECK, LOCATION_EXTRA))) else 0,
                                  target=(controller, location, sequence))
                           for index, (code, controller, location, sequence, value) in enumerate(entries)
                           if kind != TRIBUTE or value >= minimum)
        else:
            raise RuntimeError(f"Unsupported card selection range {minimum}–{maximum}.")
        if include_cancel and cancelable:
            choices.append(Action("cancel_selection", pack("<i", -1)))
    elif kind == SELECT_SUM:
        mode, required, minimum, maximum = cursor.read("BIII")
        mandatory = cursor.entries("IBBIII")
        entries = cursor.entries("IBBIII")
        choices.append(Action("select_sum", b"", targets=tuple(tuple(e[1:4]) for e in entries),
                              selection_bounds=(minimum, maximum), candidate_codes=tuple(e[0] for e in entries),
                              sum_requirement=required, sum_mode=mode, sum_values=tuple(e[-1] for e in entries),
                              sum_mandatory=tuple(e[-1] for e in mandatory)))
    elif kind == SELECT_UNSELECT:
        finishable, cancelable, minimum, maximum = cursor.read("BBII")
        if not 0 <= minimum <= maximum:
            raise RuntimeError(f"Unsupported card toggle range {minimum}–{maximum}.")
        selectable = cursor.entries("IBBII")
        selected = cursor.entries("IBBII")
        choices.extend(Action("select_toggle", pack("<II", 1, index), code=code,
                              target=(controller, location, sequence))
                       for index, (code, controller, location, sequence, _) in enumerate(selectable))
        if include_cancel:
            choices.extend(Action("unselect_toggle", pack("<II", 1, index), code=code,
                                  target=(controller, location, sequence))
                           for index, (code, controller, location, sequence, _)
                           in enumerate(selected, len(selectable)))
        if finishable:
            choices.append(Action("finish_selection", pack("<i", -1), variable_selection=minimum < maximum))
        elif include_cancel and cancelable:
            choices.append(Action("cancel_selection", pack("<i", -1)))
    elif kind == SORT_CHAIN:
        # Simultaneous mandatory effects, including multiple attack costs.
        entries = cursor.entries("IBII")
        if not entries or len(entries) > 127:
            raise RuntimeError("Unsupported simultaneous-effect ordering prompt.")
        choices = [Action("sort_chain", bytes(range(len(entries))),
                          targets=tuple(tuple(entry[1:4]) for entry in entries),
                          candidate_codes=tuple(entry[0] for entry in entries))]
    elif kind == SORT_CARD:
        entries = cursor.entries("IBII")
        if not entries or len(entries) > 127 or any(location != LOCATION_DECK for _, _, location, _ in entries):
            raise RuntimeError("Unsupported card-ordering prompt.")
        choices = [Action("sort_deck", b"", order_cards=tuple(entry[0] for entry in entries))]
    elif kind == ANNOUNCE_RACE:
        count, mask = cursor.read("BQ")
        races = tuple(1 << i for i in range(64) if mask & (1 << i))
        if count == 1:
            choices = [Action("announce_race", pack("<Q", race), race) for race in races]
        else:
            choices = [Action("announce_race", pack("<Q", sum(group)), sum(group)) for group in combinations(races, count)]
    elif kind == ANNOUNCE_NUMBER:
        count, = cursor.read("B")
        choices = [Action("announce_number", pack("<I", index), value)
                   for index, value in enumerate(cursor.read("Q" * count))]
    elif kind == EFFECT_YES_NO:
        code, controller, location, sequence, _, _ = cursor.read("IBBIIQ")
        choices = [Action("yes", pack("<i", 1), code, origin=(controller, location, sequence)),
                   Action("no", pack("<i", 0))]
    elif kind == YES_NO:
        description, = cursor.read("Q")
        choices = [Action("yes", pack("<I", 1), description=description),
                   Action("no", pack("<I", 0), description=description)]
    elif kind == SELECT_OPTION:
        count, = cursor.read("B")
        options = cursor.read("Q" * count)
        pile_zone = (options[0] >> 32) & 0xFF if options else 0
        if len(options) == 2 and set(options) == {60, 61}:
            choices = [Action("coin_heads" if option == 60 else "coin_tails", pack("<I", index))
                       for index, option in enumerate(options)]
        elif len(options) == 2 and set(options) == DEBUG_COIN_OPTIONS.keys() and player == 0:
            choices = [Action(DEBUG_COIN_OPTIONS[option], pack("<I", index))
                       for index, option in enumerate(options)]
        elif (player == 0 and len(options) > 1 and options[-1] == DEBUG_PILE_CANCEL
              and pile_zone in (LOCATION_DECK, LOCATION_GRAVE)
              and all(option >> 48 == 0x5953
                      and (option >> 32) & 0xFF == pile_zone for option in options[:-1])):
            choices = [Action("debug_take_card", pack("<I", index), option & 0xFFFFFFFF,
                              target=(0, pile_zone, (option >> 40) & 0xFF))
                       for index, option in enumerate(options[:-1])]
            choices.append(Action("debug_close_pile", pack("<I", count - 1)))
        else:
            choices = [Action("select_option", pack("<I", index), option)
                       for index, option in enumerate(options)]
    else:
        raise RuntimeError(f"Unsupported prompt {kind}: {body.hex()}")
    cursor.finish()
    if kind == IDLE:
        # Prefer the ordinary rules-engine position command when available.
        # The debug command is a fallback for same-turn/repeated changes.
        native_positions = {action.origin for action in choices
                            if action.label == "reposition" and not action.debug_reposition}
        choices = [action for action in choices if not action.debug_reposition
                   or (player == 0 and action.origin not in native_positions)]
    return player, choices


def choose(choices, cards):
    for label in ("normal_summon", "attack", "battle_phase", "end_phase",
                  "main_phase_2", "pass_chain", "chain", "place", "select_card", "yes", "select_option"):
        options = [choice for choice in choices if choice.label == label]
        if options:
            if label == "normal_summon":
                return max(options, key=lambda option: cards[option.code].attack)
            return options[0]
    raise RuntimeError("No supported action among the core's legal choices.")


def run_duel(core, resources, trace):
    decks = [[code for code in codes[:-1] for _ in range(3)] + [codes[-1]]
             for codes in DECKS]
    shuffle_seed = 20261125
    rng = Random(shuffle_seed)
    for deck in decks:
        rng.shuffle(deck)
    trace.update(seed=SEED, shuffle_seed=shuffle_seed, decks=decks,
                 turns=[], decisions=[], damage=[], messages={})
    counts = Counter()
    with Duel(core, resources, SEED) as duel:
        for player, deck in enumerate(decks):
            if len(deck) != 40 or max(Counter(deck).values()) > 3:
                raise RuntimeError("Invalid smoke deck size or copy limit.")
            for code in deck:
                card = resources.cards[code]
                if card.type != 0x11 or not 1 <= card.level <= 4 or not card.ot & 3:
                    raise RuntimeError(f"Expected a playable low-level Normal Monster: {card.name}")
                duel.add(player, code)
            if core.count(duel.handle, player, LOCATION_DECK) != len(deck):
                raise RuntimeError(f"The core did not register all cards for player {player}.")
        core.start(duel.handle)
        for _ in range(2000):
            status, data = duel.process()
            batch = list(messages(data))
            for kind, body in batch:
                counts[kind] += 1
                trace["messages"] = dict(counts)
                if kind == RETRY:
                    raise RuntimeError(f"Core rejected response {trace['decisions'][-1]}.")
                if kind == NEW_TURN:
                    trace["turns"].append(body[0])
                if kind == DAMAGE:
                    player, amount = unpack_from("<BI", body)
                    trace["damage"].append({"player": player, "amount": amount})
                if kind == WIN:
                    winner, reason = body
                    trace["result"] = {"winner": winner, "reason": reason}
                    return
            if status == AWAITING and batch:
                kind, body = batch[-1]
                try:
                    player, choices = decode_prompt(kind, body)
                except (RuntimeError, StructError) as error:
                    raise RuntimeError(f"Cannot decode prompt {kind}: {body.hex()}") from error
                if kind == IDLE and "opening_hand_count" not in trace:
                    hand_count = core.count(duel.handle, player, LOCATION_HAND)
                    trace["opening_hand_count"] = hand_count
                    if hand_count != 6 or core.count(duel.handle, 1 - player, LOCATION_HAND) != 5:
                        raise RuntimeError("Only the starting player should draw a sixth card on turn one.")
                    if any(choice.label == "battle_phase" for choice in choices):
                        raise RuntimeError("The first-turn draw must not enable a first-turn Battle Phase.")
                selected = choose(choices, resources.cards)
                detail = dict(player=player, prompt=kind, offered=len(choices),
                              action=selected.label, response=selected.response.hex())
                if selected.code:
                    detail["card"] = resources.cards[selected.code].name
                trace["decisions"].append(detail)
                core.respond(duel.handle, selected.response, len(selected.response))
            elif status != CONTINUE:
                raise RuntimeError(f"Core stopped without a win message (status {status}).")
    raise RuntimeError("Duel exceeded the 2000-call processing limit.")

"""Compare chaining Waboku to Mystical Space Typhoon with passing."""

from struct import error as StructError, unpack

from .core import (
    AWAITING, CONTINUE, Duel, LOCATION_DECK, LOCATION_GRAVE, LOCATION_MZONE, LOCATION_SZONE,
)
from .smoke_duel import (
    BATTLE, CHAIN, DAMAGE, DECKS, IDLE, NEW_TURN, PLACE, RETRY, SEED, SELECT_CARD, WIN,
    decode_prompt, messages,
)


MECHANICALCHASER = 7359741
TYPHOON = 5318639
WABOKU = 12607053
TRAP_HOLE = 4206964
MOVE, CHAINING, CHAIN_SOLVING, CHAIN_SOLVED, CHAIN_END, ATTACK = 50, 70, 72, 73, 74, 110
REASON_DESTROY = 1
TARGET_SLOT = (1, LOCATION_SZONE, 0)


def fixture_deck(opening):
    filler = [code for group in DECKS for code in group if code not in opening for _ in range(3)]
    return list(opening) + filler[:40 - len(opening)]


def select_action(kind, player, choices, state, scripted, chain_waboku):
    turn = len(state["turns"])
    if kind == CHAIN:
        label, code = "pass_chain", 0
        if chain_waboku and player == 1 and state["chain_cards"] == [TYPHOON]:
            label, code = "chain", WABOKU
    elif kind == PLACE and choices:
        return choices[0]
    elif kind == SELECT_CARD:
        options = [choice for choice in choices if choice.target == TARGET_SLOT]
        if turn != 3 or player != 0 or len(choices) != 2 or len(options) != 1 or state["target"]:
            raise RuntimeError("Expected two backrow targets including Player 1's first slot.")
        state["target"] = options[0].target
        state["target_choices"] = [choice.target for choice in choices]
        return options[0]
    elif scripted and (turn, kind, player) == scripted[0][:3]:
        _, _, _, label, code = scripted.pop(0)
    else:
        raise RuntimeError(f"Unexpected prompt {kind} for player {player} on turn {turn}.")
    for choice in choices:
        if choice.label == label and choice.code == code:
            return choice
    raise RuntimeError(f"Core did not offer {label} for code {code} to player {player} on turn {turn}.")


def record_event(kind, body, state):
    if kind == NEW_TURN:
        state["turns"].append(unpack("<B", body)[0])
    elif kind == CHAINING:
        state["chain_cards"].append(int.from_bytes(body[:4], "little"))
    elif kind in (CHAIN_SOLVING, CHAIN_SOLVED):
        key = "chain_solving" if kind == CHAIN_SOLVING else "chain_solved"
        state[key].append(unpack("<B", body)[0])
    elif kind == CHAIN_END:
        state["chains_ended"] += 1
    elif kind == MOVE:
        code, player, previous, slot, _, controller, current, _, _, reason = unpack("<IBBIIBBIII", body)
        if previous == LOCATION_SZONE and current == LOCATION_GRAVE:
            state["backrow_to_grave"].append(
                dict(code=code, player=player, slot=slot, grave_player=controller,
                     destroyed=bool(reason & REASON_DESTROY)))
    elif kind == ATTACK:
        player, location, slot, _, _, target, _, _ = unpack("<BBIIBBII", body)
        state["attacks"].append(dict(player=player, location=location, slot=slot, direct=target == 0))
    elif kind == DAMAGE:
        player, amount = unpack("<BI", body)
        state["damage"].append(dict(player=player, amount=amount))
    elif kind in (RETRY, WIN):
        raise RuntimeError(f"Unexpected core message {kind} after {state['decisions'][-1:]}.")


def run_case(core, resources, chain_waboku, state):
    decks = (fixture_deck((MECHANICALCHASER, TYPHOON)), fixture_deck((WABOKU, TRAP_HOLE)))
    state.update(seed=SEED, decks_top_first=decks, turns=[], decisions=[], target=None,
                 chain_cards=[], chain_solving=[], chain_solved=[], chains_ended=0,
                 backrow_to_grave=[], attacks=[], damage=[])
    scripted = [
        (1, IDLE, 0, "normal_summon", MECHANICALCHASER),
        (1, IDLE, 0, "end_phase", 0),
        (2, IDLE, 1, "set_spell_trap", WABOKU),
        (2, IDLE, 1, "set_spell_trap", TRAP_HOLE),
        (2, IDLE, 1, "end_phase", 0),
        (3, IDLE, 0, "activate", TYPHOON),
        (3, IDLE, 0, "battle_phase", 0),
        (3, BATTLE, 0, "attack", MECHANICALCHASER),
        (3, BATTLE, 0, "end_phase", 0),
    ]
    with Duel(core, resources, SEED) as duel:
        for player, deck in enumerate(decks):
            # The core draws from the last card registered.
            for code in reversed(deck):
                duel.add(player, code)
            if core.count(duel.handle, player, LOCATION_DECK) != len(deck):
                raise RuntimeError(f"Incomplete deck for player {player}.")
        scripts = [resources.cards[code].script_name for code in (TYPHOON, WABOKU, TRAP_HOLE)]
        state["card_scripts"] = [name for name in scripts if name in duel.loaded_scripts]
        if state["card_scripts"] != scripts:
            raise RuntimeError(f"Expected Lua scripts {scripts}, loaded {state['card_scripts']}.")
        core.start(duel.handle)
        for _ in range(2000):
            status, data = duel.process()
            batch = list(messages(data))
            for kind, body in batch:
                record_event(kind, body, state)
            if len(state["turns"]) >= 4:
                state["board"] = {
                    "player_0_monsters": core.count(duel.handle, 0, LOCATION_MZONE),
                    "player_1_backrow": core.count(duel.handle, 1, LOCATION_SZONE),
                    "player_1_graveyard": core.count(duel.handle, 1, LOCATION_GRAVE),
                }
                break
            if status == AWAITING and batch:
                kind, body = batch[-1]
                try:
                    player, choices = decode_prompt(kind, body)
                except (RuntimeError, StructError) as error:
                    raise RuntimeError(f"Cannot decode fixture prompt {kind}: {body.hex()}") from error
                selected = select_action(kind, player, choices, state, scripted, chain_waboku)
                state["decisions"].append(dict(turn=len(state["turns"]), player=player, prompt=kind,
                                               action=selected.label, code=selected.code,
                                               response=selected.response.hex(), offered=len(choices)))
                core.respond(duel.handle, selected.response, len(selected.response))
            elif status != CONTINUE:
                raise RuntimeError(f"Effect fixture stopped early with status {status}.")
        else:
            raise RuntimeError("Effect fixture exceeded the processing limit.")

    expected_chain = [TYPHOON, WABOKU] if chain_waboku else [TYPHOON]
    expected_order = [2, 1] if chain_waboku else [1]
    expected = dict(
        turns=[0, 1, 0, 1], target=TARGET_SLOT, chain_cards=expected_chain,
        chain_solving=expected_order, chain_solved=expected_order, chains_ended=1,
        backrow_to_grave=[dict(code=WABOKU, player=1, slot=0, grave_player=1, destroyed=True),
                         dict(code=TYPHOON, player=0, slot=0, grave_player=0, destroyed=False)],
        attacks=[dict(player=0, location=LOCATION_MZONE, slot=0, direct=True)],
        damage=[] if chain_waboku else [dict(player=1, amount=1850)],
        board=dict(player_0_monsters=1, player_1_backrow=1, player_1_graveyard=1),
    )
    for key, value in expected.items():
        if state[key] != value:
            raise RuntimeError(f"Effect fixture {key}: expected {value}, got {state[key]}.")
    if scripted:
        raise RuntimeError(f"Effect fixture did not reach scripted actions {scripted}.")


def run_effect_fixture(core, resources, trace):
    trace["effect_cases"] = cases = {"chain_waboku": {}, "pass": {}}
    run_case(core, resources, True, cases["chain_waboku"])
    run_case(core, resources, False, cases["pass"])

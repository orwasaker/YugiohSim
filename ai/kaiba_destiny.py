"""Destiny Board: a secondary win condition, with public/own information only."""
from collections import Counter
from dataclasses import replace
from ai.observation import Monster
from ai.decks.beatdown import ScoredChoice
from ai.floodgates import from_view, card_activation_state

BOARD=94212438
FAKE_TRAP=3027001
MESSAGES=frozenset({31893528,67287533,94772232,30170981})
PIECES=MESSAGES|{BOARD}
PERSISTENT=0x20000|0x40000|0x1000000
FIELD=0x80000
WIPES={19613556,1224927}
# These are temporary cards that nonetheless remain on the field.
LINGERING={72302403}

def visible_pieces(v,enemy=False):
    row=v.opposing_backrow if enemy else v.own_face_up_backrow
    if v.backrow_slots:
        row=tuple(k for e,_,k,face in v.backrow_slots if e==enemy and face)
    return frozenset(k for k in row if k in PIECES)

def available_pieces(v):
    """Own current main-deck counts, known hand and field, not deck order."""
    counts=Counter(dict(v.own_deck_counts))
    counts.update(c.code for c in v.hand)
    return counts

def board_present(v):
    return BOARD in v.own_backrow or BOARD in visible_pieces(v) or any(
        not e and k==BOARD for e,_,k,_ in v.backrow_slots)

def combo_possible(v):
    counts=available_pieces(v)
    visible=visible_pieces(v)
    return (board_present(v) or counts[BOARD]>0) and all(k in visible or counts[k]>0 for k in MESSAGES)

def discard_adjustment(v,lost,kept):
    """Protect the *last* available copy of a necessary piece.

    Extra F copies and dead messages are cheap discard costs.
    """
    if not any(c.code in PIECES for c in lost):return 0
    if not combo_possible(v):return -200*sum(c.code in PIECES for c in lost)
    remaining=Counter(dict(v.own_deck_counts))
    remaining.update(c.code for c in kept)
    visible=visible_pieces(v)
    needed=set(MESSAGES-visible)
    if not board_present(v):needed.add(BOARD)
    lost_counts=Counter(c.code for c in lost)
    cost=0
    for code in PIECES:
        n=lost_counts[code]
        if not n:continue
        # A live or already set F needs no duplicate in hand.
        if code==BOARD and board_present(v):
            cost-=120*n
        elif code in needed and remaining[code]==0:
            cost+=1600+(-120*(n-1))
        else:
            cost-=120*n
    return cost

def occupied(v):
    if v.backrow_slots:return sum(not e and 0<=slot<5 for e,slot,_,_ in v.backrow_slots)
    types=dict(v.card_types)
    return sum(not types.get(k,0)&FIELD for k in v.own_backrow)

def enemy_board_priority(v,slot,code):
    """A public F/letter is a shared removal target, even on a small row."""
    pieces=visible_pieces(v,True)
    if BOARD not in pieces or code not in pieces:return None
    if v.backrow_slots and any(e and face and k in pieces and (True,i) in v.reserved_backrow_targets
                               for e,i,k,face in v.backrow_slots):
        return -10000
    return 180+40*(len(pieces)-1)+(1 if code==BOARD else 0)

def enemy_board_progress(v):
    p=visible_pieces(v,True)
    return len(p) if BOARD in p else 0

def own_board_progress(v):
    p=visible_pieces(v)
    return len(p) if BOARD in p and combo_possible(v) else 0

def normal_defense(v,result,progress):
    """At FIN/FINA, favor actions that improve survival, not a blanket stall."""
    if progress<3 or v.opponent_turn:return
    from ai.early_rules import projected_incoming, boosted, KURIBOH, EXODIA, normal_monster
    from ai.predictive import initial, projected_battle, battle_restricted
    from ai.decks.yugi_set1 import clear_lethal
    if any(x.contributions.get("giant_germ_winning_crash",0)>0 for x in result):return
    if v.battle_available and clear_lethal(v,v.opposing):return
    incoming=projected_incoming(v)
    if not incoming and not any(m.card and m.face_up and not m.cannot_attack for m in v.opposing):
        return
    bonus=260 if progress==4 else 220
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if item.score<=-100000000:continue
        if c.action=="set_monster" and item.score>-10000 and c.card and c.card.level<=4 and c.card.code!=KURIBOH and not(v.exodia_possible and c.card.code in EXODIA):
            if not normal_monster(c.card,v) or len(v.own)>=5:continue
            slot=next(j for j in range(5) if all(m.slot!=j for m in v.own))
            f=replace(v,own=v.own+(Monster(slot,boosted(c.card,v),False,False),))
            after=projected_incoming(f)
            if after<incoming:
                result[i]=ScoredChoice(c,{"destiny_survive_next_turn":max(item.score,bonus+min(80,(incoming-after)/100))})
        elif c.action=="reposition" and c.slot is not None:
            m=next((m for m in v.own if m.slot==c.slot and m.card and m.face_up),None)
            if not m or m.cannot_change_position or m.slot in v.position_locks:continue
            f=replace(v,own=tuple(replace(x,in_attack=not m.in_attack) if x.slot==m.slot else x for x in v.own))
            after=projected_incoming(f)
            if m.in_attack and after<incoming:
                result[i]=ScoredChoice(c,{"destiny_survive_next_turn":max(item.score,bonus+min(80,(incoming-after)/100))})
            elif not m.in_attack and after>incoming and after>=v.life:
                result[i]=ScoredChoice(c,{"destiny_keep_wall":-10000})
        elif c.action=="battle_phase" and v.battle_available and item.score>0:
            state=initial(v)
            if battle_restricted(state):continue
            battle=projected_battle(state,rule_trades=True)
            if battle.enemy_life<=0 or not battle.moves:continue
            future=replace(v,own=battle.own,opposing=battle.opp,life=battle.life,opposing_life=battle.enemy_life)
            danger=projected_incoming(future)
            # Do not enter a battle line that makes surviving the next
            # turn worse; keep good attacks that actually remove threats.
            if battle.life<=0 or danger>=battle.life and incoming<v.life:
                result[i]=ScoredChoice(c,{"destiny_avoid_unsafe_battle":-10000})
            elif progress==4 and (battle.life-danger<v.life-incoming and len(battle.own)<len(v.own)):
                result[i]=ScoredChoice(c,{"destiny_preserve_defenders":min(item.score,1)})

def shared_destiny_preferences(v,result,profile=None):
    """After ordinary pilot scores, before the final common safety guard."""
    from ai.early_rules import VOLUNTARY, projected_incoming
    visible=visible_pieces(v)
    progress=own_board_progress(v)
    viable=combo_possible(v)
    has_board=board_present(v)
    has_hand_board=any(c.code==BOARD for c in v.hand)
    if not (has_board or has_hand_board or any(c.code in PIECES for c in v.hand) or visible or (profile=="kaiba_j" and viable)):
        return
    types=dict(v.card_types)
    count=occupied(v)
    r=from_view(v)
    optional=any(x.choice.action in VOLUNTARY for x in result)
    for i,item in enumerate(tuple(result)):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        reason="destiny_board_policy"
        if item.score<=-100000000:continue
        if a=="set_spell_trap" and code==BOARD:
            # One F only. Leave room for the first message.
            value=90 if viable and not has_board and count<=3 else -10000
        elif a=="set_spell_trap" and code in MESSAGES:
            value=-10000
        elif a=="set_spell_trap" and code==FAKE_TRAP and viable:
            # Unlike a set quick-play removal, Fake Trap cannot reliably
            # vacate its slot before the next Spirit Message.
            value=-10000
            reason="destiny_never_block_message_with_fake_trap"
        elif a in ("activate","chain") and code==BOARD:
            if c.origin_face_up or not optional:
                # The native mandatory EP trigger must resolve even if
                # no slot or matching card remains.
                value=1500
                reason="destiny_place_next_message"
            else:
                pending=any(not e and k==BOARD for e,_,_,k in v.chain_sources)
                threatened=c.origin_slot in v.threatened_own_backrow_slots or any(e and k in (19613556,18144506,18144507,1224927) for e,_,_,k in v.chain_sources)
                value=1250 if (viable and BOARD not in visible and not pending and not threatened
                    and count<5 and v.opponent_turn and v.end_phase and not card_activation_state(c,v)) else -10000
                reason="destiny_activate_opposing_end_phase"
        elif a in ("activate","chain") and code in MESSAGES and optional:
            # Messages enter through F, never ordinary spell activation.
            value=-10000
        elif viable and (has_board or has_hand_board):
            # One free slot after F is set or activated. With no set F
            # yet, reserve its own zone as well as the first letter.
            reserve=1 if has_board else 2
            typ=types.get(code,0)
            if a=="set_spell_trap" and not typ&FIELD and count>=5-reserve:
                value=-10000
                reason="destiny_reserve_message_zone"
            elif a=="activate" and c.origin_zone in (0,2,8) and not c.origin_face_up and (typ&PERSISTENT or code in LINGERING) and not typ&FIELD:
                new_slot=c.origin_zone in (0,2)
                # A set persistent spell doesn't use another zone, but
                # prevents that slot from becoming free. Prioritize a
                # necessary recovery/control line over a speculative one.
                if (new_slot and count>=5-reserve) or (progress>=3 and count>=4 and not new_slot):
                    value=-10000
                    reason="destiny_reserve_message_zone"
                elif progress>=3 and 0<item.score<1000:
                    value=-10000
                    reason="destiny_conserve_late_backrow"
        if value is not None:result[i]=ScoredChoice(c,{reason:value})
    if viable and progress>=3 and not (r.trap_negated or r.trap_prohibited):
        normal_defense(v,result,progress)

def score_choices(v,choices,plan_intents=None):
    from ai.kaiba_blueeyes import score_choices as inherited
    return inherited(v,choices,plan_intents)

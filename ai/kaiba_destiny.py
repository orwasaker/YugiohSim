"""Destiny Board: a secondary win condition, with public/own information only."""
from collections import Counter
from dataclasses import replace
from ai.observation import Monster
from ai.decks.beatdown import ScoredChoice
from ai.floodgates import from_view, card_activation_state

BOARD=94212438
FAKE_TRAP=3027001
NEGATE_ATTACK=14315573
SHARE_PAIN=56830749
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

def shared_destiny_preferences(v,result,profile=None,plan_intents=None):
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
        elif a in ("activate","chain") and code==NEGATE_ATTACK and profile=="kaiba_j" and BOARD in visible and not card_activation_state(c,v):
            # A legal attack response both protects LP and frees the zone.
            value=1450
            reason="destiny_always_use_negate_attack"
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
        elif viable and (has_board or has_hand_board or profile=="kaiba_j"):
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
                elif typ&0x40000 and profile=="kaiba_j" and progress>=2 and count>=3 and item.score<1000:
                    # Do not fill the next needed zone merely to boost a
                    # body that we will immediately have to release.
                    value=-10000
                    reason="destiny_avoid_new_late_equipment"
        if value is not None:result[i]=ScoredChoice(c,{reason:value})
    if viable and progress>=3 and not (r.trap_negated or r.trap_prohibited):
        normal_defense(v,result,progress)
    if viable and (has_board or has_hand_board):
        clear_equipped_zones(v,result,plan_intents)

def final_zone_reservation(v,result):
    """Keep Servant out of a live Destiny Board strategy; free the last
    letter's zone with a legal, non-suicidal Ring activation."""
    if not combo_possible(v):
        return
    from ai.kaiba_blueeyes import RINGS, RING, ring_target_rank
    from ai.consequences import unsafe_materials
    from ai.early_rules import removable
    types=dict(v.card_types)
    available=board_present(v) or any(h.code==BOARD for h in v.hand)
    blocked=own_board_progress(v)==4 and occupied(v)>=5
    def safe_ring(m,code,enemy):
        if not m.card or not m.face_up or not removable(m):return False
        if code not in (RING,511000825):
            if not enemy or not v.opponent_turn or m.card.attack>v.opposing_life:return False
            damage=dict(v.original_attacks).get(m.card.code,m.card.attack)
        else:
            damage=m.card.attack
        return damage<v.life and not unsafe_materials(v,() if enemy else (m.slot,), (m.slot,) if enemy else ())
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if code==16762927 and c.action in ("activate","chain","set_spell_trap"):
            result[i]=ScoredChoice(c,{"destiny_no_servant_until_combo_lost":-1000000000})
            continue
        if not available:continue
        if blocked and code in RINGS and c.action in ("activate","chain") and c.origin_zone==8 and not card_activation_state(c,v):
            if any(safe_ring(m,code,enemy) for enemy,row in ((True,v.opposing),(False,v.own)) for m in row):
                result[i]=ScoredChoice(c,{"destiny_clear_final_zone_with_ring":max(item.score,1750)})
                continue
        if blocked and v.effect_code in RINGS and c.target_zone==4 and c.action in ("effect_target","select_toggle","select_card"):
            m=next((m for m in (v.opposing if c.opposing_target else v.own) if m.slot==c.slot),None)
            if m and safe_ring(m,v.effect_code,c.opposing_target):
                result[i]=ScoredChoice(c,{"destiny_ring_clearance_target":max(item.score,1500+int(c.opposing_target)*100+m.card.attack/100)})
            continue
        if code in PIECES or types.get(code,0)&FIELD:
            continue
        if c.action=="set_spell_trap" or (c.action=="activate" and not c.origin_face_up
                and c.origin_zone in (0,2,8) and (types.get(code,0)&PERSISTENT or code in LINGERING or code==97077563)):
            if item.score>=1800 and c.action=="activate":
                continue
            result[i]=ScoredChoice(c,{"destiny_reserve_all_remaining_letters":-1000000000})

def equipped_zone_count(v,slots):
    """Only our equipment leaves our own S/T row."""
    slots=set(slots)
    return sum(not source and not target and slot in slots
               for source,target,slot,code in v.equip_links)

def needs_equip_clearance(v):
    if not combo_possible(v):return False
    progress=own_board_progress(v)
    # Start freeing persistent slots before the last letter is blocked;
    # if F is still in hand, leave room for F and its first message.
    return (board_present(v) or any(c.code==BOARD for c in v.hand)) and (
        occupied(v)>=4 or progress>=3) and equipped_zone_count(v,(m.slot for m in v.own))>0

def _released_view(v,own_slots,enemy_slots=()):
    from ai.consequences import pendant_damage
    own,enemy=set(own_slots),set(enemy_slots)
    return replace(v,own=tuple(m for m in v.own if m.slot not in own),
                   opposing=tuple(m for m in v.opposing if m.slot not in enemy),
                   life=v.life-pendant_damage(v,own,enemy),
                   stolen_slots=tuple(i for i in v.stolen_slots if i not in own),
                   equipped_control_slots=tuple(i for i in v.equipped_control_slots if i not in own),
                   equip_links=tuple(link for link in v.equip_links
                                     if link[2] not in (enemy if link[1] else own)))

def clearance_tribute_groups(v,card,defensive=False):
    """Native-legal tribute groups that clear equipment and keep us alive."""
    from itertools import combinations
    from ai.early_rules import (boosted, normal_monster, is_flip, projected_incoming,
        material_cost, invitation_tribute_allowed, INVITATION_CODE, temporary_tribute, EXODIA)
    from ai.ritual_policy import relinquished_tribute_allowed
    if not needs_equip_clearance(v) or v.extra_tribute_slots or not card or not normal_monster(card,v) or card.level<=4:
        return ()
    if not defensive and is_flip(card,v):return ()
    summoned=boosted(card,v)
    n=2 if card.level>=7 else 1
    choices=[]
    for group in combinations(v.own,n):
        slots=tuple(m.slot for m in group)
        freed=equipped_zone_count(v,slots)
        if not freed:continue
        if card.code==INVITATION_CODE and any(not invitation_tribute_allowed(m) for m in group):continue
        if any(m.card and v.exodia_possible and m.card.code in EXODIA for m in group):continue
        if any(not relinquished_tribute_allowed(m,summoned,v.opposing,v.life,
                    temporary_tribute(v,m),defensive) for m in group):continue
        future=_released_view(v,slots)
        if future.life<=0:continue
        slot=next(i for i in range(5) if all(m.slot!=i for m in future.own))
        future=replace(future,own=future.own+(Monster(slot,summoned,not defensive,not defensive),))
        incoming=projected_incoming(future)
        if incoming>=future.life:continue
        # More open zones first; favor a useful replacement and keep LP.
        rank=freed*120+max(summoned.attack if not defensive else summoned.defense,0)/100-sum(material_cost(m,v) for m in group)/5-incoming/100
        choices.append((rank,slots))
    return tuple(sorted(choices,reverse=True))

def clearance_share_rank(v,body):
    """Share the Pain frees our equipment even when the enemy chooses
    their least valuable monster. Never assume a particular enemy release."""
    from ai.early_rules import projected_incoming, material_cost, temporary_tribute, EXODIA
    if (not needs_equip_clearance(v) or body is None or not v.opposing
            or body.card and v.exodia_possible and body.card.code in EXODIA
            or body.card and body.card.code==64631466 and not temporary_tribute(v,body)):
        return -10000
    freed=equipped_zone_count(v,(body.slot,))
    if not freed:return -10000
    worst=0
    for target in v.opposing:
        future=_released_view(v,(body.slot,),(target.slot,))
        if future.life<=0:return -10000
        incoming=projected_incoming(future)
        if incoming>=future.life:return -10000
        worst=max(worst,incoming)
    return 700+min(150,freed*60)-material_cost(body,v)/5-worst/100

def clear_equipped_zones(v,result,plan_intents=None):
    if v.opponent_turn or not needs_equip_clearance(v):return
    from ai.predictive import initial, projected_battle
    from ai.floodgates import card_activation_state
    battle=projected_battle(initial(v),rule_trades=True) if v.battle_available else None
    if battle and battle.enemy_life<=0 and battle.life>0:return
    # Prefer taking good attacks before releasing the equipped attackers.
    delay=bool(battle and battle.moves and battle.life>=v.life and
               (battle.enemy_life<v.opposing_life or len(battle.opp)<len(v.opposing)))
    candidates=[]
    for i,item in enumerate(tuple(result)):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if item.score<=-100000000:continue
        if c.action in ("normal_summon","set_monster") and c.card and c.card.level>4:
            groups=clearance_tribute_groups(v,c.card,c.action=="set_monster")
            if groups:
                rank,slots=groups[0]
                candidates.append((i,850+rank/10,slots))
        elif c.action=="activate" and code==SHARE_PAIN and not card_activation_state(c,v):
            rank=max((clearance_share_rank(v,m) for m in v.own),default=-10000)
            if rank>0:candidates.append((i,rank,None))
        elif v.effect_code==SHARE_PAIN and c.action in ("tribute","effect_target","select_toggle","select_card") and not c.opposing_target and c.target_zone==4:
            m=next((m for m in v.own if m.slot==c.slot),None)
            rank=clearance_share_rank(v,m)
            if rank>0:result[i]=ScoredChoice(c,{"destiny_release_equipped_share":max(rank,1200)})
    if not candidates:return
    if delay and any(x.choice.action=="battle_phase" for x in result):
        # The next MP2 decision will re-evaluate the exact surviving board.
        for i,item in enumerate(result):
            if item.choice.action=="battle_phase" and item.score>-10000:
                result[i]=ScoredChoice(item.choice,{"destiny_attack_before_zone_clearance":max(item.score,930)})
        return
    for i,rank,slots in candidates:
        item=result[i]
        if item.score>1000:continue
        result[i]=ScoredChoice(item.choice,{"destiny_clear_equipped_zone":rank})
        if slots is not None and plan_intents is not None:
            plan_intents[item.choice.index]={"role":"tribute","slots":slots,"enemy_slots":()}

def score_choices(v,choices,plan_intents=None):
    from ai.kaiba_blueeyes import score_choices as inherited
    return inherited(v,choices,plan_intents)

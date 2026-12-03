"""Position Control pilot and shared early-era card tactics.

Use only own information and the public opposing board. Native legality
and target lists remain authoritative.
"""
from dataclasses import replace
from ai.observation import Monster
from ai.early_rules import (VOLUNTARY, boosted, beats, normal_monster, is_flip,
    KURIBOH, EXODIA, enemy_threat, material_cost, discard_cost, battle_out,
    spell_ready, projected_incoming, temporary_tribute, removable, DANGEROUS,
    offensive_control)
from ai.early_defense import pending_removed
from ai.floodgates import from_view, card_activation_state
from ai.predictive import (initial, projected_battle, battle_restricted,
    battle_reward, combat_value, EQUIPS)
from ai.consequences import unsafe_materials

BLOCK_ATTACK=25880422
SHARE_PAIN=56830749
DOOMED=79759861
MAIDEN=51275027
FAKE_TRAP=3027001
MEGAMORPH=22046459
TARGETS={"effect_target","select_toggle","select_card","equip_target"}

def defense_only(card,v):
    """Known zero-ATK walls, not effect attackers such as future Mikanko."""
    if card is None:return False
    if card.code==MAIDEN:return True
    typ=dict(v.card_types).get(card.code,0)
    return bool(typ&1 and typ&0x10 and not typ&0x20 and
                dict(v.original_attacks).get(card.code,card.attack)==0)

def attack_preparations(v):
    """Current attack row plus each cheap legal Normal Summon option."""
    row=tuple(replace(m,face_up=True,in_attack=True) if m.card and not m.cannot_attack
              and not m.cannot_change_position and m.slot not in v.position_locks
              and not defense_only(m.card,v) and (m.face_up or not is_flip(m.card,v))
              and not (m.face_up and m.in_attack) else m for m in v.own)
    state=initial(replace(v,own=row))
    yield state
    if v.normal_available and len(row)<5:
        slot=next(i for i in range(5) if all(m.slot!=i for m in row))
        for card in set(v.hand):
            if (normal_monster(card,v) and card.level<=4 and not is_flip(card,v)
                and card.code!=KURIBOH and not defense_only(card,v)
                and not (v.exodia_possible and card.code in EXODIA)):
                yield replace(state,own=row+(Monster(slot,boosted(card,v),True,True),),normal=False)

def block_target_rank(v,target):
    if (v.opponent_turn or not v.battle_available or v.main_phase_2 or
        not target or not target.card or not target.face_up or not target.in_attack
        or target.effect_target_restricted or target.battle_protection
        or pending_removed(v,target)):
        return -10000
    if target.card.attack<=1000:return -10000
    if target.card.attack<=1500 and target.card.code in (26202165,78010363,95178994):return -10000
    # Only the strongest publicly known opponent monster warrants
    # spending the spell. Unknown sets do not reveal their ATK.
    if any(m.face_up and m.card and m.card.attack>target.card.attack for m in v.opposing):return -10000
    if battle_restricted(initial(v)):return -10000
    # Block Attack changes position now; it does not prevent next-turn
    # manual position changes. Don't pretend that it is lasting defense.
    turned=replace(target,in_attack=False)
    if target.card.defense>=target.card.attack:return -10000
    value=-10000
    # Develop the attacker first, then reconsider the spell.
    for state in (initial(v),):
        if not any(a.card and a.face_up and a.in_attack and not a.cannot_attack
                   and a.card.attack<=target.card.attack and beats(a.card.attack,turned,a.slot)
                   for a in state.own):continue
        if any(a.card and a.face_up and a.in_attack and not a.cannot_attack and beats(a.card.attack,target,a.slot)
               for a in state.own):continue
        before=projected_battle(state,rule_trades=True)
        after=projected_battle(replace(state,opp=tuple(turned if m.slot==target.slot else m for m in state.opp)),rule_trades=True)
        if after.life<=0 or any(m.slot==target.slot for m in after.opp):continue
        if before.enemy_life<=0:continue
        if after.enemy_life<=0:return 1080
        # Do not open a sound defensive position merely to remove one
        # attacker. Compare the public counterattack after both lines.
        from ai.predictive import battle_rollout, ready_slots
        def reply(outcome):
            enemies=tuple(replace(m,in_attack=True) if not m.cannot_change_position else m
                          for m in outcome.opp if m.card and m.face_up)
            defenders=tuple(m for m in outcome.own if not temporary_tribute(v,m))
            return battle_rollout(enemies,defenders,outcome.enemy_life,outcome.life,ready_slots(enemies))
        old_reply,new_reply=reply(before),reply(after)
        if new_reply.enemy_life<old_reply.enemy_life or len(new_reply.opp)<len(old_reply.opp):
            continue
        # A monster that was already switched to ATK this turn may
        # have been a perfectly good DEF wall. Do not spend Block
        # Attack on an exchange that exposes that wall to the second
        # attacker. Keep a safe defensive alternative in the comparison.
        remaining=tuple(m for m in after.opp if m.card and m.face_up and not m.cannot_attack
                        and (m.in_attack or not m.cannot_change_position))
        used={slot for slot,enemy_slot in after.moves if enemy_slot==target.slot}
        if any(m.slot in used and m.card and m.in_attack and not m.battle_protection
               and any(e.card.attack>=m.card.attack and e.card.attack<=m.card.defense
                       and e.slot not in m.protected_against for e in remaining)
               and not any(e.card.attack>m.card.defense for e in remaining)
               for m in after.own):
            continue
        if battle_reward(after,v.life,v.opposing_life)>battle_reward(before,v.life,v.opposing_life)+.5:
            value=max(value,740+target.card.attack/100)
    return value

def share_material_rank(v,body):
    """Worst plausible opponent release, not a selectable enemy target."""
    if body is None or unsafe_materials(v,(body.slot,)):return -10000
    if v.exodia_possible and body.card and body.card.code in EXODIA:return -10000
    cost=material_cost(body,v)
    borrowed=temporary_tribute(v,body)
    preserve_germ=bool(body.card and body.card.code==95178994 and not borrowed and
                       dict(v.own_deck_counts).get(95178994,0)>=2 and not body.disabled
                       and not from_view(v).monster_negated)
    if not v.opposing:return -cost
    # Unknown opponent sets may be released instead of a visible boss.
    # No hidden identity or assumed tribute preference is used.
    remaining=tuple(m for m in v.own if m.slot!=body.slot)
    baseline=projected_incoming(v)
    permanent=replace(v,own=remaining,stolen_slots=tuple(i for i in v.stolen_slots if i!=body.slot),
                      equip_links=tuple(link for link in v.equip_links if link[1] or link[2]!=body.slot))
    values=[]
    for target in v.opposing:
        if unsafe_materials(v,(body.slot,),(target.slot,)):return -10000
        future=replace(permanent,opposing=tuple(m for m in v.opposing if m.slot!=target.slot),
                       equip_links=tuple(link for link in permanent.equip_links if not link[1] or link[2]!=target.slot))
        incoming=projected_incoming(future)
        if incoming>=v.life and baseline<v.life:return -10000
        emergency=baseline>=v.life>incoming
        if emergency:
            values.append(1050+min(30,(baseline-incoming)/100))
            continue
        if preserve_germ:
            values.append(-10000)
            continue
        if borrowed:
            # Convert expiring control into a second permanent removal.
            values.append(780 if target.card and target.face_up else 700)
            continue
        # A permanent own monster is a real cost. In particular, never
        # trade a strong attacker against the opponent's expendable set.
        if not target.face_up or not target.card:
            values.append(-10000)
            continue
        danger=target.card.code in DANGEROUS and not target.disabled and not from_view(v).monster_negated
        if battle_out(v,target) and not danger:
            values.append(-10000)
            continue
        gain=combat_value(target)-combat_value(body)
        if body.card and body.card.code in (26202165,78010363) and not from_view(v).monster_negated:gain+=1.2
        if body.card and (body.cannot_attack or body.card.code==MAIDEN):gain+=.8
        if danger:gain+=1.0
        if gain<.5:
            values.append(-10000)
            continue
        values.append(590+gain*45-max(0,cost)*.5)
    return min(values,default=-10000)

def share_value(v):
    if v.opponent_turn or not v.own or not v.opposing:return -10000
    before=projected_battle(initial(v),rule_trades=True) if v.battle_available else None
    if before and before.enemy_life<=0:return -10000
    return max((share_material_rank(v,m) for m in v.own),default=-10000)

def doomed_target_rank(v,target):
    if target is None or not removable(target) or pending_removed(v,target) or unsafe_materials(v,enemy_slots=(target.slot,)):
        return -10000
    before=projected_battle(initial(v),rule_trades=True) if v.battle_available else None
    future=replace(v,opposing=tuple(m for m in v.opposing if m.slot!=target.slot),
                   equip_links=tuple(link for link in v.equip_links if not link[1] or link[2]!=target.slot))
    if before and before.enemy_life>0 and projected_battle(initial(future),rule_trades=True).enemy_life<=0:
        return 1070
    if projected_incoming(v)>=v.life>projected_incoming(future):
        return 1020+min(35,(target.card.attack if target.card else 0)/200)
    if not target.face_up or not target.card:return -10000
    dangerous=target.card.code in DANGEROUS and not target.disabled and not from_view(v).monster_negated
    if battle_out(v,target) and not dangerous:return -10000
    if spell_ready(BLOCK_ATTACK,v) and block_target_rank(v,target)>0 and not dangerous:return -10000
    if not dangerous and v.battle_available and not battle_restricted(initial(v)):
        from ai.kaiba_equip import best_combo
        for state in attack_preparations(v):
            for m in state.own:
                if not m.card or not m.face_up or not m.in_attack or m.cannot_attack or m.effect_target_restricted:continue
                attack,group=best_combo(v,m.card,target.card.attack if target.in_attack else target.card.defense)
                if group and len(group)==1 and beats(attack,target,m.slot):return -10000
    if before and before.enemy_life<=0:return -10000
    # Direct targeted destruction is worth a discard for a real obstacle,
    # including a high-DEF or battle-indestructible monster.
    strength=max(target.card.attack if target.in_attack else target.card.defense,
                 target.card.attack if not target.cannot_attack else 0)
    if strength<1500 and not dangerous and not target.battle_protection:return -10000
    return 650+strength/100+(40 if dangerous or target.battle_protection else 0)

def doomed_value(v,choice):
    if v.opponent_turn:return -10000
    # The activating Spell cannot pay its own discard cost.
    hand=list(v.hand)
    if choice.origin_zone in (0,2):
        index=choice.origin_slot
        if index is not None and 0<=index<len(hand) and hand[index].code==DOOMED:hand.pop(index)
        elif any(c.code==DOOMED for c in hand):hand.pop(next(i for i,c in enumerate(hand) if c.code==DOOMED))
    if not hand:return -10000
    rank=max((doomed_target_rank(v,t) for t in v.opposing),default=-10000)
    if rank<=0:return rank
    cost=min(discard_cost((i,),replace(v,hand=tuple(hand))) for i in range(len(hand)))
    if cost>=1500 and rank<1000:return -10000
    return rank-min(100,max(0,cost)/3)

def maiden_set_rank(v,ranked):
    if not v.opposing:return -10000
    # No routine set while already dominating the field. If it is the
    # only available placement, it may absorb a hit instead of leaving
    # an open field. Its battle-destruction effect is best against a row.
    attackers=tuple(m for m in v.opposing if m.face_up and m.card and not m.cannot_attack
                    and (m.in_attack or not m.cannot_change_position) and m.card.attack>0)
    alternatives=[x.score for x in ranked if x.choice.card and x.choice.card.code!=MAIDEN
                  and x.choice.action in ("normal_summon","set_monster") and x.score>0]
    if from_view(v).monster_negated:
        return 15 if not v.own and not alternatives else -10000
    if len(attackers)>=2 and not offensive_control(v):
        strongest=max(m.card.attack for m in attackers)
        own=max((m.card.attack for m in v.own if m.card and m.face_up and m.in_attack and not m.cannot_attack),default=0)
        if strongest>own:return 225 if not v.own else 175
    if not alternatives and not offensive_control(v):return 55
    return -10000

def shared_position_preferences(v,result):
    """Run after generic scores/plan bonuses, before final safety veto."""
    from ai.decks.beatdown import ScoredChoice
    optional=any(x.choice.action in VOLUNTARY for x in result)
    snapshot=tuple(result)
    for i,item in enumerate(snapshot):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        reason="position_control"
        if item.score<=-100000000:continue
        if a in ("activate","chain") and code==FAKE_TRAP:
            if not card_activation_state(c,v):value=1400
            reason="fake_trap_use_when_legal"
        elif a=="set_spell_trap" and code==FAKE_TRAP:
            if not from_view(v).trap_negated and not from_view(v).trap_prohibited:
                value=max(item.score,45)
            reason="fake_trap_available"
        elif a in ("activate","chain") and code in (BLOCK_ATTACK,SHARE_PAIN,DOOMED) and optional:
            if card_activation_state(c,v):value=-10000
            elif code==BLOCK_ATTACK:value=max((block_target_rank(v,m) for m in v.opposing),default=-10000)
            elif code==SHARE_PAIN:value=share_value(v)
            else:value=doomed_value(v,c)
        elif a in TARGETS and c.target_zone==4 and v.effect_code in (BLOCK_ATTACK,DOOMED):
            m=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=block_target_rank(v,m) if v.effect_code==BLOCK_ATTACK else doomed_target_rank(v,m)
        elif a=="tribute" and not c.opposing_target and v.effect_code==SHARE_PAIN:
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m:
                value=share_material_rank(v,m) if not v.opponent_turn else -material_cost(m,v)
                if value<=-10000 and not unsafe_materials(v,(m.slot,)):
                    # A required prompt can change after activation; still
                    # pick the least expensive safe native candidate.
                    value=-20000-min(10000,max(-100,material_cost(m,v)))
                if unsafe_materials(v,(m.slot,)):value=-10000000
        elif a=="set_monster" and code==MAIDEN:
            value=maiden_set_rank(v,snapshot)
            reason="maiden_defensive_set"
        elif defense_only(c.card,v) and a in ("normal_summon","summon_attack","summon_set_attack","attack"):
            value=-10000000
            reason="zero_attack_defense_only"
        elif a=="reposition" and defense_only(c.card,v):
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m:
                value=220 if m.face_up and m.in_attack else -10000000
                reason="zero_attack_defense_only"
        elif a in TARGETS and c.target_zone==4 and not c.opposing_target and v.effect_code in EQUIPS and defense_only(c.card,v):
            value=-10000000
            reason="do_not_equip_zero_attack_wall"
        elif a=="activate" and code in EQUIPS and code!=MEGAMORPH and optional:
            eligible=tuple(m for m in v.own if m.face_up and m.card and not m.effect_target_restricted)
            if eligible and all(defense_only(m.card,v) for m in eligible):
                value=-10000
                reason="do_not_equip_zero_attack_wall"
        if value is not None:result[i]=ScoredChoice(c,{reason:value})

def score_choices(v,choices,plan_intents=None):
    # Shared position rules are applied centrally after this inherited
    # pilot's scoring. Avoid duplicating the new policy in both passes.
    # Inherit the actual fusion/Blue-Eyes rules, not gensaku's special
    # Crush setup bonus (that deck's policy is applied separately).
    from ai.kaiba_fusion import score_choices as base
    return base(v,choices,plan_intents)

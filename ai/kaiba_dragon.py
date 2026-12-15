"""Immediate tactical policies for Dragon and shared card-specific decisions."""
from dataclasses import replace
from ai.early_rules import (beats, battle_out, boosted, enemy_threat, is_flip,
    material_cost, normal_monster, removable, target_stat, tribute_groups,
    hand_card_value, MORPHING_JAR, VOLUNTARY, KURIBOH, EXODIA)
from ai.floodgates import from_view, card_activation_state
from ai.decks.beatdown import ScoredChoice
from ai.observation import Monster
from ai.predictive import EQUIPS, initial, projected_battle, equip_transition
from ai.kaiba_blueeyes import (SNATCH, MEGA, INVITATION, SOUL, REBIRTH, RINGS,
    COUNTERS, NEGATE, NOBLEMAN, DUSTER, STORM, snatch_rank, activation_value,
    mega_rank, revival_rank, soul_options, negate_worth)

BARRELS={81480460,81480461}
BLUE=89631139
PREVENT_RAT=549481
FAITH=31560081
MASK=28933734
RECOVERY={FAITH,MASK}
EXTERMINATION=17449108
MESMERIC=48642904
TARGET_ACTIONS={"effect_target","select_toggle","select_card","equip_target","grave_target"}

def barrel_target(v,m):
    if not removable(m):
        return -10000
    if not m.face_up or not m.card:
        return 400
    stat=max(m.card.attack,target_stat(m) or 0)
    # First remove a monster the other attackers cannot deal with.
    hard=not battle_out(v,m,include_hand=False)
    return 550+stat/10+200*hard+80*(m.card.level>4)+60*m.battle_protection

def equip_rank(v,m,code):
    if not m or not m.card or not m.face_up or m.effect_target_restricted:
        return -10000
    if code==MEGA:
        return mega_rank(m,v,False)
    if m.cannot_attack or not m.in_attack:
        return -10000
    if m.slot in v.stolen_slots:
        return -10000
    from ai.predictive import DYNAMIC_EQUIPS, equip_context_allowed
    state=initial(v)
    if not equip_context_allowed(state,code,m):
        return -10000
    old=m.card.attack
    # In a target prompt the newly activated equip is already on the
    # field. For an activation probe account for its future placement.
    child=equip_transition(state,code,m,already_in_back=v.effect_code==code or any(
        c.code==code for c in v.ready_set_spells))
    new=next(x.card.attack for x in child.own if x.slot==m.slot)
    if v.battle_available and all(t.card for t in v.opposing):
        state=initial(v)
        before=projected_battle(state,rule_trades=True)
        after=projected_battle(child,rule_trades=True)
        if before.enemy_life<=0 or after.life<=0:
            return -10000
        if after.enemy_life<=0:
            return 1060
        if (len(after.opp)<len(before.opp) or len(after.own)>len(before.own)
                or after.enemy_life+1000<=before.enemy_life) and after.life>=before.life:
            return 650+(before.enemy_life-after.enemy_life)/100
    if any(t.card and not beats(old,t,m.slot) and beats(new,t,m.slot) for t in v.opposing):
        return 680+new/100
    # Improve a genuine defensive matchup, not just an already safe attacker.
    if old<enemy_threat(v)<new:
        return 550+new/100
    return -10000

def recovery_rank(v,c):
    code=c.code
    if code in REBIRTH:
        pool=v.own_grave+v.opposing_grave
        if len(v.own)<5 and any(revival_rank(h,v,code)>0 for h in pool):
            return 1200
    if code==SNATCH:
        rank=max((snatch_rank(m,v) for m in v.opposing),default=-10000)
        if rank>0:return 1200+rank/100
    if code==SOUL and soul_options(v):
        return 1120
    if code in RINGS and any(m.card and m.face_up and m.card.attack>1900 and m.card.attack<v.life for m in v.opposing):
        return 1150
    if code in (DUSTER,STORM):
        from ai.backrow_removal import critical_sweep_value
        value=critical_sweep_value(code,v)
        if value is not None and value>0:return 1160+min(15,value/100)
        if value is None and len(v.opposing_backrow)>=2:return 1110+len(v.opposing_backrow)
    if code in EQUIPS:
        rank=max((equip_rank(v,m,code) for m in v.own),default=-10000)
        if rank>0:return 1090+rank/100
    if code==4031928 and v.opposing and len(v.own)<5:
        return 1150
    if code==NEGATE and enemy_threat(v)>max((m.card.attack for m in v.own if m.card and m.face_up),default=0):
        return 1100
    return 100+min(200,hand_card_value(c,v))

def shared_dragon_preferences(v,result,profile=None):
    """Card semantics also apply to other decks, not a forced dragon combo."""
    from ai.kaiba_blueeyes import counter_worth
    voluntary=any(i.choice.action in VOLUNTARY for i in result)
    optional=voluntary and not v.opponent_turn
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        if item.score<=-100000000:
            continue
        if a=="activate" and code in BARRELS and optional:
            if from_view(v).monster_negated or card_activation_state(c,v):
                value=-10000
            elif any(barrel_target(v,m)>0 for m in v.opposing):
                # Native legal availability controls once-per-turn usage.
                value=100000
        elif a in TARGET_ACTIONS and v.effect_code in BARRELS and c.target_zone==4:
            m=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=barrel_target(v,m) if m else -10000
        elif a=="activate" and code==SNATCH and optional:
            value=-10000 if card_activation_state(c,v) else max((snatch_rank(m,v) for m in v.opposing),default=-10000)
        elif a in TARGET_ACTIONS and v.effect_code==SNATCH and c.target_zone==4:
            m=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=snatch_rank(m,v)
        elif a=="activate" and code in EQUIPS and code!=MEGA and optional:
            value=-10000 if card_activation_state(c,v) else max((equip_rank(v,m,code) for m in v.own),default=-10000)
        elif a in TARGET_ACTIONS and v.effect_code in EQUIPS and v.effect_code!=MEGA and c.target_zone==4:
            m=next((m for m in v.own if m.slot==c.slot),None) if not c.opposing_target else None
            value=equip_rank(v,m,v.effect_code)
        elif a=="reposition" and code in RECOVERY:
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m and not m.face_up:
                typ=2 if code==FAITH else 4
                pool=[h for h in v.own_grave if dict(v.card_types).get(h.code,0)&typ]
                value=820 if pool and not m.disabled and not from_view(v).monster_negated else -10000
        elif a in ("activate","chain") and code in RECOVERY and not voluntary:
            value=1000
        elif a in TARGET_ACTIONS and v.effect_code in RECOVERY and c.card and not c.opposing_target and c.target_zone==16:
            value=recovery_rank(v,c.card)
        elif a=="set_monster" and code==MORPHING_JAR and c.card:
            # Even an unwanted reset is better than an empty field under
            # pressure when no superior blocker/offensive out is available.
            if not v.own and enemy_threat(v)>0:
                value=max(item.score,85+c.card.defense/100)
        elif a in TARGET_ACTIONS and v.effect_code==INVITATION and c.target_zone==4:
            m=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=(1000+m.card.attack/100 if m and m.face_up and m.card and not m.cannot_attack else
                   10 if m and m.face_up else -10000)
        if value is not None:
            result[i]=ScoredChoice(c,{"shared_dragon_card_rule":value})

    # On the duel's opening turn there is no immediate battle. A sturdy
    # set wall is preferred over exposing an ordinary attacker.
    if v.turn==1 and not v.battle_available and not v.own and not v.opponent_turn:
        for i,item in enumerate(result):
            c=item.choice
            if c.action=="set_monster" and c.card and c.card.code==PREVENT_RAT:
                result[i]=ScoredChoice(c,{"opening_defensive_wall":max(270,item.score)})

def score_choices(v,choices,plan_intents=None):
    from ai.kaiba_blueeyes import score_choices as inherited
    from ai.decks.yugi_set1 import free_slot
    result=inherited(v,choices,plan_intents)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        if a=="normal_summon" and code in BARRELS and c.card and not from_view(v).monster_negated:
            # Consider immediate removal even if the boss cannot beat the
            # opposing monster by ATK. Never stockpile tribute fodder.
            targets=[m for m in v.opposing if removable(m) and not battle_out(v,m,include_hand=False)]
            if targets:
                from itertools import combinations
                groups=[g for g in combinations(v.own,2) if all(
                    m.slot in v.stolen_slots or not m.card or m.card.attack<c.card.attack for m in g)
                    and sum(m.card.attack for m in g if m.card and m.face_up and m.in_attack and m.slot not in v.stolen_slots)<c.card.attack]
                if groups:
                    group=min(groups,key=lambda g:sum(material_cost(m,v) for m in g))
                    # Respect existing attack-before-tribute lines.
                    if not any(m.slot in v.stolen_slots for m in group) and item.score<1050:
                        value=max(item.score,275+max(barrel_target(v,m) for m in targets)/100)
                        if plan_intents is not None:
                            plan_intents[c.index]={"role":"tribute","slots":tuple(m.slot for m in group),"enemy_slots":()}
        elif a=="set_monster" and code in RECOVERY:
            typ=2 if code==FAITH else 4
            pool=[h for h in v.own_grave if dict(v.card_types).get(h.code,0)&typ]
            if pool and not from_view(v).monster_negated:
                value=max(item.score,145+max(recovery_rank(v,h) for h in pool)/100)
        elif a=="set_monster" and code==PREVENT_RAT and not v.own and not v.battle_available:
            value=max(item.score,270)
        elif a=="activate" and code==EXTERMINATION:
            sets=any(enemy and not face for enemy,_,_,face in v.backrow_slots) if v.backrow_slots else None in v.opposing_backrow
            value=765 if sets and not card_activation_state(c,v) else -10000
        elif a in TARGET_ACTIONS and v.effect_code==EXTERMINATION and c.target_zone in (8,256):
            value=1000 if c.opposing_target else -10000
        if value is not None:
            result[i]=ScoredChoice(c,{"dragon_tactical_policy":value})
    shared_dragon_preferences(v,result,profile="kaiba_dragon")
    return result

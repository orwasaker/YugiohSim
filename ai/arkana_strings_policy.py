"""Shared policies for Cannon Soldier, Call of the Haunted and Spell recovery."""
from ai.floodgates import from_view, card_activation_state
from ai.predictive import initial, projected_battle, battle_restricted
from ai.early_rules import material_cost

CANNON=11384280
CALL=97077563
FAITH=31560081

def material_rank(v,m):
    if m is None or m.card is None:return -100000
    temporary=m.slot in v.stolen_slots and m.slot not in v.equipped_control_slots
    # Preserve the outlet until the final shot; a temporary Cannon itself
    # should also be retained until all other required shots are fired.
    return (10000 if temporary else 0)-(20000 if m.card.code==CANNON and v.opposing_life>500 else 0)-material_cost(m,v)

def value(c,v):
    a=c.action
    code=c.card.code if c.card else c.source_code
    limits=from_view(v)
    if v.effect_code==CANNON and a in ("tribute","select_card","select_toggle","effect_target") and c.target_zone==4:
        return material_rank(v,next((m for m in v.own if m.slot==c.slot and not c.opposing_target),None))
    if a=="activate" and code==CANNON:
        if v.opponent_turn or limits.monster_negated or card_activation_state(c,v):return -10000
        bodies=[m for m in v.own if m.card]
        if not bodies:return -10000
        if 500*len(bodies)>=v.opposing_life:return 25000
        temporary=[m for m in bodies if m.slot in v.stolen_slots and m.slot not in v.equipped_control_slots and m.card.code!=CANNON]
        if temporary and (v.main_phase_2 or not v.battle_available and not v.battle_active):return 90
        return -10000
    if a=="set_spell_trap" and code==CALL:
        return -10000 if limits.trap_negated or limits.trap_prohibited else 45
    if a in ("activate","chain") and code==CALL:
        if card_activation_state(c,v) or len(v.own)>=5:return -10000
        types=dict(v.card_types)
        pool=[h for h in v.own_grave if types.get(h.code,0)&1 and not types.get(h.code,0)&(0x80|0x40|0x2000000)]
        if not pool:return -10000
        best=max(h.attack for h in pool)
        if v.opponent_turn:
            # A fresh body cannot redirect an attack already aimed at a
            # different monster; a direct attack can be replayed.
            if v.battle_damage_resolved or v.damage_step:return -10000
            threat=max((m.card.attack for m in v.opposing if m.face_up and m.in_attack and m.card),default=0)
            if v.incoming_attacker_slot is not None and v.incoming_target_slot is None:
                return 130 if threat>=v.life or best>=threat else 35
            if not v.own and threat:return 70 if best>=threat else -20
            if v.end_phase and best>=1500:return 65
            return -25
        if not v.opposing and v.battle_available and best+sum(m.card.attack for m in v.own if m.card and m.in_attack and not m.cannot_attack)>=v.opposing_life:return 12000
        return 65+best/100 if best>=1500 else -25
    if v.effect_code==CALL and a in ("grave_target","select_card","select_toggle","effect_target") and c.card and c.target_zone==16:
        return -10000 if c.opposing_target else 100+c.card.attack/10
    return None

def recovery_rank(v,card):
    code=card.code
    own=sum(m.card.attack for m in v.own if m.card and m.in_attack)
    enemy=max((m.card.attack for m in v.opposing if m.card and m.face_up and m.in_attack),default=0)
    copies=sum(h.code==code for h in v.hand)
    score=130
    if code==12580477: # Raigeki
        score=185+15*len(v.opposing) if v.opposing else 155
    elif code==53129443: # Dark Hole
        score=190 if len(v.opposing)>len(v.own) and enemy>own else 95 if v.own else 145
    elif code in (4031928,45986603):
        score=200 if v.opposing and len(v.own)<5 else 150
    elif code in (83764718,83764719,70828912):
        types=dict(v.card_types)
        pool=v.own_grave if code==70828912 else v.own_grave+v.opposing_grave
        best=max((h.attack for h in pool if types.get(h.code,0)&1),default=0)
        score=150+best/40 if len(v.own)<5 else 130
        if code==70828912:score-=15 if v.life>800 else 100
    elif code==72302403:
        score=190 if enemy>own and v.life<3000 else 145
    elif code in (55144522,79571449):
        score=220
    return score-25*copies

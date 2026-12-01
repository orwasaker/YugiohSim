"""Shared destruction-vs-negation policy, using only public board information.

Do not spend a removal effect solely on an already activated one-shot
Spell/Trap. A persistent card may need to remain on the field to resolve.
The native engine still decides legal targeting and actual resolution.
"""
from collections import Counter
from ai.card_strength import base_strength
from ai.observation import Card
from ai.floodgates import BACKROW_GATES, gate_removal_value, from_view

SINGLE_DESTRUCTION={5318639,60082869,37576645,17449108} # MST, Dust, Twister, Nobleman of Extermination
FACEUP_ONLY={37576645}
SET_ONLY={17449108}
MASS_DESTRUCTION={19613556,18144506,18144507,1224927}
# Continuous, Equip, Field and Pendulum cards require their field presence.
PERSISTENT_TYPE=0x20000|0x40000|0x80000|0x1000000
# Swords is a Normal Spell that remains on the field. Its current attack
# restriction ends when it leaves, though its initial reveal still resolves.
PERSISTENT_NORMAL={72302403}
SZONE=8
FZONE=256

def persistent(code,types):
    return code in BACKROW_GATES or code in PERSISTENT_NORMAL or bool(types.get(code,0)&PERSISTENT_TYPE)

def spent_chain_card(code,opposing,slot,v):
    """True only for a public one-shot Spell/Trap already on the chain."""
    if code is None or persistent(code,dict(v.card_types)):return False
    if not dict(v.card_types).get(code,0)&6:return False
    if v.chain_sources:
        return any(enemy==opposing and zone in (SZONE,FZONE) and index==slot and source==code
                   for enemy,zone,index,source in v.chain_sources)
    # Backward compatibility for observations lacking exact slot telemetry.
    return (v.chain_code==code and v.chain_is_own!=opposing and
            v.chain_origin_zone in (0,SZONE,FZONE))

def records(v):
    if v.backrow_slots:return v.backrow_slots
    # Old logs/tests without positions still provide identity and face state.
    own=Counter(v.own_face_up_backrow)
    result=[]
    for slot,code in enumerate(v.own_backrow):
        face=own[code]>0
        if face:own[code]-=1
        result.append((False,slot,code,face))
    result.extend((True,slot,code,code is not None) for slot,code in enumerate(v.opposing_backrow))
    return tuple(result)

def worthwhile_opposing_backrow(v):
    return sum(enemy and not (face and spent_chain_card(code,True,slot,v))
               for enemy,slot,code,face in records(v))

def target_value(removal,opposing,slot,code,face,v):
    if removal in SET_ONLY and face:return -10000
    if removal in FACEUP_ONLY and not face:return -10000
    if face and spent_chain_card(code,opposing,slot,v):return -10000
    if face and code is not None and code in BACKROW_GATES:
        value=gate_removal_value(code,v,removal,opposing)
        if value is not None:return value if value>0 else -10000
    if face and opposing and code in (45986603,70828912):
        # A live Snatch returns our monster; Premature destroys the revived
        # monster. Prioritize a real board swing over marginal lock removal.
        links=[(enemy,idx) for source,enemy,idx,ec in v.equip_links if source and ec==code]
        if links:
            bodies=[m for enemy,idx in links for m in (v.opposing if enemy else v.own) if m.slot==idx and m.card]
            if bodies:return 95+min(35,max(m.card.attack for m in bodies)/100)
        return 80
    if not opposing:
        # Own cards are not ordinary removal targets. An obstructing gate
        # can be an exception, evaluated above.
        return -10000
    if not face:return 40
    if code is None:return 35
    if code==72302403 and v.battle_available and any(m.in_attack and m.card and not m.cannot_attack for m in v.own):
        return 90
    types=dict(v.card_types)
    # Removing a control/revival equip or a live permanent can have real
    # effect; a random set remains worth more than a disabled permanent.
    if code in (v.disabled_floodgates or ()):return 10
    return 40+base_strength(Card(code,0,0,0),types)*.35 if persistent(code,types) else 25

def removal_activation_value(choice,v):
    code=choice.card.code if choice.card else choice.source_code
    if choice.action not in ("activate","chain"):return None
    if code not in SINGLE_DESTRUCTION|MASS_DESTRUCTION:return None
    if code in MASS_DESTRUCTION:
        # Preserve the shared two-card wipe priority for actual useful
        # targets, not already-used one-shot cards.
        if worthwhile_opposing_backrow(v)==0:return -10000
        return None
    values=[]
    for enemy,slot,target,face in records(v):
        # Never destroy the removal card itself.
        if not enemy and choice.origin_zone in (SZONE,FZONE) and choice.origin_slot==slot:continue
        values.append(target_value(code,enemy,slot,target,face,v))
    best=max(values,default=-10000)
    if best<=0:return -10000
    # A legitimate target exists. This score is not a negation bonus.
    return best

def removal_target_value(choice,v):
    if choice.action not in ("effect_target","select_toggle") or choice.target_zone not in (SZONE,FZONE):
        return None
    if v.effect_code not in SINGLE_DESTRUCTION:return None
    code=choice.card.code if choice.card else None
    face=next((face for enemy,slot,_,face in records(v)
               if enemy==choice.opposing_target and slot==choice.slot),None)
    if face is None:
        face=code is not None and (choice.opposing_target or code in v.own_face_up_backrow)
    return target_value(v.effect_code,choice.opposing_target,choice.slot,code,face,v)

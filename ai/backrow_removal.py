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

SNATCH=45986603
PREMATURE=70828912
HEAVY_STORM=19613556
DUSTERS={18144506,18144507}

def critical_sweep_value(code,v,choice=None):
    """Value the actual public board swing of destroying live equipment.

    None means use the ordinary sweep heuristic. Costs include our own
    backrow and our own control/revival equips, not just card counts.
    """
    if code not in DUSTERS|{HEAVY_STORM}:
        return None
    r=from_view(v)
    if r.spell_negated or r.spell_prohibited:
        return None
    from ai.predictive import EQUIPS
    own_cost=0
    benefit=0
    critical=False
    row=records(v)
    for enemy,slot,k,face in row:
        if enemy:
            if not (face and spent_chain_card(k,True,slot,v)):
                benefit+=1
        elif code==HEAVY_STORM:
            if choice is not None and choice.origin_zone in (SZONE,FZONE) and choice.origin_slot==slot:
                continue
            if choice is None and k==code and not face:
                continue
            own_cost+=1.2
    for source_enemy,target_enemy,slot,k in v.equip_links:
        m=next((m for m in (v.opposing if target_enemy else v.own) if m.slot==slot),None)
        if not m or not m.card:
            continue
        atk=m.card.attack
        # Removing an enemy Snatch controlling our monster is a two-body
        # swing. Premature Burial's destruction also removes its target.
        if source_enemy and target_enemy and k in (SNATCH,PREMATURE):
            critical=True
            benefit+=(4.5 if k==SNATCH and len(v.own)<5 else 2.8)+min(3,atk/1000)
        elif not source_enemy and not target_enemy and k in (SNATCH,PREMATURE) and code==HEAVY_STORM:
            own_cost+=(4.5 if k==SNATCH else 2.8)+min(3,atk/1000)
        elif k in EQUIPS or k in (68540058,68540059):
            if k==22046459:
                # The equip can currently be a debuff. Do not treat it
                # as a positive boost unless the LP relation supports it.
                positive=(v.opposing_life<v.life) if target_enemy else (v.life<v.opposing_life)
                boost=dict(v.original_attacks).get(m.card.code,m.card.attack//2) if positive else 0
            else:
                boost=EQUIPS.get(k,300)
            if m.card.code==93013676 and not m.disabled and not r.monster_negated:
                boost+=500
            if source_enemy and target_enemy and boost>0:
                # Only a genuinely changed public matchup warrants
                # spending a mass-removal spell on a single ordinary equip.
                if any(a.card and a.face_up and a.in_attack and not a.cannot_attack and
                       atk>=a.card.attack>atk-boost for a in v.own if m.in_attack and not m.battle_protection):
                    benefit+=2+boost/1000
                    critical=True
            elif not target_enemy and code==HEAVY_STORM:
                own_cost+=boost/700
    if not critical:
        return None
    # Prefer the one-sided wipe when both spells can resolve. If the
    # collateral damage is greater than the gain, retain Heavy Storm.
    if code==HEAVY_STORM and own_cost and not r.spell_delayed and any(c.code in DUSTERS for c in v.hand):
        return -10000
    if benefit<=own_cost+0.5:
        return -10000
    return 1020+min(160,(benefit-own_cost)*15)

def removal_activation_value(choice,v):
    code=choice.card.code if choice.card else choice.source_code
    if choice.action not in ("activate","chain"):return None
    if code not in SINGLE_DESTRUCTION|MASS_DESTRUCTION:return None
    if code in MASS_DESTRUCTION:
        critical=critical_sweep_value(code,v,choice)
        if critical is not None:return critical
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

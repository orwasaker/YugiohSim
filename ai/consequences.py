"""Known mandatory LP consequences of voluntary field removal.

No hidden identities. Black Pendant's Graveyard effect belongs to the
equip's controller, irrespective of the equipped monster's controller.
This is a shared safety veto, not a simulator of every triggered effect.
"""
from collections import Counter

PENDANT=65169794
BACKROW_WIPES={19613556,18144506,18144507,1224927}
MONSTER_WIPES={12580477,69162969,44095762,53129443,53582587,38411870,34124316}
RINGS={511000824,511000825,83555666}
MONSTER_REMOVALS={54652250,7089711,93920745,74131780,79759861,19230407,4178474,45141844,16226786,84290642,66788016,12580477,*RINGS}
# Effects replacing a trip to the GY with banishment.
GY_REPLACEMENTS={30241314,81674782}

def grave_burn_enabled(v):
    from ai.floodgates import from_view
    r=from_view(v)
    own=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    opp=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    # Keep a conservative guard when a replacement is itself destroyed
    # by the proposed action. No blanket Spell-negation exception:
    # Black Pendant's triggered effect activates in the Graveyard.
    return True

def pendant_damage(v,own_slots=(),enemy_slots=(),*,all_backrow=False,enemy_backrow=False,backrow_targets=()):
    if not grave_burn_enabled(v):return 0
    own,enemy=set(own_slots),set(enemy_slots)
    # Links identify monsters; backrow records count individual physical
    # cards, including a face-up Pendant without a current link.
    linked=sum(src and code==PENDANT and slot in (enemy if target else own)
               for src,target,slot,code in v.equip_links)
    records=v.backrow_slots
    if all_backrow or enemy_backrow:
        count=sum(e and face and code==PENDANT for e,_,code,face in records) if records else v.opposing_backrow.count(PENDANT)
        return 500*max(count,sum(src and code==PENDANT for src,_,_,code in v.equip_links))
    if backrow_targets:
        targets=set(backrow_targets)
        direct=sum(e and (e,slot) in targets and face and code==PENDANT for e,slot,code,face in records)
        if not records:
            direct=sum(e and 0<=slot<len(v.opposing_backrow) and v.opposing_backrow[slot]==PENDANT for e,slot in targets)
        # Combined removal can hit the same physical equip by both paths.
        return 500*max(linked,direct)
    return 500*linked

def unsafe_materials(v,own_slots=(),enemy_slots=()):
    return pendant_damage(v,own_slots,enemy_slots)>=v.life

def wipe_damage(code,v):
    if code in BACKROW_WIPES:
        return pendant_damage(v,enemy_backrow=True)
    if code not in MONSTER_WIPES:return 0
    own=tuple(m.slot for m in v.own if not m.effect_protection and (
         code in (53129443,53582587,34124316) or code==38411870 and m.face_up))
    enemy=tuple(m.slot for m in v.opposing if not m.effect_protection and (
         code in (12580477,53129443,53582587,34124316) or code in (69162969,38411870) and m.face_up
         or code==44095762 and m.face_up and m.in_attack))
    return pendant_damage(v,own,enemy)

def target_is_unsafe(v,choice):
    code=v.effect_code or choice.source_code
    if choice.target_zone in (8,256):
        from ai.backrow_removal import SINGLE_DESTRUCTION
        return (code in SINGLE_DESTRUCTION and choice.opposing_target and choice.card is not None
                and choice.card.code==PENDANT and v.life<=500)
    if choice.target_zone!=4 or choice.slot is None:return False
    if code not in MONSTER_REMOVALS and v.selection_hint not in (502,505,507):return False
    return unsafe_materials(v,() if choice.opposing_target else (choice.slot,),
                            (choice.slot,) if choice.opposing_target else ())

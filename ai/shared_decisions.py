"""Final policy-independent preferences over native legal choices.

Reorder equivalent targets or defensive sets without granting them new
strategic priority over other actions. The native engine remains authoritative.
"""
from dataclasses import replace
from ai.early_rules import (BUG, HANE_HANE, TWO_PRONGED, boosted, beats, is_flip,
                            enemy_threat, EXODIA, KURIBOH, normal_monster, RAIGEKI,
                            conserve_raigeki_mp2, doomed_pronged_slots, doomed_pronged_targets)
from ai.floodgates import card_activation_state

# Explicit single-monster destruction/bounce effects. No generic equip,
# tribute, search, or attack-target selection is affected.
SINGLE_REMOVAL = frozenset({
    BUG, HANE_HANE, TWO_PRONGED, 81480460, 81480461, 74131780,
    79759861, 19230407, 83555666, 4178474, 45141844, 16226786,
    84290642,
})
# Native HINTMSG_DESTROY / HINTMSG_RTOHAND / HINTMSG_TODECK.
# This also covers new cards not yet represented in SINGLE_REMOVAL.
REMOVAL_HINTS = frozenset({502,505,507})


def _with_score(item, score, reason):
    delta = score-item.score
    if not delta:
        return item
    return replace(item,contributions={**item.contributions,
        reason:item.contributions.get(reason,0)+delta})


def _reorder(result, indices, key, reason):
    """Keep the original score multiset; change only who receives it."""
    scores=sorted((result[i].score for i in indices),reverse=True)
    order=sorted(indices,key=lambda i:key(result[i]),reverse=True)
    for i,score in zip(order,scores):
        result[i]=_with_score(result[i],score,reason)
    # When scores were exactly tied, make the policy ordering explicit
    # instead of allowing a physical slot number to decide.
    for left,right in zip(order,order[1:]):
        if result[left].score<=result[right].score:
            result[right]=_with_score(result[right],result[left].score-0.0001,reason)


def _identical_target_key(m,v):
    # The observed Monster includes current ATK/DEF, face/position,
    # disabled state and restrictions. Also compare public equip effects.
    equips=tuple(sorted((enemy,code) for enemy,target_enemy,slot,code in v.equip_links
                        if target_enemy and slot==m.slot))
    reserved=m.slot in v.reserved_removal_slots+v.pronged_reserved_enemy
    return (replace(m,slot=0),equips,reserved)


def _prefer_unspent_targets(v,result):
    if not v.opponent_turn or not v.opposing_attacked_slots:
        return
    if v.effect_code not in SINGLE_REMOVAL and v.selection_hint not in REMOVAL_HINTS:
        return
    used=set(v.opposing_attacked_slots)
    row={m.slot:m for m in v.opposing}
    groups={}
    for i,item in enumerate(result):
        c=item.choice
        if c.action not in ("effect_target","select_toggle") or c.target_zone!=4 or not c.opposing_target:
            continue
        m=row.get(c.slot)
        if not m or not m.face_up or m.card is None or m.effect_target_restricted:
            continue
        groups.setdefault(_identical_target_key(m,v),[]).append(i)
    for indices in groups.values():
        if len(indices)<2 or not any(result[i].choice.slot in used for i in indices) or all(result[i].choice.slot in used for i in indices):
            continue
        _reorder(result,indices,lambda item:(item.choice.slot not in used,item.score),
                 "prefer_identical_unspent_attacker")


def _ordinary(c,v):
    # Normal monsters have no effect to preserve. Keep specialist FLIP,
    # hand-trap and alternate-win-condition policy rankings untouched.
    return (c is not None and c.level<=4 and normal_monster(c,v) and not is_flip(c,v)
            and c.code!=KURIBOH and not(v.exodia_possible and c.code in EXODIA)
            and bool(dict(v.card_types).get(c.code,0x11)&0x10))


def _defensive_sets(v,result):
    threat=enemy_threat(v)
    if threat<=0:
        return
    # If an actual legal offensive option can defeat any visible enemy,
    # do not substitute a purely defensive card-preservation heuristic.
    enemies=tuple(m for m in v.opposing if m.face_up and m.card)
    if any(m.card and not m.cannot_attack and (m.in_attack or not m.cannot_change_position
            and m.slot not in v.position_locks and not is_flip(m.card,v))
            and any(beats((m.card if m.face_up else boosted(m.card,v)).attack,t,m.slot) for t in enemies)
            for m in v.own):
        return
    if any(item.choice.action=="normal_summon" and item.choice.card and item.score>0
           and not is_flip(item.choice.card,v) and not(v.exodia_possible and item.choice.card.code in EXODIA)
           and any(beats(boosted(item.choice.card,v).attack,t) for t in enemies)
           for item in result):
        return
    indices=[i for i,item in enumerate(result) if item.choice.action=="set_monster"
             and _ordinary(item.choice.card,v) and item.score>-1000]
    if len(indices)<2:
        return
    def key(item):
        c=boosted(item.choice.card,v)
        if c.defense>c.attack:
            # Defensive monsters have real value as walls even before
            # considering future offensive utility.
            return (1,c.defense,-c.attack,item.score)
        # No defensive candidate: spend the least useful attacker first.
        return (0,-c.attack,-c.defense,item.score)
    _reorder(result,indices,key,"defensive_set_preserve_stronger_monsters")


def _limit_pronged_sets(v,result):
    count=sum(code==TWO_PRONGED and not face and not enemy
              for enemy,slot,code,face in v.backrow_slots) if v.backrow_slots else v.own_backrow.count(TWO_PRONGED)
    # Set one proactively even on an empty field; further copies need
    # enough separate bodies to pay for each activation.
    capacity=max(1,len(v.own)//2)
    if count<capacity:
        return
    for i,item in enumerate(result):
        if item.choice.action=="set_spell_trap" and item.choice.card and item.choice.card.code==TWO_PRONGED:
            result[i]=_with_score(item,min(item.score,-10000),"retain_redundant_two_pronged")


def _chain_doomed_materials(v,result):
    # All pilots may exploit the free exchange, but never override a
    # floodgate or the native repeated-activation guard.
    targets=doomed_pronged_targets(v)
    slots=set(doomed_pronged_slots(v))
    if not targets:
        return
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action=="chain" and code==TWO_PRONGED and not card_activation_state(c,v) and item.score>-100000000:
            result[i]=_with_score(item,max(item.score,1100),"consume_doomed_monsters")
        elif v.effect_code==TWO_PRONGED:
            if c.action=="effect_group" and set(c.slots)<=slots and len(c.slots)==2:
                result[i]=_with_score(item,max(item.score,100000),"consume_doomed_materials")
            elif c.action in ("effect_target","select_toggle") and c.target_zone==4:
                if not c.opposing_target and c.slot in slots:
                    result[i]=_with_score(item,max(item.score,100000),"consume_doomed_materials")


def _save_raigeki(v,result):
    if not v.main_phase_2 or len(v.opposing)!=1:
        return
    save=conserve_raigeki_mp2(v)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action=="activate" and code==RAIGEKI:
            if save:
                result[i]=_with_score(item,min(item.score,-10000),"save_raigeki_for_main1")
            elif not card_activation_state(c,v) and item.score>-100000000:
                result[i]=_with_score(item,max(item.score,850),"raigeki_prevents_known_lethal")


def apply_shared_preferences(v,ranked):
    result=list(ranked)
    _save_raigeki(v,result)
    _chain_doomed_materials(v,result)
    _prefer_unspent_targets(v,result)
    _defensive_sets(v,result)
    _limit_pronged_sets(v,result)
    return result

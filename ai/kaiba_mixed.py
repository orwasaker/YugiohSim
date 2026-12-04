"""Shared native tactics for Barrel Dragon and The Fiend Megacyber.

Prioritize repeatable free removal and conditional free development over
stale predictive plans. Native legal choices remain authoritative.
"""
from ai.decks.beatdown import ScoredChoice
from ai.floodgates import card_activation_state, from_view
from ai.consequences import unsafe_materials

BARRELS=frozenset((81480460,81480461))
MEGACYBER=66362965
CYBER_JAR=34124316
TARGETS={"effect_target","select_toggle","select_card","equip_target"}

def barrel_target_rank(v,target):
    """Most troublesome public opponent monster, including DEF walls.
    Never use a hidden card identity or knowingly lethal removal cost.
    """
    from ai.early_rules import battle_out, DANGEROUS
    if target is None or target.effect_target_restricted or target.effect_protection:
        return -10000000
    if unsafe_materials(v,enemy_slots=(target.slot,)):
        return -10000000
    if not target.face_up or target.card is None:
        # A set monster may conceal a dangerous FLIP effect, but no
        # unrevealed identity or actual DEF is assumed.
        return 400
    c=target.card
    stat=c.attack if target.in_attack else c.defense
    battle_blocker=not battle_out(v,target,include_hand=False)
    dangerous=c.code in DANGEROUS and not target.disabled and not from_view(v).monster_negated
    return (500+stat/10+max(0,c.attack)/100+
            (600 if battle_blocker else 0)+(250 if dangerous else 0)
            -(300 if target.slot in v.reserved_removal_slots else 0))

def _code(choice):
    return choice.card.code if choice.card else choice.source_code

def apply_mixed_monster_preferences(v,result):
    """Last shared scoring pass, before the existing safety veto."""
    # Resolve the actual native target prompt even when a plan supplied
    # a large bonus for a different target.
    if v.effect_code in BARRELS:
        for i,item in enumerate(tuple(result)):
            c=item.choice
            if c.action in TARGETS and c.target_zone==4:
                target=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
                result[i]=ScoredChoice(c,{"barrel_most_problematic_target":barrel_target_rank(v,target)})
    if v.opponent_turn or v.battle_active or not result:
        return
    # Native ignition choices only occur in a main phase. Prefer MP1
    # immediately, even over previously computed winning battle lines.
    # A dragon first summoned in MP2 can still use its otherwise unused
    # effect; there is no benefit in throwing away that opportunity.
    barrel_indices=[]
    safe_target=any(barrel_target_rank(v,m)>-10000000 for m in v.opposing)
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if c.action!="activate" or _code(c) not in BARRELS or c.origin_zone!=4 or item.score<=-100000000:
            continue
        source=next((m for m in v.own if m.slot==c.origin_slot and m.card
                     and m.card.code in BARRELS and m.face_up and not m.disabled),None)
        if source is None or from_view(v).monster_negated or not safe_target or card_activation_state(c,v):
            result[i]=ScoredChoice(c,{"barrel_no_effective_safe_target":-10000})
        else:
            barrel_indices.append(i)
    free_indices=[i for i,item in enumerate(result)
                  if item.choice.action=="special_summon" and _code(item.choice)==MEGACYBER
                  and item.score>-100000000 and len(v.opposing)>=len(v.own)+2]
    free_prioritized=False
    if free_indices:
        for i,item in enumerate(tuple(result)):
            if item.choice.action in ("normal_summon","set_monster") and _code(item.choice)==MEGACYBER:
                result[i]=ScoredChoice(item.choice,{"megacyber_no_tribute_when_free":-10000000})
        best=max(result,key=lambda x:x.score).choice
        imminent_reset=(best.action=="reposition" and _code(best)==CYBER_JAR and
                        any(m.slot==best.slot and not m.face_up and not m.disabled for m in v.own)
                        and not from_view(v).monster_negated)
        if not imminent_reset:
            free_prioritized=True
            high=max(0,max(item.score for item in result))+1000
            for i in free_indices:
                result[i]=ScoredChoice(result[i].choice,{"megacyber_free_before_board_changes":high})
    if barrel_indices:
        # If both are legal with exactly two extra enemy monsters, a
        # successful removal would invalidate Megacyber's free summon.
        # Summon it first in that one conflict, then fire before BP.
        preserve_free=free_prioritized and len(v.opposing)==len(v.own)+2
        high=max(0,max(item.score for item in result))+( -500 if preserve_free else 1000)
        for i in barrel_indices:
            result[i]=ScoredChoice(result[i].choice,{"barrel_activate_immediately":high})

"""Public-information ritual decisions shared by planning and native prompts."""
from collections import Counter
from ai.card_strength import base_strength
from ai.decks.beatdown import ScoredChoice

RELINQUISHED=64631466
RITUAL=41426869
SENJU=23401839
SONIC_BIRD=57617178
GERM=95178994
SEARCH_TARGET={SENJU:RELINQUISHED,SONIC_BIRD:RITUAL}


def absorption_rank(monster,original_attacks=(),original_defenses=()):
    if monster is None or monster.effect_target_restricted:
        return -10000
    if not monster.face_up or monster.card is None:
        return 45
    c=monster.card
    atk=max(0,dict(original_attacks).get(c.code,c.attack))
    defense=max(0,dict(original_defenses).get(c.code,c.defense))
    # Prefer gaining usable stats and removing a strong public threat.
    # A remembered face-down identity does not grant ATK or DEF.
    return 100+(atk+.35*defense)/50+max(0,c.attack-atk)/100


def prefer_attack(life,opposing):
    # At exactly 2500 LP, attack is still allowed. Even a face-down
    # absorbed card gives battle protection and damage reflection.
    return life>=2500 or any(m.face_up and m.card and not m.effect_target_restricted
                            for m in opposing)


def search_completion_bonus(code,v):
    from ai.floodgates import from_view
    target=SEARCH_TARGET.get(code)
    if target is None or from_view(v).monster_negated:
        return 0
    counts=Counter(c.code for c in v.hand)
    counts[RITUAL]+=sum(c.code==RITUAL for c in v.ready_set_spells)
    if not dict(v.own_deck_counts).get(target,0):
        return 0
    partner=RITUAL if target==RELINQUISHED else RELINQUISHED
    if counts[partner]<=counts[target]:
        return 0
    # Complete a missing pair now; do not reward redundant searches.
    viable=any(not m.effect_target_restricted for m in v.opposing)
    return 300 if viable else 90


def material_cost(card,hand,deck_counts,types,field=None,temporary=False):
    if temporary:
        return -60
    if card is None:
        return 25
    counts=Counter(c.code for c in hand)
    deck=dict(deck_counts)
    if field is not None:
        value=22+max(card.attack,card.defense*.8)/100
        if not field.face_up and types.get(card.code,0)&0x200000:
            value+=35
        if card.code==RELINQUISHED and field.absorbed_card>=0:
            value+=65
        if card.code in (26202165,78010363):
            value-=35 # search on being sent from field to the GY
    else:
        value=base_strength(card,types)
        if card.level>=5:
            value-=12 # a difficult-to-deploy monster can be a cheap material
        if card.code==RELINQUISHED:
            # One copy is already being summoned; preserve another only
            # when it has a spare usable ritual spell.
            value=8+35*int(counts[RITUAL]>1 and counts[RELINQUISHED]<=counts[RITUAL])
    if card.code==GERM:
        value+=55 if deck.get(GERM,0)>0 else -15
    return value


def view_material_cost(v,card,zone,slot):
    field=next((m for m in v.own if m.slot==slot),None) if zone==4 else None
    return material_cost(card,v.hand,v.own_deck_counts,dict(v.card_types),field,
                         field is not None and slot in v.stolen_slots and slot not in v.equipped_control_slots)


def apply_ritual_preferences(v,result):
    """Correct actual legal responses even if a stale plan has a large bonus."""
    from ai.floodgates import from_view
    optional=any(x.choice.action in ("end_phase","battle_phase","main_phase_2","pass_chain","no","cancel_selection") for x in result)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        reason="ritual_policy"
        if a=="normal_summon" and item.score>-10000 and code in SEARCH_TARGET:
            bonus=search_completion_bonus(code,v)
            if bonus:
                result[i]=ScoredChoice(c,{**item.contributions,"ritual_search_completion":bonus})
        elif code==RELINQUISHED and a in ("summon_attack","summon_defense"):
            value=100 if (a=="summon_attack")==prefer_attack(v.life,v.opposing) else 0
            reason="relinquished_lp_position"
        elif v.effect_code==RELINQUISHED and a in ("equip_target","effect_target","select_toggle","select_card") and c.target_zone==4:
            target=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=absorption_rank(target,v.original_attacks,v.original_defenses)
            reason="relinquished_best_absorption"
        elif optional and a in ("activate","chain") and code==RITUAL:
            if from_view(v).monster_negated or not any(not m.effect_target_restricted for m in v.opposing):
                value=-10000
                reason="no_viable_ritual_absorption"
        elif v.effect_code==RITUAL and a in ("tribute","discard","select_toggle","effect_target","select_card") and c.target_zone in (2,4) and not c.opposing_target:
            # A legal native material that matches the corrected forward
            # model may keep its continuation bonus.
            if not item.contributions.get("continue_predicted_plan"):
                value=-view_material_cost(v,c.card,c.target_zone,c.slot)
                reason="ritual_material_opportunity_cost"
        if value is not None:
            result[i]=ScoredChoice(c,{reason:value})
    return result

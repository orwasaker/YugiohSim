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
BOSS_RITUALS={76792184:30208479,94377247:49064413}

def boss_ritual_value(c,v):
    code=c.card.code if c.card else c.source_code
    if c.action!="activate" or code not in BOSS_RITUALS:return None
    from ai.floodgates import card_activation_state
    if card_activation_state(c,v):return -10000
    from itertools import combinations
    from ai.predictive import initial, material_spend, summon, projected_battle, combat_value, spend, remove
    from dataclasses import replace
    s=initial(v)
    types=dict(v.card_types)
    best=-10000
    for i,boss in enumerate(s.hand):
        if boss.code!=BOSS_RITUALS[code]:continue
        pool=[("h",j,h) for j,h in enumerate(s.hand) if j!=i and h.level>0 and types.get(h.code,0)&1]
        pool += [("f",m.slot,m.card) for m in s.own if m.card and m.card.level>0]
        for n in range(1,min(8,len(pool))+1):
            for group in combinations(pool,n):
                levels=sum(h.level for _,_,h in group)
                if levels<boss.level or any(levels-h.level>=boss.level for _,_,h in group):continue
                t=material_spend(s,group)
                if c.card in t.hand:t=spend(t,c.card)
                t=replace(t,hand=remove(t.hand,boss))
                child=summon(t,boss,True)
                if not child:continue
                if v.battle_available:
                    win=projected_battle(child,rule_trades=True)
                    if win.enemy_life<=0 and win.life>0:return 25000
                loss=sum(combat_value(m) for m in s.own if any(where=="f" and j==m.slot for where,j,_ in group))
                gain=combat_value(child.own[-1])-loss
                cost=sum(view_material_cost(v,h,2 if where=="h" else 4,j) for where,j,h in group)
                threat=max((m.card.attack for m in v.opposing if m.face_up and m.card),default=0)
                if gain>0 and boss.attack>threat:best=max(best,100+gain*10-cost*.25)
    return best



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
    # Strict ATK ordering: the original ATK becomes Relinquished's ATK.
    # Current threat and DEF only break ties; DEF never beats higher ATK.
    return 100+atk/10+min(99999,max(0,c.attack))/10000000+min(99999,defense)/100000000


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
        elif optional and a=="activate" and code in BOSS_RITUALS:
            value=boss_ritual_value(c,v)
            reason="boss_ritual_development"
        elif optional and a in ("activate","chain") and code==RITUAL:
            if from_view(v).monster_negated or not any(not m.effect_target_restricted for m in v.opposing):
                value=-10000
                reason="no_viable_ritual_absorption"
        elif v.effect_code in {RITUAL,*BOSS_RITUALS} and a in ("tribute","discard","select_toggle","effect_target","select_card") and c.target_zone in (2,4) and not c.opposing_target:
            # A legal native material that matches the corrected forward
            # model may keep its continuation bonus.
            if not item.contributions.get("continue_predicted_plan"):
                value=-view_material_cost(v,c.card,c.target_zone,c.slot)
                reason="ritual_material_opportunity_cost"
        if value is not None:
            result[i]=ScoredChoice(c,{reason:value})
    return result


def relinquished_tribute_allowed(monster,summoned,opposing,life,temporary=False,defensive=False):
    """Preserve our Relinquished. Only a genuinely stronger answer to an
    otherwise unaffordable battle-damage exchange permits a normal tribute."""
    if monster.card is None or monster.card.code!=RELINQUISHED or temporary:
        return True
    if summoned is None or defensive or summoned.code==52675689:
        return False
    if monster.absorbed_card<0 and not monster.disabled:
        # A free absorption is preferable to consuming the ritual monster.
        return False
    threats=[m.card.attack for m in opposing if m.face_up and m.in_attack and m.card
             and m.card.attack>monster.card.attack and not m.cannot_attack]
    if not threats:
        return False
    strongest=max(threats)
    return (strongest-monster.card.attack>=life and summoned.attack>strongest)


def relinquished_crashes(v,declared=False):
    """Public, survivable attack -> shield consumed -> MP2 absorption.
    Never model a second use of the once-per-turn effect."""
    from ai.predictive import (initial, battle_restricted, attack_cost, attack_step,
        after_battle, absorb_monster, possible_targets, morph_targets,
        metalmorph_slots, pendant_links, state_restrictions, battle_rollout, ready_slots)
    if v.opponent_turn or v.main_phase_2 or not (v.battle_available or v.battle_active or declared):
        return ()
    s=initial(v)
    if battle_restricted(s) or s.own_battle_protected or state_restrictions(s).monster_negated:
        return ()
    cost=0 if declared else attack_cost(s)
    if cost and s.deck<=cost:
        return ()
    ready=v.battle_ready_slots if v.battle_active else None
    available=set(ready if ready is not None else ready_slots(s.own))
    if declared and v.attacking is not None:
        available.add(v.attacking.slot)
    morphs,metal,pendants=morph_targets(s),metalmorph_slots(s),pendant_links(s)
    options=[]
    for source in s.own:
        if (not source.card or source.card.code!=RELINQUISHED or source.absorbed_card<0
                or source.disabled or not source.face_up or not source.in_attack
                or source.cannot_attack or source.slot in s.absorption_used
                or source.slot in s.temporary
                or source.slot not in available):
            continue
        if declared and (v.attacking is None or v.attacking.slot!=source.slot):
            continue
        for target in possible_targets(source,s.opp):
            if (target is None or not target.face_up or not target.in_attack or not target.card
                    or target.card.attack<=source.card.attack or target.effect_target_restricted):
                continue
            step=attack_step(s.own,s.opp,s.life,s.enemy_life,source,target,
                             morphs,s.own_battle_protected,metal,pendants)
            survivor=next((m for m in step.own if m.slot==source.slot),None)
            remaining=next((m for m in step.opp if m.slot==target.slot),None)
            if step.life<=0 or survivor is None or survivor.absorbed_card>=0 or remaining is None:
                continue
            # A normal attack can clear this blocker and preserve both
            # our LP and the shield. Other attackers can then hit directly.
            # Do not sacrifice this Battle Phase for a redundant MP2 play.
            other_ready=tuple(slot for slot in available if slot!=source.slot)
            if step.enemy_life>0:
                can_clear=False
                for other in s.own:
                    if (other.slot not in other_ready or not other.card or not other.face_up
                            or not other.in_attack or other.cannot_attack or target not in possible_targets(other,s.opp)):
                        continue
                    normal=attack_step(s.own,s.opp,s.life,s.enemy_life,other,target,
                                       morphs,s.own_battle_protected,metal,pendants)
                    if normal.life>=s.life and not any(m.slot==target.slot for m in normal.opp):
                        can_clear=True
                        break
                if can_clear:continue
            if other_ready and not declared:
                ordinary=battle_rollout(s.own,s.opp,s.life,s.enemy_life,other_ready,
                                       morphs,s.deck,cost,(s.temporary,s.types),False,metal,pendants)
                if ordinary.enemy_life<=0 and ordinary.life>=step.life:
                    continue
            child=after_battle(s,step)
            if step.enemy_life>0 and absorb_monster(child,survivor,remaining) is None:
                continue
            rank=(int(step.enemy_life<=0),absorption_rank(target,s.original_attacks,s.original_defenses),
                  -(s.life-step.life),-target.slot)
            options.append((rank,source.slot,target.slot))
    return tuple(sorted(options,reverse=True))


def apply_relinquished_combat(v,result):
    """Enforce the rule after pilot and continuation scores, before safety."""
    from itertools import combinations
    from ai.early_rules import boosted
    from ai.floodgates import from_view, card_activation_state
    owned=tuple(m for m in v.own if m.card and m.card.code==RELINQUISHED
                and not (m.slot in v.stolen_slots and m.slot not in v.equipped_control_slots))
    if not owned:return result
    # Prevent a normal summon from committing a protected ritual as its
    # only available material. Other bodies remain usable.
    for i,item in enumerate(result):
        c=item.choice
        if c.action not in ("normal_summon","set_monster") or not c.card or c.card.level<=4:
            continue
        n=2 if c.card.level>=7 else 1
        summoned=boosted(c.card,v)
        pool=tuple((False,m) for m in v.own)+tuple((True,m) for m in v.opposing if m.slot in v.extra_tribute_slots)
        groups=[g for g in combinations(pool,n)
                if sum(enemy for enemy,_ in g)<=1 and (not v.extra_tribute_slots or any(enemy for enemy,_ in g))]
        if groups and not any(all(enemy or m not in owned or relinquished_tribute_allowed(
                m,summoned,v.opposing,v.life,defensive=c.action=="set_monster") for enemy,m in g) for g in groups):
            result[i]=ScoredChoice(c,{"preserve_relinquished_from_normal_tribute":-10000000})
    if v.opponent_turn:return result
    declared=any(x.choice.action=="attack_target" for x in result)
    options=relinquished_crashes(v,declared)
    if options:
        _,source,target=options[0]
        for i,item in enumerate(result):
            c=item.choice
            match=(c.action=="battle_phase" or c.action=="attack" and c.slot==source
                   or c.action=="attack_target" and c.slot==target)
            if match:
                # A known immediate lethal line remains above this setup.
                result[i]=ScoredChoice(c,{**item.contributions,
                    "relinquished_crash_then_absorb":max(0,900-item.score)})
    if v.main_phase_2 and not from_view(v).monster_negated:
        for i,item in enumerate(result):
            c=item.choice
            code=c.card.code if c.card else c.source_code
            if (c.action=="activate" and code==RELINQUISHED and not card_activation_state(c,v)
                    and item.score>-100000000 and any(m.face_up and not m.disabled and m.absorbed_card<0
                    and m.slot not in v.relinquished_used_slots and (c.origin_slot is None or m.slot==c.origin_slot)
                    for m in owned) and any(not t.effect_target_restricted for t in v.opposing)):
                result[i]=ScoredChoice(c,{**item.contributions,
                    "relinquished_mp2_absorption":max(0,1100-item.score)})
    return result

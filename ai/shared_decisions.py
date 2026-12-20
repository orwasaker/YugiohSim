"""Final policy-independent preferences over native legal choices.

Reorder equivalent targets or defensive sets without granting them new
strategic priority over other actions. The native engine remains authoritative.
"""
from dataclasses import replace
from ai.early_rules import (BUG, HANE_HANE, TWO_PRONGED, boosted, beats, is_flip,
                            enemy_threat, EXODIA, KURIBOH, normal_monster, RAIGEKI,
                            conserve_raigeki_mp2, doomed_pronged_slots, doomed_pronged_targets)
from ai.floodgates import card_activation_state, from_view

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



def _conserve_low_value_revival(v,result,plan_intents=None):
    """Require a concrete payoff for ordinary weak bodies and face-up FLIPs.

    Apply after predictive bonuses. Preserve actual non-FLIP effects (e.g.
    Witch's search), the existing Wall policy and the strongest Reborn target.
    """
    from ai.predictive import MONSTER_REBORN
    from ai.decks.yugi_set1 import revive_rank
    from ai.early_rules import grave_monsters, WALL_OF_ILLUSION, KURIBOH
    premature=70828912
    if v.opponent_turn or v.battle_active:
        return
    if not any(x.choice.action in ("end_phase","battle_phase","main_phase_2") for x in result):
        return
    types=dict(v.card_types)
    def needs_payoff(t):
        return (t.code in (WALL_OF_ILLUSION,KURIBOH,54912977) or is_flip(t,v)
                or t.attack<1500 and not types.get(t.code,0)&0x20)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action!="activate" or code not in MONSTER_REBORN|{premature} or item.score<=0:
            continue
        if code==premature and v.life<=800:
            result[i]=_with_score(item,-10000,"avoid_lethal_revival_payment")
            continue
        pool=tuple(t for t in grave_monsters(v) if code!=premature or t in v.own_grave)
        if not pool:
            continue
        public=v.own_grave if code==premature else v.own_grave+v.opposing_grave
        if any(types.get(t.code,0)&1 and t not in pool for t in public):
            continue
        strongest=max(t.attack for t in pool)
        candidates=tuple(t for t in pool if t.attack==strongest) if code in MONSTER_REBORN else pool
        # A proposed revival must justify its actual target, not some
        # unrelated monster with a live effect in the same Graveyard.
        intent=(plan_intents or {}).get(c.index,{})
        if intent.get("role")=="revive":
            planned=tuple(t for t in candidates if t.code==intent.get("code"))
            if planned:
                candidates=planned
        paid=replace(v,life=v.life-800) if code==premature else v
        if any(not needs_payoff(t) for t in candidates):
            continue
        if max((revive_rank(t,paid,attack_only=code==premature) for t in candidates),default=-1)<=0:
            reason=("wall_revival_without_meaningful_trade" if all(t.code==WALL_OF_ILLUSION for t in candidates)
                    else "conserve_premium_revival_without_payoff")
            result[i]=_with_score(item,-10000,reason)



def _prefer_actual_premature_target(v,result):
    """Do not let a stale plan choose a weak body with no real payoff."""
    if v.effect_code!=70828912:
        return
    from ai.decks.yugi_set1 import revive_rank
    candidates=[(i,x,revive_rank(x.choice.card,v,attack_only=True))
                for i,x in enumerate(result) if x.choice.action=="grave_target" and x.choice.card]
    useful=[(i,x,rank) for i,x,rank in candidates if rank>0]
    if not useful:
        return  # Already paid: choose a native legal target, never stall.
    best=max(useful,key=lambda t:(t[2],t[1].score))
    if any(x.score>=best[1].score and rank<=0 for i,x,rank in candidates):
        result[best[0]]=_with_score(best[1],max(x.score for x in result)+1,
                                   "prefer_actual_revival_payoff")


def _complete_public_summon_lethal(v,result):
    """Ordinary DEF/FLIP preferences cannot veto an actual winning summon.

    Recompute on the current board rather than trusting a previous plan;
    require an offered native summon, known opposing monsters and legal BP.
    """
    from ai.observation import Monster
    from ai.predictive import initial, projected_battle, battle_restricted
    if (v.opponent_turn or v.battle_active or v.main_phase_2 or not v.normal_available
            or not v.battle_available or any(m.card is None for m in v.opposing)
            or len(v.own)>=5 or v.extra_tribute_slots):
        return
    if not any(x.choice.action=="battle_phase" for x in result):
        return
    state=initial(v)
    if battle_restricted(state):
        return
    before=projected_battle(state,rule_trades=True)
    if before.enemy_life<=0:
        return
    slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="normal_summon" or not c.card or not 1<=c.card.level<=4:
            continue
        if c.card.attack<=0 or not normal_monster(c.card,v):
            continue
        if "avoid_known_lethal_consequence" in item.contributions:
            continue
        future=replace(v,own=v.own+(Monster(slot,boosted(c.card,v),True,True),),
                       normal_available=False)
        after=projected_battle(initial(future),rule_trades=True)
        if after.life>0 and after.enemy_life<=0:
            result[i]=_with_score(item,max(item.score,1000000+1000),
                                  "complete_public_lethal_normal_summon")



def _complete_public_position_lethal(v,result):
    """Prefer a native legal ATK-position change that completes lethal.

    Unlike a Normal Summon, this does not require an unused Normal Summon
    or a free monster zone. Do not assume the outcome of an unresolved
    FLIP effect (particularly board resets), or invent a position change.
    """
    from ai.predictive import initial, projected_battle, battle_restricted, requires_flip_resolution
    if (v.opponent_turn or v.battle_active or v.main_phase_2 or not v.battle_available
            or any(m.card is None for m in v.opposing)):
        return
    if not any(x.choice.action=="battle_phase" for x in result):
        return
    options=[(i,x) for i,x in enumerate(result) if x.choice.action=="reposition"]
    if not options:
        return
    state=initial(v)
    if battle_restricted(state):
        return
    before=projected_battle(state,rule_trades=True)
    if before.enemy_life<=0:
        return
    types=dict(v.card_types)
    for i,item in options:
        c=item.choice
        m=next((m for m in v.own if m.slot==c.slot),None)
        if (m is None or m.card is None or m.in_attack or m.cannot_attack
                or m.cannot_change_position or m.slot in v.position_locks):
            continue
        if not m.face_up and not m.disabled and not from_view(v).monster_negated and (
                is_flip(m.card,v) or requires_flip_resolution(m.card,types)):
            continue
        if "avoid_known_lethal_consequence" in item.contributions:
            continue
        card=m.card if m.face_up else boosted(m.card,v)
        if card.attack<=0:
            continue
        future=replace(v,own=tuple(replace(n,card=card,face_up=True,in_attack=True)
                                   if n.slot==m.slot else n for n in v.own))
        after=projected_battle(initial(future),rule_trades=True)
        if after.life>0 and after.enemy_life<=0:
            result[i]=_with_score(item,max(item.score,1000000+1000),
                                  "complete_public_lethal_position_change")


def _mask_recovery_rank(v,card,base=0):
    """Value a trap for future use, not as a response in this battle.

    Retrieval gives a hand card, not a ready Trap. Public targets only
    inform prospective value; no assumption that they survive until set.
    """
    from ai.kaiba_blueeyes import RINGS, RING
    from ai.early_rules import MIRROR_FORCE, removable
    from ai.consequences import unsafe_materials
    code=card.code
    negate=14315573
    enemies=tuple(m for m in v.opposing if m.face_up and m.card)
    attackers=tuple(m for m in enemies if m.card.attack>0 and
                    (m.in_attack or not m.cannot_change_position))
    # A temporary attack lock may expire before the recovered trap is live.
    # A known effect-protected attacker is a reason to value a phase stop.
    destroyable=tuple(m for m in attackers if not m.effect_protection
                      and not unsafe_materials(v,enemy_slots=(m.slot,)))
    copies=sum(h.code==code for h in v.hand)+v.own_backrow.count(code)
    defense_reserve=any(h.code in (MIRROR_FORCE,negate,12607053) for h in v.hand) or any(
        k in (MIRROR_FORCE,negate,12607053) for k in v.own_backrow)
    score=max(65,min(165,base))
    if code==MIRROR_FORCE:
        score=205+min(45,15*len(destroyable))
        if attackers and not destroyable:
            score=105
        elif len(destroyable)<len(attackers):
            score-=25
        if not defense_reserve:
            score+=12
    elif code==negate:
        score=170
        if attackers and not destroyable:
            score+=65
        elif len(destroyable)<len(attackers):
            score+=25
        if not defense_reserve:
            score+=12
    elif code in RINGS:
        safe=[]
        for m in enemies:
            if not removable(m) or unsafe_materials(v,enemy_slots=(m.slot,)):
                continue
            atk=m.card.attack
            if code not in (RING,511000825):
                if atk>v.opposing_life:
                    continue
                atk=dict(v.original_attacks).get(m.card.code,atk)
            if 0<atk<v.life:
                safe.append(atk)
        if any(atk>=v.opposing_life for atk in safe):
            score=360+min(25,max(safe)/100)
        elif safe:
            score=165+min(45,max(safe)/60)
            if defense_reserve:
                score+=12
        else:
            # Unsafe on the present board, but still a possible resource
            # after LP or targets change. Never penalize it as a dead card.
            score=110 if enemies else 155
    elif code==4206964: # Trap Hole needs a future qualifying Normal Summon.
        score=155
    elif code in (18807108,18807109):
        score=150+min(20,10*len(attackers))
    elif code==TWO_PRONGED:
        score=130 if len(v.own)>=2 and enemies else 95
    return score-25*copies


def _prefer_mask_recovery(v,result):
    if v.effect_code!=28933734:
        return
    indices=[i for i,x in enumerate(result) if x.choice.action in (
        "grave_target","select_card","select_toggle","effect_target")
        and x.choice.card is not None and not x.choice.opposing_target]
    if len(indices)<2:
        return
    for i in indices:
        item=result[i]
        result[i]=_with_score(item,_mask_recovery_rank(v,item.choice.card,item.score),
                              "mask_contextual_trap_recovery")


def _defer_equal_lp_megamorph(v,result,plan_intents=None):
    """Do not spend Megamorph before a speculative future LP payment.

    Permit the intentional combat LP-change exception if the public
    battle rollout already improves with the equip, without other spells.
    """
    if v.life!=v.opposing_life or v.opponent_turn or v.battle_active:
        return
    from ai.predictive import initial, projected_battle, equip_transition, battle_restricted
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="activate" or (c.card.code if c.card else c.source_code)!=22046459 or item.score<=0:
            continue
        if not any(x.choice.action=="activate" and (x.choice.card.code if x.choice.card else x.choice.source_code)
                   in (70828912,17375316,44763025,87910978) for x in result):
            continue
        # Check the actual planned target when it is available; unknown
        # opposing monsters cannot establish a definite LP-change combo.
        supported=False
        if v.battle_available and not v.main_phase_2 and all(m.card and m.face_up for m in v.opposing):
            state=initial(v)
            if not battle_restricted(state):
                before=projected_battle(state,rule_trades=True)
                intent=(plan_intents or {}).get(c.index,{})
                for enemy,row in ((False,v.own),(True,v.opposing)):
                    for m in row:
                        if not m.card or not m.face_up or m.effect_target_restricted:
                            continue
                        if intent.get("role")=="equip" and (intent.get("slot")!=m.slot or bool(intent.get("opposing"))!=enemy):
                            continue
                        after=projected_battle(equip_transition(state,22046459,m,enemy),rule_trades=True)
                        if after.life>0 and (after.enemy_life<=0<before.enemy_life or
                            after.life>=before.life and (before.enemy_life-after.enemy_life>=1000
                                or len(after.opp)<len(before.opp)) and len(after.own)>=len(before.own)):
                            supported=True
                            break
                    if supported:break
        if not supported:
            result[i]=_with_score(item,-10000,"defer_megamorph_until_lp_cost_resolves")



def _prefer_uncommitted_removal(v,result):
    """At the actual target prompt avoid a monster already covered by
    another uncontested chain link. Preserve an immediate Ring win and
    never replace a legal required target with a cancellation."""
    from ai.chain_defense import RINGS, MONSTER_REMOVALS, pending_links, destroys
    from ai.early_rules import removable
    if v.effect_code not in RINGS|MONSTER_REMOVALS|{TWO_PRONGED}:
        return
    covered=set()
    for code,targets in pending_links(v):
        covered.update(destroys(v,code,targets))
    covered.update(v.pronged_reserved_enemy)
    if not covered:
        return
    candidates=[]
    for i,item in enumerate(result):
        c=item.choice
        if c.action not in ("effect_target","select_toggle","select_card","equip_target") or c.target_zone!=4 or not c.opposing_target:
            continue
        m=next((m for m in v.opposing if m.slot==c.slot),None)
        if m is None or item.score<=-10000:
            continue
        if v.effect_code in RINGS and (not m.card or m.card.attack>=v.life):
            continue
        if v.effect_code in RINGS and item.score>=20000:
            return  # Immediate safe lethal has priority.
        if v.effect_code not in (7089711,93920745) and not removable(m):
            continue
        candidates.append((i,m))
    fresh=[i for i,m in candidates if m.slot not in covered and result[i].score>0]
    if not fresh:
        return
    ceiling=max(result[i].score for i in fresh)-.01
    for i,m in candidates:
        if m.slot in covered:
            result[i]=_with_score(result[i],min(result[i].score,ceiling),
                                  "prefer_uncommitted_monster_removal")


def _prefer_viable_attacker_to_speculative_set(v,result):
    """A strong ordinary attacker already in hand is preferable to a
    set whose apparent battle payoff depends on additional resources.
    Keep opening, weak-body, genuine defense and FLIP rules intact."""
    if (v.opponent_turn or v.turn==1 or v.battle_active or v.main_phase_2
            or not v.normal_available or not v.battle_available):
        return
    from ai.early_rules import projected_incoming, boosted
    if projected_incoming(v)>=v.life:
        return
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if c.action!="normal_summon" or not c.card or item.score<=0 or not 1<=c.card.level<=4:
            continue
        if not _ordinary(c.card,v) or (v.exodia_possible and c.card.code in EXODIA):
            continue
        card=boosted(c.card,v)
        if card.attack<1500 or card.attack<=card.defense or card.attack<=enemy_threat(v):
            continue
        if v.opposing and not any(m.card and beats(card.attack,m) for m in v.opposing):
            continue
        sets=[x for x in result if x.choice.action=="set_monster" and x.choice.card
              and x.choice.card.code==c.card.code and "prepare_superior_battle" in x.contributions
              and 0<x.score<1000000]
        if sets:
            score=max(x.score for x in sets)+1
            if score>item.score:
                result[i]=_with_score(item,score,"prefer_viable_attacker_to_speculative_set")



def _validate_immediate_battle_prediction(v,result):
    """The Battle Phase itself has no pending preparation steps. Reject
    a stale lethal bonus if the present public board cannot execute it."""
    from ai.predictive import initial, projected_battle, battle_choice_values
    options=[(i,x) for i,x in enumerate(result) if x.choice.action=="battle_phase"
             and "predicted_lethal" in x.contributions and x.score>0]
    if not options or v.opponent_turn or v.battle_active:
        return
    state=initial(v)
    after=projected_battle(state,rule_trades=True)
    if after.life>0 and after.enemy_life<=0 and after.moves:
        return
    values=battle_choice_values(v,tuple(x.choice for _,x in options),rule_trades=True)
    for i,item in options:
        result[i]=_with_score(item,values.get(item.choice.index,-.5),
                              "reject_unexecutable_battle_lethal")


def _verified_control_lethal(v,result,plan_intents=None):
    """Restore a verified one-step Snatch Steal win after specialist
    scoring. Model existing equips changing controller/zone correctly.
    The actual target prompt must agree with the activation choice."""
    from ai.predictive import initial, projected_battle, battle_restricted
    from ai.kaiba_blueeyes import snatch_rank
    if (v.opponent_turn or v.battle_active or v.main_phase_2 or not v.battle_available
            or len(v.own)>=5 or any(m.card is None for m in v.opposing)):
        return
    snatch=45986603
    activations=[i for i,x in enumerate(result) if x.choice.action=="activate"
                 and (x.choice.card.code if x.choice.card else x.choice.source_code)==snatch
                 and x.score>0 and not card_activation_state(x.choice,v)]
    target_prompt=v.effect_code==snatch
    if not activations and not target_prompt:
        return
    state=initial(v)
    if battle_restricted(state) or projected_battle(state,rule_trades=True).enemy_life<=0:
        return
    slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
    winners={}
    for m in v.opposing:
        if not m.card or not m.face_up or m.effect_target_restricted or snatch_rank(m,v)<=0:
            continue
        links=tuple((source,False,slot,code) if enemy and target_slot==m.slot
                    else (source,enemy,target_slot,code)
                    for source,enemy,target_slot,code in v.equip_links)
        future=replace(v,own=v.own+(replace(m,slot=slot,protected_against=()),),
                       opposing=tuple(n for n in v.opposing if n!=m),
                       equip_links=links+((False,False,slot,snatch),),
                       equipped_control_slots=v.equipped_control_slots+(slot,))
        after=projected_battle(initial(future),rule_trades=True)
        if after.life>0 and after.enemy_life<=0:
            winners[m.slot]=(after.life,-after.enemy_life,m.card.attack)
    if not winners:
        return
    if target_prompt:
        legal=[i for i,x in enumerate(result) if x.choice.action in ("effect_target","select_toggle","select_card","equip_target")
               and x.choice.opposing_target and x.choice.target_zone==4
               and x.choice.slot in winners and x.score>-10000000]
        if legal:
            i=max(legal,key=lambda j:winners[result[j].choice.slot])
            result[i]=_with_score(result[i],max(x.score for x in result)+1,
                                  "verified_control_lethal_target")
        return
    best=max(winners,key=winners.get)
    for i in activations:
        item=result[i]
        result[i]=_with_score(item,max(item.score,1009500),"verified_one_step_control_lethal")
        if plan_intents is not None:
            plan_intents[item.choice.index]={"role":"control","slot":best,"opposing":True}



def _preserve_defensive_normal_monsters(v,result):
    """Match the predictive defensive-first rule, including Wall."""
    if v.opponent_turn or v.battle_active:
        return
    from ai.observation import Monster
    from ai.predictive import initial, defensive_first, defensive_attack_allowed, WALL_OF_ILLUSION, KISEITAI
    state=initial(v)
    types=dict(v.card_types)
    sets={x.choice.card.code for x in result if x.choice.action=="set_monster" and x.choice.card}
    for i,item in enumerate(result):
        c=item.choice
        if not c.card:
            continue
        if c.action=="normal_summon" and v.normal_available and c.card.code in sets:
            card=boosted(c.card,v)
            if not defensive_first(card,types) or len(v.own)>=5:
                continue
            slot=next(j for j in range(5) if all(m.slot!=j for m in v.own))
            child=replace(state,own=state.own+(Monster(slot,card,True,True),),normal=False)
        elif c.action=="reposition" and c.card.code in (WALL_OF_ILLUSION,KISEITAI):
            m=next((m for m in v.own if m.slot==c.slot and not m.in_attack),None)
            if m is None:
                continue
            slot=m.slot
            card=m.card if m.face_up else boosted(m.card,v)
            child=replace(state,own=tuple(replace(n,card=card,face_up=True,in_attack=True)
                                        if n.slot==slot else n for n in state.own))
        else:
            continue
        if not v.main_phase_2 and defensive_attack_allowed(state,child,card,slot):
            continue
        result[i]=_with_score(item,min(item.score,-10000),
                              "preserve_kiseitai_facedown_effect" if card.code==KISEITAI
                              else "preserve_wall_defensive_role" if card.code==WALL_OF_ILLUSION
                              else "preserve_high_defense_normal_monster")


def _prefer_soul_exchange_to_wasteful_placement(v,result,plan_intents=None):
    """Turn a lone opposing body into a real boss when the alternative
    is merely a weak wall or spending our premium removal on that body."""
    from ai.kaiba_blueeyes import SOUL, soul_options
    from ai.early_rules import possible_normals
    if (v.opponent_turn or v.battle_active or v.main_phase_2 or not v.normal_available
            or v.own or len(v.opposing)!=1 or not v.opposing[0].face_up
            or not v.opposing[0].card):
        return
    if not any(x.choice.action=="activate" and
               (x.choice.card.code if x.choice.card else x.choice.source_code)==SOUL
               and x.score>0 for x in result):
        return
    target=v.opposing[0]
    if any(card.attack>=1500 and beats(card.attack,target) for card,_ in possible_normals(v)):
        return
    if any(x.score>=1000000 for x in result):
        return  # Do not sacrifice a genuine winning line.
    options=soul_options(v)
    if not options:
        return
    _,victim,boss,group=options[0]
    if group or boss.level not in (5,6) or boosted(boss,v).attack<max(2000,target.card.attack):
        return
    for i,item in enumerate(result):
        c=item.choice
        if (c.action=="activate" and (c.card.code if c.card else c.source_code)==SOUL
                and item.score>0 and not card_activation_state(c,v)):
            result[i]=_with_score(item,max(item.score,840+options[0][0]),
                                  "prefer_soul_exchange_for_immediate_boss")
            if plan_intents is not None:
                plan_intents.pop(c.index,None)  # Native Soul options choose the actual victim.


def _conserve_single_target_raigeki(v,result):
    """Do not spend a mass wipe on a harmless lone body solely to poke
    for trivial damage. Preserve immediate lethal and real defensive outs."""
    from ai.decks.yugi_set1 import clear_lethal, raigeki_worth
    from ai.early_rules import projected_incoming, possible_normals, removable, DANGEROUS, FLIP_REMOVAL
    from ai.predictive import defensive_first
    from ai.observation import Monster
    if v.opponent_turn or v.battle_active or v.main_phase_2 or len(v.opposing)!=1:
        return
    if not any(x.choice.action=="activate" and
               (x.choice.card.code if x.choice.card else x.choice.source_code)==RAIGEKI
               and x.score>0 for x in result):
        return
    target=v.opposing[0]
    if not removable(target,False):
        return
    # The existing lethal helper includes a currently available summon.
    if clear_lethal(v,()) or projected_incoming(v)>=v.life:
        return
    current=sum(m.card.attack for m in v.own if m.card and m.face_up and m.in_attack
                and not m.cannot_attack and not m.cannot_direct_attack)
    extra=max((max(0,card.attack-sum(m.card.attack for m in group if m.card
               and m.face_up and m.in_attack and not m.cannot_attack))
               for card,group in possible_normals(v)
               if not defensive_first(card,dict(v.card_types))),default=0)
    # An available native defensive set can hold a lone ordinary attacker
    # without consuming Raigeki. Do not count an illegal hypothetical ATK
    # placement as the wipe's payoff.
    safe_set=False
    # Defense already established is just as relevant as a set still
    # available in hand. A successful set must not make Raigeki attractive
    # by removing the normal-placement option from the next native menu.
    if (target.face_up and target.card and target.card.code not in DANGEROUS|FLIP_REMOVAL
            and projected_incoming(v)==0):
        safe_set=any(m.card and not m.in_attack and
                     (m.card if m.face_up else boosted(m.card,v)).defense>=target.card.attack
                     for m in v.own)
    if (v.normal_available and len(v.own)<5 and target.face_up and target.card
            and target.card.code not in DANGEROUS|FLIP_REMOVAL):
        slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
        for item in result:
            c=item.choice
            if c.action!="set_monster" or not c.card or not 1<=c.card.level<=4:
                continue
            card=boosted(c.card,v)
            if not defensive_first(card,dict(v.card_types)) or card.defense<target.card.attack:
                continue
            child=replace(v,own=v.own+(Monster(slot,card,False,False),),normal_available=False)
            if projected_incoming(child)==0:
                safe_set=True
                break
    # A single unrevealed set is not proof of an urgent threat. Do not
    # exchange Raigeki for a low-damage direct attack just because the
    # unknown set has a small positive estimated removal value.
    if not target.face_up and target.card is None:
        conserve=current+extra<2500
    else:
        conserve=(current+extra<1500 and target.card is not None
                  and target.card.attack<=1500 and raigeki_worth(v)<=0)
    if safe_set and current+extra<1500:
        conserve=True
    if not conserve:
        return
    for i,item in enumerate(result):
        c=item.choice
        if c.action=="activate" and (c.card.code if c.card else c.source_code)==RAIGEKI:
            result[i]=_with_score(item,min(item.score,-10000),"save_raigeki_from_trivial_single_target")


def _prefer_ready_removal_before_boost(v,result):
    """Resolve a ready, free monster removal before buying an equip to
    overcome its only target. Re-evaluate the equip on the resulting board."""
    from ai.early_rules import flip_removable
    from ai.predictive import EQUIPS, initial, projected_battle, equip_transition
    if v.opponent_turn or v.battle_active or v.main_phase_2 or len(v.opposing)!=1 or from_view(v).monster_negated:
        return
    target=v.opposing[0]
    ready=[]
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="reposition" or not c.card or c.card.code not in (BUG,HANE_HANE) or item.score<=0:
            continue
        m=next((m for m in v.own if m.slot==c.slot and not m.face_up and not m.disabled),None)
        if m and flip_removable(c.card.code,target,v):
            ready.append(i)
    if not ready:
        return
    state=initial(v)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action!="activate" or item.score<=0:
            continue
        if code==RAIGEKI:
            # Man-Eater Bug destroys the same sole monster for no extra
            # card cost, even if its identity is not yet known. Hane-Hane
            # is a bounce, not always an equivalent permanent removal.
            bugs=[j for j in ready if result[j].choice.card.code==BUG]
            if bugs:
                result[i]=_with_score(item,min(item.score,max(result[j].score for j in bugs)-1),
                                      "resolve_free_destruction_before_raigeki")
            continue
        if code not in EQUIPS:
            continue
        # A verified immediate game-ending attack is still a valid line.
        if v.battle_available and any(
                projected_battle(equip_transition(state,code,m,enemy),rule_trades=True).enemy_life<=0
                and projected_battle(equip_transition(state,code,m,enemy),rule_trades=True).life>0
                for enemy,row in ((False,v.own),(True,v.opposing)) for m in row
                if m.card and m.face_up and not m.effect_target_restricted
                and (not enemy or code==22046459 and v.life>v.opposing_life)):
            continue
        result[i]=_with_score(item,min(item.score,max(result[j].score for j in ready)-1),
                              "resolve_free_removal_before_equip")


def _conserve_boosts_against_live_wall(v,result):
    """Already beatable live Walls do not justify an additional equip.
    The attacking body returns to hand and its equip is lost. A genuine
    game-ending battle remains a valid exception."""
    from ai.early_rules import WALL_OF_ILLUSION, battle_out
    from ai.predictive import EQUIPS, initial, projected_battle, equip_transition
    if v.opponent_turn or not v.opposing or from_view(v).monster_negated:
        return
    if not any(x.choice.action=="activate" and x.score>0 and
               (x.choice.card.code if x.choice.card else x.choice.source_code) in EQUIPS
               for x in result):
        return
    if not all(m.card and m.face_up and m.card.code==WALL_OF_ILLUSION
               and not m.disabled and battle_out(v,m,include_hand=False)
               for m in v.opposing):
        return
    state=initial(v)
    before=projected_battle(state,rule_trades=True)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action!="activate" or code not in EQUIPS or item.score<=0:
            continue
        winners=[]
        # A boost could enable lethal through another attack; never suppress
        # that case. No additional unplayed cards are assumed.
        if v.battle_available and not v.main_phase_2 and before.enemy_life>0:
            for m in v.own:
                if not m.card or not m.face_up or m.effect_target_restricted:
                    continue
                after=projected_battle(equip_transition(state,code,m),rule_trades=True)
                if after.life>0 and after.enemy_life<=0:
                    winners.append(m.slot)
            # Megamorph can also be a deliberate weakening of an enemy.
            if code==22046459 and v.life>v.opposing_life:
                for m in v.opposing:
                    if not m.effect_target_restricted:
                        after=projected_battle(equip_transition(state,code,m,True),rule_trades=True)
                        if after.life>0 and after.enemy_life<=0:
                            winners.append(m.slot)
        if not winners:
            result[i]=_with_score(item,min(item.score,-10000),"avoid_unneeded_boost_against_live_wall")


def _enforce_equip_context(v,result,plan_intents=None):
    """Final activation/target guard; a later specialist score must not
    revive a contextually invalid equip transition."""
    from ai.predictive import EQUIPS, initial, equip_context_allowed
    mega=22046459
    if not any((x.choice.action=="activate" and
                (x.choice.card.code if x.choice.card else x.choice.source_code) in EQUIPS)
               or (v.effect_code in EQUIPS and x.choice.action in
                   ("effect_target","select_toggle","select_card","equip_target"))
               for x in result):
        return
    state=initial(v)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action=="activate" and code in EQUIPS and item.score>0:
            # Equal-LP Megamorph has its own sequencing policy. Do not
            # expand the set of allowable equal-LP activations here.
            sides=((True,v.opposing),) if code==mega and v.life>v.opposing_life else ((False,v.own),)
            if code==mega and v.life==v.opposing_life:
                sides=((False,v.own),(True,v.opposing))
            allowed=[(enemy,m.slot) for enemy,row in sides for m in row
                     if equip_context_allowed(state,code,m,enemy)]
            if not allowed:
                result[i]=_with_score(item,min(item.score,-10000),"equip_position_or_timing_no_payoff")
                if plan_intents is not None:
                    plan_intents.pop(c.index,None)
            elif plan_intents is not None:
                intent=plan_intents.get(c.index,{})
                if intent.get("role")=="equip" and (bool(intent.get("opposing")),intent.get("slot")) not in allowed:
                    plan_intents.pop(c.index,None)
        elif (v.effect_code in EQUIPS and c.target_zone==4 and c.action in
              ("effect_target","select_toggle","select_card","equip_target")):
            # This is a mandatory native selection once the spell was
            # spent. Re-rank unsuitable candidates, never delete choices.
            m=next((m for m in (v.opposing if c.opposing_target else v.own) if m.slot==c.slot),None)
            if not equip_context_allowed(state,v.effect_code,m,c.opposing_target):
                result[i]=_with_score(item,min(item.score,-10000),"equip_position_or_timing_no_payoff")


def _price_known_bounce_equips(v,result):
    """Price the loss of attached cards when attacking a public live Wall."""
    from ai.early_rules import WALL_OF_ILLUSION
    from ai.predictive import possible_targets
    if v.opponent_turn or not v.battle_active or from_view(v).monster_negated:
        return
    if not v.opposing:
        return
    def live_wall(m):
        return bool(m is not None and m.face_up and m.card
                    and m.card.code==WALL_OF_ILLUSION and not m.disabled)
    for i,item in enumerate(result):
        c=item.choice
        if c.action not in ("attack","attack_target"):
            continue
        attacker=(v.attacking if c.action=="attack_target" else
                  next((m for m in v.own if m.slot==c.slot),None))
        if not attacker or not attacker.card:
            continue
        equips=[code for source,enemy,slot,code in v.equip_links
                if not source and not enemy and slot==attacker.slot]
        if not equips:
            continue
        targets=(tuple(m for m in v.opposing if m.slot==c.slot) if c.action=="attack_target"
                 else possible_targets(attacker,v.opposing))
        if c.action=="attack" and c.direct:
            continue
        if not targets or not all(live_wall(m) for m in targets):
            continue
        # Immediate lethal and high-value multi-attack sequences retain
        # priority; a modest positive battle score must pay for lost cards.
        cost=sum(100 if code in (70828912,22046459,45986603) else 70 for code in equips)
        result[i]=_with_score(item,item.score-cost,"price_equips_lost_to_known_bounce")


def _prefer_strongest_reborn(v,result):
    """Fixed Monster Reborn policy over the native legal Graveyard targets.

    Highest ATK wins across both Graveyards. Existing tactical scores only
    break equal-ATK ties. Apply after continuation bonuses so a stale plan
    cannot force a weaker sacrifice. Other revival effects are unchanged.
    """
    from ai.predictive import MONSTER_REBORN
    if v.effect_code not in MONSTER_REBORN:
        return
    indices=[i for i,item in enumerate(result)
             if item.choice.action=="grave_target" and item.choice.card is not None]
    if not indices:
        return
    _reorder(result,indices,lambda item:(item.choice.card.attack,item.score),
             "monster_reborn_highest_attack")
    # Target selection can include a cancel option. Once Reborn has been
    # chosen, select the strongest offered monster rather than abandoning
    # its target on account of an old tactical penalty.
    best=max(indices,key=lambda i:(result[i].choice.card.attack,result[i].score))
    highest=max(item.score for item in result)
    if result[best].score<=highest and any(i!=best and item.score>=result[best].score
                                          for i,item in enumerate(result)):
        result[best]=_with_score(result[best],highest+1,"monster_reborn_highest_attack")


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


def _attack_position_candidates(v,result):
    """Use only the core's legal reposition commands, not imagined flips."""
    from ai.predictive import requires_flip_resolution
    flags=dict(v.card_types)
    row={m.slot:m for m in v.own}
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="reposition" or c.opposing_target or c.slot not in row:
            continue
        m=row[c.slot]
        if (m.card is None or m.in_attack or m.cannot_change_position
                or m.slot in v.position_locks or item.score<=-100000000):
            continue
        # A face-down effect monster may have a mandatory resolution.
        # Let the card-specific pilot decide it, rather than assuming
        # that it simply becomes an attacker.
        if not m.face_up and (requires_flip_resolution(m.card,flags)
                or is_flip(m.card,v) or not flags.get(m.card.code,0x11)&0x10):
            continue
        yield i,m


def _prepare_attack_positions(v,result):
    """Compare actual public-board battle lines before committing to BP.

    A position change must add a worthwhile attack, not merely reveal a
    monster. Re-evaluate the board after each native position change.
    """
    if v.opponent_turn or v.battle_active:
        return
    candidates=list(_attack_position_candidates(v,result))
    if not candidates:
        return
    if v.main_phase_2:
        # Without another battle there is no payoff from exposing a
        # normal defender. Keep defensive position changes, FLIP effects,
        # and effect-specific decisions outside this veto. Normal monsters
        # can already be tributed or used for the supported hand/field
        # Fusion recipes while face-down; flipping is not a prerequisite.
        threat=enemy_threat(v)
        types=dict(v.card_types)
        for i,m in candidates:
            if not types.get(m.card.code,0x11)&0x10:
                continue
            card=m.card if m.face_up else boosted(m.card,v)
            # Exception: a known opponent could destroy this monster in
            # defense but not in attack. Do not prohibit a useful stance.
            defensive_benefit=card.defense<threat<card.attack
            if not defensive_benefit:
                result[i]=_with_score(result[i],min(result[i].score,-10000),
                                      "no_offensive_position_change_after_battle")
        return
    bp=[item.score for item in result if item.choice.action=="battle_phase"]
    if not v.battle_available or not bp:
        return
    from ai.predictive import initial, projected_battle, battle_restricted, outcome_value
    state=initial(v)
    if battle_restricted(state):
        return
    baseline=projected_battle(state,rule_trades=True)
    if baseline.enemy_life<=0 and all(m.card is not None for m in v.opposing):
        return  # already winning: no unnecessary additional exposure
    base_value=outcome_value(state,baseline)
    gains=[]
    for i,m in candidates:
        if m.cannot_attack:
            continue
        card=m.card if m.face_up else boosted(m.card,v)
        changed=replace(m,card=card,face_up=True,in_attack=True)
        child=replace(state,own=tuple(changed if n.slot==m.slot else n for n in state.own),
                      position_locks=tuple(sorted(set(state.position_locks)|{m.slot})))
        battle=projected_battle(child,rule_trades=True)
        # Only promote a preparation actually used in the improved line.
        if not any(attacker==m.slot for attacker,_ in battle.moves):
            continue
        if battle.life<=0 or not (battle.enemy_life<baseline.enemy_life or len(battle.opp)<len(baseline.opp)):
            continue
        lethal=battle.enemy_life<=0 and all(n.card is not None for n in v.opposing)
        if card.attack<=600 and v.life<=2500 and not lethal:
            continue
        # Don't label a guessed face-down matchup as guaranteed lethal.
        if battle.enemy_life<=0 and not lethal:
            continue
        gain=outcome_value(child,battle)-base_value
        if gain>1e-8:
            gains.append((i,gain,lethal))
    if not gains:
        return
    # Beat entering battle now (or passing if no current attackers).
    # Leave unrelated spell, summon and combo priorities intact.
    threshold=max(bp+[item.score for item in result if item.choice.action=="end_phase"])+1
    for i,gain,lethal in gains:
        priority=threshold+min(5.0,gain*.1)
        if lethal:
            priority=max(priority,1050)
        result[i]=_with_score(result[i],max(result[i].score,priority),
                              "prepare_profitable_attack_before_battle")


def _prefer_cheaper_lethal_removal(v,result):
    """Prefer a ready, cheaper removal effect if it produces the same win.

    Work from native legal choices, not merely a set FLIP monster that
    might have been placed this turn or be unable to flip. Unknown
    opposing identities remain unknown.
    """
    if v.opponent_turn or v.main_phase_2 or not v.battle_available:
        return
    from ai.early_defense import pronged_exchange
    from ai.early_rules import FLIP_REMOVAL, flip_removable, DARK_HOLE, FISSURE, removable
    from ai.early_kk import fissure_targets
    from ai.floodgates import from_view
    from ai.decks.yugi_set1 import clear_lethal
    expensive=[i for i,item in enumerate(result)
               if item.choice.action in ("activate","chain") and
               (item.choice.card.code if item.choice.card else item.choice.source_code) in (TWO_PRONGED,DARK_HOLE)
               and item.score>0]
    if not expensive or clear_lethal(v,v.opposing):
        return
    options=None
    costly=[]
    for i in expensive:
        c=result[i].choice
        code=c.card.code if c.card else c.source_code
        if code==TWO_PRONGED:
            if options is None:
                options=pronged_exchange(v)
            if options:
                _,slots,target=options[0]
                reduced=replace(v,own=tuple(m for m in v.own if m.slot not in slots))
                if clear_lethal(reduced,tuple(t for t in v.opposing if t.slot!=target.slot)):
                    costly.append(i)
        elif code==DARK_HOLE:
            own=tuple(m for m in v.own if not removable(m,False))
            enemy=tuple(m for m in v.opposing if not removable(m,False))
            if len(own)<len(v.own) and clear_lethal(replace(v,own=own),enemy):
                costly.append(i)
    if not costly:
        return
    for i,item in enumerate(result):
        c=item.choice
        if item.score<=0 or not c.card:
            continue
        board=v
        targets=()
        if c.action=="reposition" and c.card.code in FLIP_REMOVAL and not from_view(v).monster_negated:
            m=next((m for m in v.own if m.slot==c.slot and not m.face_up and
                    not m.disabled and m.slot not in v.stolen_slots),None)
            if not m:
                continue
            targets=tuple(t for t in v.opposing if flip_removable(c.card.code,t,v))
            board=replace(v,own=tuple(replace(n,card=boosted(n.card,v),face_up=True,in_attack=True)
                                      if n.slot==m.slot else n for n in v.own))
        elif c.action=="activate" and not card_activation_state(c,v):
            if c.card.code==FISSURE:
                targets=fissure_targets(v)
                if not all(removable(t,False) for t in targets):
                    continue
            elif c.card.code==RAIGEKI:
                # A one-sided wipe always preserves our own field.
                if clear_lethal(v,tuple(t for t in v.opposing if not removable(t,False))):
                    result[i]=_with_score(item,max(item.score,max(result[j].score for j in costly)+1),
                                          "prefer_cheaper_lethal_removal")
                continue
        # Be conservative about mandatory target selection: every legal
        # enemy target must leave lethal available, not only our favorite.
        if targets and all(clear_lethal(board,tuple(t for t in v.opposing if t.slot!=target.slot))
                           for target in targets):
            result[i]=_with_score(item,max(item.score,max(result[j].score for j in costly)+1),
                                  "prefer_cheaper_lethal_removal")


def _retained_pronged_plan(v,result):
    """Keep a single activation's choice consistent through native prompts.
    Fall back to legal choices if the originally planned target is absent."""
    if v.pronged_plan_enemy is None or len(v.pronged_plan_own)!=2:
        return
    wanted=set(v.pronged_plan_own)-set(v.pronged_selected_own)
    target=v.pronged_plan_enemy
    for i,item in enumerate(result):
        c=item.choice
        match=False
        if c.action=="effect_group":
            match=bool(wanted) and set(c.slots)==wanted
        elif c.action in ("effect_target","select_toggle","select_card") and c.target_zone==4:
            match=(c.opposing_target and c.slot==target and target not in v.pronged_selected_enemy or
                   not c.opposing_target and c.slot in wanted)
        elif c.action=="select_group":
            # The engine has already translated the saved board slots
            # into the native candidate indices for this group prompt.
            match=bool(c.slots)
        if match:
            result[i]=_with_score(item,max(item.score,400000),"retain_pronged_activation_plan")


def _pronged_exchange_guard(v,result):
    from ai.early_defense import pronged_exchange, pending_removed
    options=None
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action in ("activate","chain") and code==TWO_PRONGED:
            if options is None: options=pronged_exchange(v)
            if not options:
                result[i]=_with_score(item,min(item.score,-10000),"avoid_unprofitable_two_for_one")
        elif v.effect_code==TWO_PRONGED and c.action in ("effect_target","select_toggle","effect_group"):
            if v.pronged_plan_enemy is not None:
                continue
            if options is None: options=pronged_exchange(v)
            if not options:
                # A mandatory target prompt may arrive after CHAINING has
                # replaced the original chain metadata. Prefer the actual
                # strongest legal enemy rather than equal negative scores.
                if c.opposing_target and c.target_zone==4:
                    from ai.early_rules import removable,target_stat
                    m=next((m for m in v.opposing if m.slot==c.slot),None)
                    if m and removable(m) and m.slot not in v.pronged_reserved_enemy:
                        result[i]=_with_score(item,1000+(target_stat(m) or 0)/100,"pronged_legal_target_fallback")
                continue
            _,slots,target=options[0]
            if c.action=="effect_group" and set(c.slots)==set(slots) or (c.target_zone==4 and (
                    c.opposing_target and c.slot==target.slot or not c.opposing_target and c.slot in slots)):
                result[i]=_with_score(item,max(item.score,200000),"preferred_complete_exchange")
        elif c.action=="chain" and code==18807108 and v.opposing and all(pending_removed(v,m) for m in v.opposing if m.face_up and m.in_attack):
            if any(m.face_up and m.in_attack for m in v.opposing):
                result[i]=_with_score(item,min(item.score,-10000),"avoid_redundant_attack_lock")


def _prepare_normal_summons(v,result):
    """Develop inexpensive attackers before battle while on the offensive.
    Save costly tributes for MP2 when there is an unknown set to probe."""
    from ai.early_rules import offensive_upper_hand
    from ai.predictive import initial,battle_restricted,projected_battle
    if v.opponent_turn or v.main_phase_2 or not v.battle_available or not offensive_upper_hand(v):
        return
    bp=[item.score for item in result if item.choice.action=="battle_phase"]
    if not bp or max(bp)<=0 or battle_restricted(initial(v)):
        return
    if all(m.card is not None for m in v.opposing) and projected_battle(initial(v),rule_trades=True).enemy_life<=0:
        return
    threshold=max(bp)+1
    candidates=[]
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="normal_summon" or not c.card or item.score<=0:
            continue
        card=boosted(c.card,v)
        if c.card.level<=4 and card.attack>0 and not is_flip(c.card,v) and c.card.code!=KURIBOH and not(v.exodia_possible and c.card.code in EXODIA):
            if card.attack<=600 and v.life<=2500:
                continue
            candidates.append((i,card))
        elif c.card.level>4 and not v.stolen_slots and any(m.card is None and not m.face_up for m in v.opposing):
            # Do not expose an expensive tribute to an unknown FLIP while
            # the existing attack force can probe it first.
            result[i]=_with_score(item,min(item.score,max(bp)-.01),"defer_expensive_tribute_until_main2")
    for i,card in candidates:
        priority=threshold+card.attack/1000+card.defense/100000
        result[i]=_with_score(result[i],max(result[i].score,priority),"normal_summon_before_offensive_battle")


def _set_weak_non_attackers(v,result):
    """Set sub-1000 ATK monsters when there is no intended attack.

    A weak body should not be exposed face-up merely to spend the Normal
    Summon.  Keep the face-up line available when it has a concrete legal
    attack (directly or against a weaker opposing monster); otherwise prefer
    the matching face-down set choice.
    """
    if v.opponent_turn or not v.normal_available:
        return
    from ai.decks.beatdown import has_viable_target
    sets = {item.choice.card.code: item for item in result
            if item.choice.action == "set_monster" and item.choice.card}
    for i, item in enumerate(result):
        c = item.choice
        if c.action != "normal_summon" or not c.card or c.card.attack >= 1000:
            continue
        # A direct attack is a concrete offensive plan when the opposing
        # field is empty; otherwise require a favorable target.
        intends_attack = bool(v.battle_available and
                              ((not v.opposing) or has_viable_target(c.card, v)))
        if intends_attack:
            continue
        set_item = sets.get(c.card.code)
        if set_item is None:
            continue
        result[i] = _with_score(item, -10000000, "set_weak_non_attacker")
        result[set_item.choice.index] = _with_score(
            set_item, max(set_item.score, item.score + 0.1),
            "set_weak_non_attacker")


def _penguin_soldier_policy(v,result):
    """Use Penguin Soldier only when it has a useful bounce target.

    With no opposing monster, flipping it is pure exposure.  When its effect
    is resolving, prefer returning Penguin Soldier itself so it can be set or
    flipped again later, rather than returning an unrelated own monster.
    """
    from ai.simon_exodia import PENGUIN
    for i, item in enumerate(result):
        c = item.choice
        code = c.card.code if c.card else c.source_code
        if c.action in ("activate", "chain") and code == PENGUIN:
            # Penguin Soldier is not part of the small legacy FLIP_MONSTERS
            # set used by generic beatdown scoring, so give its legal trigger
            # an explicit activation preference whenever it has a target.
            has_target = bool(v.own or v.opposing)
            result[i] = _with_score(item, 10000000 if has_target else -10000000,
                                    "penguin_bounce_available")
        if c.action == "reposition" and c.card and c.card.code == PENGUIN and not v.opposing:
            result[i] = _with_score(item, -10000000, "penguin_no_opposing_target")
        if v.effect_code != PENGUIN:
            continue
        if c.action in ("effect_target", "select_card", "select_toggle") and c.target_zone == 4:
            if not c.opposing_target and c.card and c.card.code == PENGUIN:
                result[i] = _with_score(item, max(item.score, 10000000),
                                        "penguin_recycle_self")
            elif not c.opposing_target:
                result[i] = _with_score(item, min(item.score, -10000000),
                                        "penguin_prefer_self_recycle")


def _preserve_stronger_attack_position(v,result):
    """Never turn an attack-locked monster into its weaker statistic.

    Effects such as Paralyzing Potion can set ``cannot_attack`` without
    changing the monster's useful ATK position.  The lock is not, by itself,
    a reason to expose a lower DEF value.
    """
    row = {m.slot: m for m in v.own}
    for i, item in enumerate(result):
        c = item.choice
        m = row.get(c.slot)
        if (c.action == "reposition" and m is not None and m.in_attack
                and m.cannot_attack and m.card is not None
                and m.card.defense < m.card.attack):
            result[i] = _with_score(item, -10000000,
                                    "keep_attack_position_when_defense_weaker")


def _safer_unknown_probe(v,result):
    # Weakest adequate attacker, not the weakest possible attacker.
    # Do not override known matchups or direct-attack effects.
    if not v.opposing or not all(m.card is None and not m.face_up for m in v.opposing):
        return
    indices=[i for i,item in enumerate(result) if item.choice.action=="attack" and
             item.choice.card and not item.choice.direct and item.score>0]
    if len(indices)<2:
        return
    if not any(result[i].choice.card.attack>=1600 for i in indices):
        return
    def key(item):
        atk=item.choice.card.attack
        return (atk>=1600,-atk if atk>=1600 else atk,item.score)
    _reorder(result,indices,key,"use_adequate_attacker_against_unknown_set")


def _kk_preferences(v,result):
    from ai.early_kk import (DARK_HOLE,FISSURE,REINFORCEMENTS,dark_hole_value,
        fissure_value,reinforcement_worth,reinforcement_target_slot,reinforcement_attack_scores)
    optional=any(item.choice.action in ("end_phase","battle_phase","main_phase_2","pass_chain","no","cancel_selection") for item in result)
    boost_scores=reinforcement_attack_scores(v,tuple(item.choice for item in result))
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action in ("activate","chain") and optional and code in (DARK_HOLE,FISSURE,REINFORCEMENTS):
            if card_activation_state(c,v) or item.score<=-100000000:
                continue
            value=dark_hole_value(v) if code==DARK_HOLE else fissure_value(v) if code==FISSURE else (890 if reinforcement_worth(v) else -10000)
            result[i]=_with_score(item,value,"shared_kk_card_rule")
        elif c.action=="set_spell_trap" and code==REINFORCEMENTS:
            from ai.floodgates import from_view
            r=from_view(v)
            if not (r.trap_negated or r.trap_prohibited):
                result[i]=_with_score(item,max(item.score,65),"prepare_combat_trap")
        elif v.effect_code==REINFORCEMENTS and c.action in ("effect_target","select_toggle","select_card","equip_target") and c.target_zone==4:
            if not c.opposing_target and c.slot==reinforcement_target_slot(v):
                result[i]=_with_score(item,max(item.score,100000),"boost_current_combatant")
        elif c.index in boost_scores:
            score=boost_scores[c.index]
            if c.action=="battle_phase":
                score=110+min(35,score)
            result[i]=_with_score(item,max(item.score,score),"plan_attack_with_reinforcements")
    # Prefer the narrow spell on a single monster; do not spend Fissure
    # before a worthwhile multi-target Raigeki.
    fissures=[i for i,item in enumerate(result) if item.choice.action=="activate" and item.choice.card and item.choice.card.code==FISSURE and item.score>0]
    raigekis=[i for i,item in enumerate(result) if item.choice.action=="activate" and item.choice.card and item.choice.card.code==RAIGEKI and item.score>0]
    if fissures and raigekis:
        if len(v.opposing)==1:
            for i in fissures:
                result[i]=_with_score(result[i],max(result[i].score,max(result[j].score for j in raigekis)+1),"prefer_single_target_spell")
        elif sum(not m.effect_protection for m in v.opposing)>=2:
            for i in fissures:
                result[i]=_with_score(result[i],min(result[i].score,max(result[j].score for j in raigekis)-.01),"prefer_multi_target_wipe")


def _kuriboh_policy(v,result):
    from ai.early_defense import kuriboh_worth
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if code!=KURIBOH:
            continue
        if c.action in ("normal_summon","set_monster"):
            result[i]=_with_score(item,min(item.score,-10000000),"kuriboh_never_normal_summon_or_set")
        elif c.action=="chain" and item.score>-100000000 and not card_activation_state(c,v):
            result[i]=_with_score(item,1100 if kuriboh_worth(v) else -10000,"kuriboh_damage_at_least_1000")


def _offensive_development(v,result,profile=None):
    """Prefer pressure over unnecessary defensive development.

    The native legal menu and the existing card-specific policies are
    authoritative. This does not impose a rush-to-lethal strategy or
    prevent setting useful protection behind a strong attack force.
    """
    from ai.early_rules import offensive_control, tribute_groups, temporary_tribute, projected_incoming, REAPER
    from ai.predictive import defensive_first
    from ai.predictive import initial, projected_battle, battle_restricted
    if v.opponent_turn or v.battle_active or not offensive_control(v):
        return
    if projected_incoming(v)>=v.life:
        return
    # Only use positive native candidates. Never resurrect a forbidden
    # summon, a protected Exodia piece or a discarded tactical veto.
    state=initial(v)
    bp=[item.score for item in result if item.choice.action=="battle_phase" and item.score>0]
    battle=None
    if bp and v.battle_available and not battle_restricted(state):
        battle=projected_battle(state,rule_trades=True)
    threats=battle.opp if battle is not None and battle.life>0 else v.opposing
    remaining_threat=max((m.card.attack for m in threats if m.card and m.face_up and
                          not m.cannot_attack and (m.in_attack or not m.cannot_change_position)),default=0)
    # If the existing battle line clears the threats, additional attackers
    # can join it. Otherwise require a body that can hold its own.
    normal_scores=[]
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="normal_summon" or not c.card or item.score<=0 or c.card.level>4:
            continue
        if not normal_monster(c.card,v) or is_flip(c.card,v) or c.card.code==KURIBOH or (
                v.exodia_possible and c.card.code in EXODIA):
            continue
        card=boosted(c.card,v)
        if defensive_first(card,dict(v.card_types)):
            continue
        if card.attack<1000 or card.attack<remaining_threat:
            continue
        # Preserve dedicated combo/utility scores and normal lethal
        # summons. Only lift ordinary useful development.
        score=max(item.score,230+card.attack/100+card.defense/100000)
        result[i]=_with_score(item,score,"develop_attackers_while_ahead")
        normal_scores.append(score)
    # Lower the priority of spending the normal placement on a wall
    # rather than a viable attacker. Never suppress specialist FLIP/lock
    # decisions or free temporary tribute conversion wholesale.
    for i,item in enumerate(result):
        c=item.choice
        if item.score<=0 or not c.card:
            continue
        if c.action=="set_monster":
            if c.card.level>4:
                if v.extra_tribute_slots or c.card.code==REAPER:
                    continue
                groups=tribute_groups(c.card,v,defensive=True)
                if groups and any(temporary_tribute(v,m) for m in groups[0]):
                    continue
                if not groups:
                    result[i]=_with_score(item,-10000,"avoid_defensive_tribute_while_ahead")
                elif normal_scores or bp:
                    limit=min(max(normal_scores+bp)-1,95)
                    result[i]=_with_score(item,min(item.score,limit),"defer_defensive_tribute_while_ahead")
                else:
                    # Do not replace good pressure just to use a normal
                    # placement, even after the battle phase.
                    result[i]=_with_score(item,min(item.score,0),"retain_offensive_field")
            elif _ordinary(c.card,v) and normal_scores:
                result[i]=_with_score(item,min(item.score,max(normal_scores)-1,95),
                                      "prefer_attack_development_to_wall")
        elif c.action=="reposition" and not c.opposing_target:
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m and m.face_up and m.in_attack and not m.cannot_attack and m.card and not temporary_tribute(v,m):
                if m.card.attack>=1500 and m.card.attack>enemy_threat(v) and (
                        not v.opposing or any(beats(m.card.attack,t,m.slot) for t in v.opposing)):
                    result[i]=_with_score(item,min(item.score,-10000),"retain_profitable_attack_position")


def _strongest_lethal_removal(v,result):
    """Among legal, worthwhile removal targets, prefer the larger threat
    when the visible opposing attack force could end the duel."""
    if v.effect_code not in SINGLE_REMOVAL and v.selection_hint!=502:return
    from ai.early_rules import projected_incoming
    from ai.consequences import unsafe_materials
    from ai.early_defense import pending_removed
    used=set(v.opposing_attacked_slots) if v.opponent_turn and v.battle_active else set()
    used.discard(v.incoming_attacker_slot)
    row=tuple(m for m in v.opposing if m.slot not in used)
    public=replace(v,opposing=row)
    if projected_incoming(public)<v.life:return
    targets={m.slot:m for m in row if m.face_up and m.card and not m.cannot_attack}
    choices={}
    for i,item in enumerate(result):
        c=item.choice
        if c.action not in ("effect_target","select_toggle","select_card") or c.target_zone!=4 or not c.opposing_target or item.score<=0:continue
        m=targets.get(c.slot)
        if not m or pending_removed(v,m) or unsafe_materials(v,enemy_slots=(m.slot,)):continue
        incoming=projected_incoming(public,excluded=(m.slot,))
        choices[i]=(incoming<v.life,m.card.attack,-incoming,item.score)
    if len(choices)>1:
        keys={result[i].choice.index:key for i,key in choices.items()}
        _reorder(result,list(choices),lambda item:keys[item.choice.index],"remove_strongest_visible_lethal_threat")


def _preserve_tribute_resources(v,result):
    """Finish an already preferred tribute before spending a boost on
    its material. Do not invent a tribute merely because one is legal."""
    if v.opponent_turn or v.battle_active or not v.normal_available or v.extra_tribute_slots:return
    from ai.early_rules import tribute_groups
    from ai.predictive import (EQUIPS, POLY, initial, projected_battle,
                               battle_restricted, equip_transition, equip_context_allowed)
    from ai.early_rules import projected_incoming
    from ai.kaiba_equip import TOPDECK_EQUIPS
    # Compare legal positive development and phase choices, after all
    # existing borrowed-attack and tribute restrictions.
    placements=[x for x in result if x.choice.action in ("normal_summon","set_monster") and x.choice.card and x.score>0]
    if not placements:return
    chosen=max(placements,key=lambda x:(x.score,x.choice.card.attack))
    if chosen.choice.card.level<=4:return
    phase=max((x.score for x in result if x.choice.action in ("battle_phase","end_phase")),default=0)
    if chosen.score<=phase:return
    groups=tribute_groups(chosen.choice.card,v,defensive=chosen.choice.action=="set_monster")
    if not groups:return
    reserved={m.slot for m in groups[0]}
    if not reserved:return
    # Equip after the tribute instead. The stronger new body or another
    # surviving monster can receive the boost; re-evaluate after summoning.
    # Do not delay Megamorph whose intended target is the opponent.
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action!="activate" or item.score<=0:continue
        if code in EQUIPS and not (code==22046459 and v.life>v.opposing_life):
            if any(m.slot in reserved and m.face_up and m.card and not m.effect_target_restricted for m in v.own):
                # The earlier revival or development may have a concrete
                # combat purpose. Do not automatically demote a verified
                # useful boost below a speculative defensive tribute just
                # because the same body could be used as material.
                if (chosen.choice.action=="set_monster" and item.score>chosen.score
                        and v.battle_available and not v.main_phase_2
                        and all(t.card is not None for t in v.opposing)):
                    state=initial(v)
                    if not battle_restricted(state):
                        before=projected_battle(state,rule_trades=True)
                        profitable=False
                        for m in state.own:
                            if (not m.in_attack or m.cannot_attack or
                                    not equip_context_allowed(state,code,m)):
                                continue
                            after=projected_battle(equip_transition(state,code,m),rule_trades=True)
                            if after.life<=0 or after.life<before.life:
                                continue
                            if before.enemy_life>0 and after.enemy_life<=0:
                                profitable=True
                                break
                            if (len(after.opp)<len(before.opp) and
                                    any(n.slot==m.slot for n in after.own) and
                                    any(a==m.slot for a,_ in after.moves)):
                                future=replace(v,own=after.own,opposing=after.opp,
                                               life=after.life,opposing_life=after.enemy_life)
                                if projected_incoming(future)<after.life:
                                    profitable=True
                                    break
                        if profitable:
                            continue
                result[i]=_with_score(item,min(item.score,chosen.score-.01),"tribute_before_spending_equip")
        elif code==POLY and chosen.choice.action=="normal_summon":
            # A direct tribute with at least the fusion's ATK and no
            # extra lost bodies dominates the fuse-then-tribute sequence.
            from ai.early_fusion import fusion_options
            options=fusion_options(v)
            if options:
                _,fusion,group,_=options[0]
                field={j for zone,j,_ in group if zone=="f"}
                if field and field.issubset(reserved) and len(reserved)==1 and boosted(chosen.choice.card,v).attack>=boosted(fusion,v).attack:
                    result[i]=_with_score(item,min(item.score,chosen.score-.01),"direct_tribute_before_redundant_fusion")


def _avoid_topdeck_equips(v,result):
    """Prefer a non-recycling spell for an equivalent tactical payoff."""
    from ai.predictive import EQUIPS
    from ai.kaiba_equip import TOPDECK_EQUIPS
    def code(item):
        c=item.choice
        return c.card.code if c.card else c.source_code
    def tier(score):
        return 3 if score>=1000 else 2 if score>=650 else 1
    alternatives=[x.score for x in result if x.choice.action=="activate" and x.score>0
                  and code(x) in EQUIPS and code(x) not in TOPDECK_EQUIPS]
    if not alternatives:return
    for i,item in enumerate(result):
        if item.choice.action!="activate" or code(item) not in TOPDECK_EQUIPS or item.score<=0:continue
        scores=[x for x in alternatives if tier(x)>=tier(item.score) and x>=item.score-100]
        if scores:
            result[i]=_with_score(item,min(item.score,max(scores)-.01),"prefer_equip_without_draw_lock")


def _keep_defensive_walls(v,result):
    """Keep walls in DEF until another established attacker exceeds 2000 ATK."""
    from ai.decks.beatdown import is_defensive
    if v.opponent_turn:
        return
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="reposition" or not c.card:
            continue
        wall=next((m for m in v.own if m.slot==c.slot and not m.in_attack),None)
        if wall is None:
            continue
        if not (is_defensive(c.card) or
                (c.card.attack<1400 and c.card.defense>c.card.attack)):
            continue
        # A face-down flip-effect monster may need to reveal its effect,
        # rather than changing position for an offensive attack.
        if not wall.face_up and is_flip(c.card,v):
            continue
        if any(m.slot!=wall.slot and m.face_up and m.in_attack and m.card
               and m.card.attack>2000 for m in v.own):
            continue
        result[i]=_with_score(item,min(item.score,-10000000),
                              "keep_defensive_wall_without_2000_attacker")


def _avoid_outmatched_tribute(v,result,plan_intents=None):
    """Do not sacrifice a body simply to deploy another outmatched attacker."""
    if v.opponent_turn:
        return
    threat=max((m.card.attack for m in v.opposing
                if m.face_up and m.in_attack and m.card and not m.cannot_attack),default=0)
    if not threat:
        return
    from ai.early_rules import tribute_groups
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="normal_summon" or not c.card or c.card.level<=4:
            continue
        if boosted(c.card,v).attack>=threat:
            continue
        # Preserve dedicated effect monsters and actual enemy-owned
        # tribute opportunities; this rule targets wasteful normal bodies.
        if not normal_monster(c.card,v):
            continue
        intent=(plan_intents or {}).get(c.index,{})
        if intent.get("verified_lethal"):
            continue
        strong_slots={m.slot for m in v.opposing if m.face_up and m.in_attack
                      and m.card and not m.cannot_attack
                      and m.card.attack>boosted(c.card,v).attack}
        if strong_slots and strong_slots.issubset(intent.get("cleared_threat_slots",())):
            continue
        groups=tribute_groups(c.card,v)
        if any(all(m.slot in v.stolen_slots for m in g) for g in groups):
            continue
        # The native summon can be legal even if the tactical tribute
        # evaluator returns no acceptable groups. That is not an exemption.
        result[i]=_with_score(item,min(item.score,-10000),
                              "avoid_outmatched_normal_tribute")


def _reinforce_outmatched_board(v,result):
    """Final fallback after deck-specific scoring and shared preferences."""
    if v.opponent_turn or len(v.own)>=2 or not result:
        return
    threat=max((m.card.attack for m in v.opposing
                if m.face_up and m.in_attack and m.card and not m.cannot_attack),default=0)
    if not threat or any(m.card and (m.battle_protection or
            (m.card.attack if m.in_attack else m.card.defense)>=threat)
            for m in v.own):
        return
    if max(result,key=lambda x:x.score).choice.action!="end_phase":
        return
    sets=[(i,x) for i,x in enumerate(result) if x.choice.action=="set_monster"
          and x.choice.card and x.choice.card.level<=4 and x.score>-1000]
    if sets:
        i,item=max(sets,key=lambda p:p[1].score)
        passing=max(x.score for x in result if x.choice.action=="end_phase")
        result[i]=_with_score(item,passing+1,"final_reinforce_defense")


def _strict_high_attack_defense(v,result):
    """Do not expose a weaker monster merely to attack a small enemy."""
    threat=max((m.card.attack for m in v.opposing
                if m.face_up and m.card),default=0)
    if threat<2800 or v.opponent_turn:
        return
    sets={x.choice.card.code: x for x in result
          if x.choice.action=="set_monster" and x.choice.card}
    defense_available=any(x.choice.action=="summon_defense" for x in result)
    for i,item in enumerate(result):
        c=item.choice
        if not c.card or c.card.attack>=threat:
            continue
        if c.action=="normal_summon" and c.card.code in sets:
            result[i]=_with_score(item,min(item.score,-10000000),
                                  "strict_2800_defense")
        elif c.action=="reposition" and any(m.slot==c.slot and not m.in_attack for m in v.own):
            result[i]=_with_score(item,min(item.score,-10000000),
                                  "strict_2800_defense")
        elif c.action=="summon_attack" and defense_available:
            result[i]=_with_score(item,min(item.score,-10000000),
                                  "strict_2800_defense")
    # Keep a legal low-level defensive placement preferable to passing
    # when the existing board still needs bodies.
    if len(v.own)<2 and result and max(result,key=lambda x:x.score).choice.action=="end_phase":
        candidates=[(i,x) for i,x in enumerate(result)
                    if x.choice.action=="set_monster" and x.choice.card
                    and x.choice.card.level<=4 and x.score>-1000]
        if candidates:
            i,item=max(candidates,key=lambda pair:pair[1].score)
            passing=max(x.score for x in result if x.choice.action=="end_phase")
            result[i]=_with_score(item,passing+1,"strict_2800_defensive_set")


def _conserve_swords_behind_wall(v,result):
    """Save Swords when a visible defense already stops the opposing row."""
    from ai.early_rules import enemy_threat, projected_incoming, boosted
    if v.life<=2000 or not v.own or not v.opposing:
        return
    threat=enemy_threat(v)
    # Unknown opposing sets can be worth revealing for a real attack.
    if any(not m.face_up for m in v.opposing):
        return
    if not any(m.card and not m.in_attack and not m.disabled
               and (m.battle_protection or
                    (m.card if m.face_up else boosted(m.card,v)).defense>=threat)
               for m in v.own):
        return
    # Do not assume one wall protects other exposed attackers, or that
    # an apparent wall survives a known piercing/other combat threat.
    if projected_incoming(v)>0 or any(m.card and m.in_attack
                                      and m.card.attack<threat for m in v.own):
        return
    for i,item in enumerate(result):
        c=item.choice
        if c.action in ("activate","chain") and (c.card.code if c.card else c.source_code)==72302403:
            result[i]=_with_score(item,min(item.score,-25),"conserve_swords_behind_wall")


def _prefer_restricted_attack_order(v,result):
    """Use Bistro on defenders and Zombyra before its last target is gone."""
    from ai.predictive import possible_targets, stat, PROBE_THRESHOLD, battle_choice_values
    BISTRO,ZOMBYRA=71107816,88472456
    if not result or not v.opposing:
        return
    best=max(result,key=lambda x:x.score)
    action=best.choice.action
    if action not in ("attack","attack_target") or best.score<=0:
        return
    # The ordinary scorer represents a modeled winning sequence at >=1800.
    # Do not let a local attack preference break a winning continuation.
    if any(x.choice.action==action and x.score>=1800 for x in result):
        return
    candidates=[]
    for i,item in enumerate(result):
        c=item.choice
        if c.action!=action or item.score<=0:
            continue
        attacker=(v.attacking if action=="attack_target" else
                  next((m for m in v.own if m.slot==c.slot),None))
        if not attacker or not attacker.card or attacker.disabled or attacker.cannot_attack:
            continue
        code=attacker.card.code
        if code not in (BISTRO,ZOMBYRA):
            continue
        if code==ZOMBYRA and (action!="attack" or len(v.opposing)!=1):
            continue
        targets=(tuple(m for m in v.opposing if m.slot==c.slot)
                 if action=="attack_target" else possible_targets(attacker,v.opposing))
        for target in targets:
            if target is None or target.battle_protection or attacker.slot in target.protected_against:
                continue
            if code==BISTRO and target.in_attack:
                continue
            if target.card is None:
                safe=not target.face_up and stat(attacker,True)>PROBE_THRESHOLD
            else:
                safe=stat(attacker,True)>stat(target,target.in_attack)
            if safe:
                candidates.append((i,item,code))
                break
    if not candidates:
        return
    # Check unmodified battle rollouts too, in case another preference
    # lowered a lethal score or made an unsuitable attack look attractive.
    values=battle_choice_values(v,tuple(x.choice for x in result),rule_trades=True)
    if any(value>=1800 for value in values.values()):
        return
    candidates=[(i,x,code) for i,x,code in candidates if values.get(x.choice.index,-1000)>0]
    if not candidates:
        return
    i,item,code=max(candidates,key=lambda p:(p[2]==ZOMBYRA,p[1].score))
    if item is not best:
        result[i]=_with_score(item,best.score+.001,
            "zombyra_attack_before_last_target_gone" if code==ZOMBYRA else "bistro_attack_defender_first")


def apply_shared_preferences(v,ranked,profile=None,plan_intents=None):
    result=list(ranked)
    _save_raigeki(v,result)
    _chain_doomed_materials(v,result)
    _pronged_exchange_guard(v,result)
    _prefer_unspent_targets(v,result)
    _defensive_sets(v,result)
    _limit_pronged_sets(v,result)
    _kk_preferences(v,result)
    _prepare_attack_positions(v,result)
    _prepare_normal_summons(v,result)
    _set_weak_non_attackers(v,result)
    _penguin_soldier_policy(v,result)
    _preserve_stronger_attack_position(v,result)
    _safer_unknown_probe(v,result)
    _kuriboh_policy(v,result)
    _prefer_cheaper_lethal_removal(v,result)
    from ai.attack_lock_policy import defense_preferences
    for i,(score,reason) in defense_preferences(v,result).items():
        result[i]=_with_score(result[i],score,reason)
    _retained_pronged_plan(v,result)
    from ai.kaiba_blueeyes import shared_kaiba_preferences
    shared_kaiba_preferences(v,result)
    from ai.kaiba_deck_destruction import mill_preferences, reserve_spell_zone
    mill_preferences(v,result,deck_strategy=profile=='kaiba_deck')
    if profile=='kaiba_deck':
        reserve_spell_zone(v,result)
    from ai.kaiba_dragon import shared_dragon_preferences
    shared_dragon_preferences(v,result,profile=profile)
    from ai.kaiba_equip import shared_equip_preferences
    shared_equip_preferences(v,result,profile=profile)
    from ai.search_policy import apply_search_preferences
    apply_search_preferences(v,result,profile)
    from ai.kaiba_fusion import shared_fusion_preferences
    shared_fusion_preferences(v,result)
    from ai.kaiba_original import shared_original_preferences
    shared_original_preferences(v,result,profile=profile)
    from ai.kaiba_hand import shared_hand_preferences
    shared_hand_preferences(v,result,profile=profile)
    # Apply the same tactical sweep score to every pilot, even rule-driven
    # pilots which bypass the older generic removal activation evaluator.
    from ai.backrow_removal import (critical_sweep_value, HEAVY_STORM, SNATCH, own_live_snatch,
                                   DUSTERS, SINGLE_DESTRUCTION, records, target_value, removal_target_value)
    for i,item in enumerate(result):
        c=item.choice
        if c.action not in ("activate","chain") or item.score<=-100000000:
            continue
        if card_activation_state(c,v):continue
        code=c.card.code if c.card else c.source_code
        value=critical_sweep_value(code,v,c)
        if value is not None:
            result[i]=_with_score(item,value if value<0 else max(item.score,value),"valuable_live_backrow_sweep")
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if item.score<=-100000000:continue
        if c.action in ("activate","chain") and code in SINGLE_DESTRUCTION and not card_activation_state(c,v):
            val=max((target_value(code,e,slot,k,face,v) for e,slot,k,face in records(v)
                     if e or not (c.origin_zone in (8,256) and c.origin_slot==slot)),default=-10000)
            if val>=100:
                result[i]=_with_score(item,max(item.score,1130+val/10),"remove_public_backrow_obstacle")
            elif code in (5318639,60082869) and v.opponent_turn and val>=70:
                result[i]=_with_score(item,max(item.score,950+val/10),"destroy_fresh_opposing_set")
            elif val<=0:
                result[i]=_with_score(item,-10000,"no_meaningful_backrow_target")
        elif c.action=="set_spell_trap" and code in (5318639,60082869):
            r=from_view(v)
            blocked=(r.spell_negated or r.spell_prohibited) if code==5318639 else (r.trap_negated or r.trap_prohibited)
            if not blocked:
                result[i]=_with_score(item,max(item.score,70),"prepare_quick_backrow_removal")
        elif v.effect_code in SINGLE_DESTRUCTION:
            val=removal_target_value(c,v)
            if val is not None:
                result[i]=_with_score(item,1000+val if val>0 else val,"select_actual_backrow_target")
    if not v.opponent_turn and not v.battle_active:
        bp=max((x.score for x in result if x.choice.action=="battle_phase"),default=0)
        for i,item in enumerate(result):
            c=item.choice
            code=c.card.code if c.card else c.source_code
            if c.action=="activate" and code in DUSTERS|{HEAVY_STORM} and item.score>0 and not card_activation_state(c,v):
                result[i]=_with_score(item,max(item.score,bp+1),"sweep_before_battle")
    # A profitable sweep should resolve before a new Snatch Steal,
    # never immediately destroy the monster we have just taken.
    if not v.opponent_turn and not own_live_snatch(v):
        snatches=[item.score for item in result if item.choice.action=="activate"
                  and (item.choice.card.code if item.choice.card else item.choice.source_code)==SNATCH
                  and item.score>0]
        if snatches:
            for i,item in enumerate(result):
                c=item.choice
                if c.action=="activate" and (c.card.code if c.card else c.source_code)==HEAVY_STORM and item.score>0 and not card_activation_state(c,v):
                    result[i]=_with_score(item,max(item.score,max(snatches)+.1),"sweep_before_new_snatch")
    # A hidden set is never sufficient reason to turn an attacker into
    # defense. A real public face-up threat or an independent attack
    # restriction can still justify a defensive position.
    if v.opposing and not any(m.face_up and m.card and not m.cannot_attack for m in v.opposing):
        for i,item in enumerate(result):
            c=item.choice
            if c.action=="reposition" and not c.opposing_target:
                m=next((m for m in v.own if m.slot==c.slot),None)
                if m and m.face_up and m.in_attack and not m.cannot_attack and item.score>0:
                    result[i]=_with_score(item,-10000,"no_retreat_from_set_monsters")
    from ai.early_rules import discard_cost, tribute_groups
    # Final guard for generic pilots as well as dedicated rule pilots:
    # no defensive tribute when every possible group wastes a valuable body.
    # Soul Exchange has separate external material legality.
    if not v.extra_tribute_slots:
        for i,item in enumerate(result):
            c=item.choice
            if c.action=="set_monster" and c.card and c.card.level>4 and item.score>0:
                if not tribute_groups(c.card,v,defensive=True):
                    result[i]=_with_score(item,-10000,"avoid_wasteful_defensive_tribute")
    _offensive_development(v,result,profile)
    # An actual legal cheap Set is preferable to a costly pure wall.
    # The group-level guard already excludes dominated permanent tributes.
    # Finish a worthwhile borrowed-body attack before consuming it in Poly.
    if v.battle_available and not v.opponent_turn and not v.main_phase_2 and v.stolen_slots:
        from ai.early_fusion import POLY, fusion_options, borrowed_fusion_wait
        bp=max((x.score for x in result if x.choice.action=="battle_phase"),default=0)
        polys=[i for i,x in enumerate(result) if x.choice.action=="activate" and
               (x.choice.card.code if x.choice.card else x.choice.source_code)==POLY and x.score>0]
        if bp>0 and polys:
            options=fusion_options(v)
            if options and borrowed_fusion_wait(v,options[0]):
                for i in polys:
                    result[i]=_with_score(result[i],min(result[i].score,bp-.01),"attack_before_borrowed_fusion")
                used={c.code for zone,_,c in options[0][2] if zone=="h"}
                for i,item in enumerate(result):
                    if item.choice.action in ("normal_summon","set_monster") and item.choice.card and item.choice.card.code in used:
                        result[i]=_with_score(item,min(item.score,bp-.02),"retain_borrowed_fusion_material")
    # Invitation has no effect-based summon bonus. Retain the previous
    # Level 5+ material restriction; ordinary upgrades remain legal.
    if not v.extra_tribute_slots and not v.opponent_turn and v.normal_available:
        from ai.early_rules import INVITATION_CODE
        for i,item in enumerate(result):
            c=item.choice
            if not c.card or c.card.code!=INVITATION_CODE or c.action not in ("normal_summon","set_monster"):continue
            groups=tribute_groups(c.card,v,defensive=c.action=="set_monster")
            if not groups:
                result[i]=_with_score(item,min(item.score,-10000),"invitation_requires_cheap_tribute")
                continue
            stronger=[x.score for x in result if x.choice.action=="normal_summon" and x.choice.card
                      and 5<=x.choice.card.level<=6 and boosted(x.choice.card,v).attack>boosted(c.card,v).attack
                      and x.score>0 and tribute_groups(x.choice.card,v)]
            if stronger:
                result[i]=_with_score(item,min(item.score,max(stronger)-.01),"prefer_stronger_ordinary_tribute")
    if v.extra_tribute_slots and not v.opponent_turn:
        from ai.kaiba_blueeyes import soul_options
        options=soul_options(v,committed=True)
        for i,item in enumerate(result):
            c=item.choice
            if item.score<=-100000000 or c.action not in ("normal_summon","set_monster") or not c.card or c.card.level<=4:continue
            if c.action=="normal_summon" and is_flip(c.card,v):continue
            ranks=[rank for rank,_,h,_ in options if h.code==c.card.code]
            if ranks:
                val=1080+max(ranks)-(200 if c.action=="set_monster" and not is_flip(c.card,v) else 0)
                result[i]=_with_score(item,max(item.score,val),"consume_granted_enemy_tribute")
    if any(x.choice.action in ("attack","attack_target") for x in result):
        from ai.predictive import battle_choice_values
        vals=battle_choice_values(v,tuple(x.choice for x in result),rule_trades=True)
        for i,item in enumerate(result):
            if item.choice.action not in ("attack","attack_target"):continue
            val=vals.get(item.choice.index)
            if val is not None and val<=-10000:
                result[i]=_with_score(item,min(item.score,val),"avoid_immediately_wasteful_attack")
            elif val is not None and val>=1800 and item.score>0:
                result[i]=_with_score(item,val,"prefer_clean_winning_attack")
    # A borrowed attacker may need to fight before it is tributed.
    # Reserve the one Normal Summon for that follow-up, not a different
    # permanent-body sacrifice that leaves the borrowed threat to return.
    if v.normal_available and v.battle_available and not v.main_phase_2 and not v.opponent_turn and not v.extra_tribute_slots:
        from ai.early_rules import temporary_tribute
        from ai.predictive import initial, projected_battle, battle_restricted
        borrowed={m.slot for m in v.own if temporary_tribute(v,m)}
        bp=max((x.score for x in result if x.choice.action=="battle_phase"),default=0)
        if borrowed and bp>0 and not battle_restricted(initial(v)):
            battle=projected_battle(initial(v),rule_trades=True)
            surviving=borrowed.intersection(m.slot for m in battle.own)
            used=surviving.intersection(i for i,_ in battle.moves)
            if used and battle.life>=v.life and (battle.enemy_life<v.opposing_life or len(battle.opp)<len(v.opposing)):
                future=replace(v,own=battle.own,opposing=battle.opp,battle_available=False,main_phase_2=True,
                               life=battle.life,opposing_life=battle.enemy_life)
                options=[]
                for x in result:
                    c=x.choice
                    if c.action not in ("normal_summon","set_monster") or not c.card or c.card.level<=4:continue
                    if c.action=="normal_summon" and is_flip(c.card,v):continue
                    if any(used.intersection(m.slot for m in g) for g in tribute_groups(c.card,future,defensive=c.action=="set_monster")):
                        options.append(c.card.code)
                if options:
                    for i,item in enumerate(result):
                        if item.choice.action not in ("normal_summon","set_monster") or item.score<=0:continue
                        c=item.choice
                        # Preserve a genuine immediate lethal summon, but
                        # never spend the placement on an unrelated wall.
                        if c.card and c.card.level>4 and c.action=="normal_summon" and item.score>=1050 and battle.enemy_life>0:
                            groups=tribute_groups(c.card,v)
                            if groups and borrowed.intersection(m.slot for m in groups[0]):continue
                        result[i]=_with_score(item,min(item.score,bp-.01),"reserve_normal_for_borrowed_tribute")
    # Prefer the useful recruiter to an equal-ATK Hat when its discard
    # effect is unavailable; do not override a real tactical score gap.
    if not v.opposing_hand_count:
        from ai.kaiba_hand import HAT
        for action in ("normal_summon","set_monster"):
            recruiters=[(i,x) for i,x in enumerate(result) if x.choice.action==action and x.choice.card
                        and x.choice.card.code==26202165 and x.score>0]
            hats=[x for x in result if x.choice.action==action and x.choice.card and x.choice.card.code==HAT and x.score>0]
            for i,item in recruiters:
                close=[x.score for x in hats if x.choice.card.attack==item.choice.card.attack and abs(x.score-item.score)<=2]
                if close:result[i]=_with_score(item,max(item.score,max(close)+.1),"sangan_over_inactive_hat")
    for i,item in enumerate(result):
        if item.choice.action=="discard" and item.choice.slot is not None and 0<=item.choice.slot<len(v.hand):
            result[i]=_with_score(item,-discard_cost((item.choice.slot,),v),"protect_major_discard_resources")
    from ai.kaiba_position import shared_position_preferences
    shared_position_preferences(v,result)
    _avoid_topdeck_equips(v,result)
    _preserve_tribute_resources(v,result)
    _strongest_lethal_removal(v,result)
    from ai.germ_lethal import prefer_germ_lethal
    prefer_germ_lethal(v,result)
    from ai.backrow_removal import quick_removal_priority, QUICK_REMOVAL
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action in ("yes","no") and (c.source_code==40619825 or v.effect_code==40619825):
            result[i]=_with_score(item,1000 if c.action=="no" else -10000000,"decline_axe_grave_recycle")
        elif c.action in ("activate","chain") and code==40619825 and c.origin_zone==16 and any(x.choice.action=="pass_chain" for x in result):
            result[i]=_with_score(item,-10000000,"decline_axe_grave_recycle")
        elif c.action in ("activate","chain") and code in QUICK_REMOVAL and item.score>-100000000:
            val=quick_removal_priority(c,v)
            if card_activation_state(c,v):val=-10000
            result[i]=_with_score(item,val,"quick_removal_end_phase_or_threatened")
    from ai.kaiba_yk import (shared_yk_preferences, empty_field_defense, prefer_facedown_flips,
                            prefer_opening_defensive_sets)
    shared_yk_preferences(v,result)
    from ai.kaiba_destiny import shared_destiny_preferences
    shared_destiny_preferences(v,result,profile=profile,plan_intents=plan_intents)
    from ai.ritual_policy import apply_ritual_preferences, apply_relinquished_combat
    apply_ritual_preferences(v,result)
    apply_relinquished_combat(v,result)
    from ai.kaiba_mixed import (apply_mixed_monster_preferences,
        apply_imperial_order_payment, prefer_equip_over_tribute, conserve_optional_lp,
        prefer_profitable_barrel_tribute)
    prefer_equip_over_tribute(v,result,plan_intents)
    apply_imperial_order_payment(v,result)
    conserve_optional_lp(v,result)
    apply_mixed_monster_preferences(v,result)
    prefer_opening_defensive_sets(v,result)
    empty_field_defense(v,result)
    prefer_profitable_barrel_tribute(v,result,plan_intents)
    # Final voluntary safety veto, after all tactical and plan bonuses.
    from ai.consequences import wipe_damage, target_is_unsafe, unsafe_materials
    from ai.backrow_removal import SINGLE_DESTRUCTION, records, target_value, circle_sweep_cost_veto
    from ai.kaiba_blueeyes import SOUL, soul_options, RINGS
    from ai.early_rules import VOLUNTARY
    optional=any(x.choice.action in VOLUNTARY for x in result)
    from ai.early_defense import incoming_damage, mirror_force_rank, circle_rank, circle_worth
    from ai.monster_value_policy import SINGLE_MONSTER_LOCKS
    from ai.kaiba_blueeyes import ring_target_rank, RING
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if (code==44095762 and c.action in ("activate","chain")
                and not card_activation_state(c,v) and item.score>-100000000):
            value=mirror_force_rank(v)
            if value>0:
                item=_with_score(item,max(item.score,value),"mirror_force_major_threat_or_lethal")
                result[i]=item
        if code in SINGLE_MONSTER_LOCKS and c.action in ("activate","chain") and optional:
            value=max((circle_rank(m,v,code) for m in v.opposing),default=-10000)
            value=value if circle_worth(v,code) and not card_activation_state(c,v) else -10000
            item=_with_score(item,value if value>0 else -10000,"single_monster_lock_threat")
            result[i]=item
        if (v.effect_code in SINGLE_MONSTER_LOCKS and c.target_zone==4
                and c.action in ("effect_target","select_toggle","select_card")):
            m=next((m for m in v.opposing if c.opposing_target and m.slot==c.slot),None)
            value=circle_rank(m,v,v.effect_code) if m else -10000
            item=_with_score(item,value if value>0 else -10000,"single_monster_lock_target")
            result[i]=item
        if (v.effect_code in (RING,511000825) and c.target_zone==4
                and c.action in ("effect_target","select_toggle","select_card")):
            row=v.opposing if c.opposing_target else v.own
            m=next((m for m in row if m.slot==c.slot),None)
            item=_with_score(item,ring_target_rank(m,v,v.effect_code,c.opposing_target),
                             "historical_ring_lp_outcome")
            result[i]=item
        unsafe=False
        if optional and c.action in ("activate","chain"):
            unsafe=wipe_damage(code,v)>=v.life
            if circle_sweep_cost_veto(code,v,c):
                result[i]=_with_score(item,min(item.score,-10000),"preserve_backrow_against_circle")
                continue
            if code==SOUL and not soul_options(v):unsafe=True
            if code in SINGLE_DESTRUCTION and not unsafe:
                candidates=[target_value(code,e,slot,k,face,v) for e,slot,k,face in records(v)
                            if e or not (c.origin_zone in (8,256) and c.origin_slot==slot)]
                if candidates and max(candidates)<=-10000:unsafe=True
            if code in RINGS and not unsafe:
                from ai.kaiba_blueeyes import ring_rank
                unsafe=not any(ring_rank(m,v,code)>0 for m in v.opposing)
        if c.action in ("effect_target","select_toggle","select_card") and target_is_unsafe(v,c):unsafe=True
        if c.action in ("normal_summon","set_monster") and c.card and c.card.level>4 and not v.extra_tribute_slots:
            from itertools import combinations
            groups=tuple(combinations(v.own,2 if c.card.level>=7 else 1))
            if groups and all(unsafe_materials(v,tuple(m.slot for m in g)) for g in groups):unsafe=True
        if unsafe:result[i]=_with_score(item,min(item.score,-10000000),"avoid_known_lethal_consequence")
    prefer_facedown_flips(v,result)
    prefer_opening_defensive_sets(v,result)
    # A downstream tactical bonus may not turn a rejected hand refresh
    # into an activation. Deck-out and other existing exceptions remain.
    from ai.early_defense import card_destruction_value
    from ai.early_rules import CARD_DESTRUCTION
    for i,item in enumerate(result):
        c=item.choice
        if c.action=="activate" and (c.card.code if c.card else c.source_code)==CARD_DESTRUCTION and item.score>0:
            value=card_destruction_value(v,c)
            if value<=0:
                result[i]=_with_score(item,value,"preserve_playable_hand_before_refresh")
    # Resolve redundant optional chains only after all tactical bonuses.
    from ai.chain_defense import coordinate
    for i,(score,reason) in coordinate(v,result).items():
        result[i]=_with_score(result[i],score,reason)
    _conserve_low_value_revival(v,result,plan_intents)
    _prefer_actual_premature_target(v,result)
    _complete_public_summon_lethal(v,result)
    _complete_public_position_lethal(v,result)
    _prefer_mask_recovery(v,result)
    _prefer_uncommitted_removal(v,result)
    _prefer_viable_attacker_to_speculative_set(v,result)
    _validate_immediate_battle_prediction(v,result)
    _verified_control_lethal(v,result,plan_intents)
    _defer_equal_lp_megamorph(v,result,plan_intents)
    _price_known_bounce_equips(v,result)
    _prefer_strongest_reborn(v,result)
    _preserve_defensive_normal_monsters(v,result)
    _prefer_soul_exchange_to_wasteful_placement(v,result,plan_intents)
    _conserve_single_target_raigeki(v,result)
    _prefer_ready_removal_before_boost(v,result)
    _conserve_boosts_against_live_wall(v,result)
    _enforce_equip_context(v,result,plan_intents)
    from ai.lp_support import apply_lp_support
    apply_lp_support(v,result)
    _strict_high_attack_defense(v,result)
    _keep_defensive_walls(v,result)
    _avoid_outmatched_tribute(v,result,plan_intents)
    _reinforce_outmatched_board(v,result)
    _conserve_swords_behind_wall(v,result)
    _prefer_restricted_attack_order(v,result)
    # Develop matching face-up monsters when Chorus gives a real stat
    # advantage. Reorder only already favorable, legal low-level summons.
    from ai.machine_harpie_policy import CHORUS
    from ai.early_rules import boosted
    if not v.opponent_turn and v.normal_available and len(v.own)<5:
        restrictions=from_view(v)
        active=v.active_own_backrow if v.active_own_backrow is not None else v.own_face_up_backrow
        chorus=active.count(CHORUS)+sum(k==CHORUS for k in v.ready_trap_codes)
        # Ready trap codes can include active copies; bound the estimate by
        # physical copies in our backrow.
        chorus=min(chorus,v.own_backrow.count(CHORUS))
        if chorus and not (restrictions.trap_negated or restrictions.trap_prohibited):
            summons=[(i,x) for i,x in enumerate(result) if x.choice.action=="normal_summon"
                     and x.choice.card and 1<=x.choice.card.level<=4 and x.score>0]
            if summons:
                best=max(x.score for _,x in summons)
                strongest=max(boosted(x.choice.card,v).attack for _,x in summons)
                for i,item in summons:
                    card=item.choice.card
                    matches=[m for m in v.own if m.face_up and m.card and m.card.code==card.code]
                    enemies=[m for m in v.opposing if m.face_up and m.card and m.card.code==card.code]
                    if matches and not enemies and boosted(card,v).attack+500*chorus>=strongest and best-item.score<=20:
                        result[i]=_with_score(item,best+.01,"develop_matching_monster_for_aqua_chorus")
    # Egotist is the dedicated initial summon route for Harpie Lady Sisters.
    # Override generic search rankings on both individual hand and deck prompts.
    if v.effect_code==90219263:
        for i,item in enumerate(result):
            c=item.choice
            if c.action in ("search_card","effect_summon_target","select_card","effect_target","select_toggle") and c.card and not c.opposing_target:
                if c.card.code in (76812113,12206212):
                    result[i]=_with_score(item,10000000+(100000 if c.card.code==12206212 else 0)+(100 if c.target_zone==1 else 0),"egotist_sisters_first")
    # Panther Warrior pays a real monster before each attack.
    from ai.predictive import initial, projected_battle, possible_targets, stat
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="attack":
            continue
        panther=next((m for m in v.own if m.slot==c.slot and m.card and m.card.code==42035044),None)
        if panther is None:
            continue
        # A free, independently lethal direct attack takes precedence.
        if not v.opposing and not v.opposing_battle_protected:
            free=[x for x in result if x.choice.action=="attack" and x.choice.slot!=panther.slot
                  and x.score>=1800 and any(m.slot==x.choice.slot and m.card and
                  m.card.code!=42035044 and not m.cannot_direct_attack and
                  m.card.attack>=v.opposing_life for m in v.own)]
            if free:
                result[i]=_with_score(item,min(item.score,max(x.score for x in free)-1),"panther_prefer_cost_free_lethal")
                continue
        materials=[m for m in v.own if m.slot!=panther.slot and m.card]
        if not materials:
            result[i]=_with_score(item,-10000000,"panther_no_tribute")
            continue
        material=min(materials,key=lambda m:(m.slot not in v.stolen_slots,max(m.card.attack,m.card.defense)))
        state=initial(v)
        from ai.predictive import remove_field
        paid=remove_field(state,(material.slot,))
        ready=v.battle_ready_slots
        if ready is not None:
            paid=replace(paid,own=tuple(replace(m,cannot_attack=True) if m.slot not in ready else m for m in paid.own))
        win=projected_battle(paid,rule_trades=True)
        if win.life>0 and win.enemy_life<=0 and any(slot==panther.slot for slot,_ in win.moves):
            continue
        targets=possible_targets(panther,v.opposing)
        value=max(material.card.attack,material.card.defense)
        worthwhile=any(t is not None and t.card and not t.battle_protection and stat(panther,True)>stat(t,t.in_attack)
                       and max(t.card.attack,t.card.defense)>=max(1500,value+300) for t in targets)
        expiring=material.slot in v.stolen_slots and material.slot not in v.equipped_control_slots
        if not worthwhile and not expiring:
            result[i]=_with_score(item,min(item.score,-10000),"panther_preserve_tribute_material")
    # Resolve a worthwhile Time Wizard gamble before investing in bodies
    # or equips that would be lost on the wrong coin result. Do not promote
    # a rejected gamble or outrank guaranteed removal and lethal lines.
    from ai.joey_pegasus_policy import value as joey_pegasus_value
    wizard=[(i,x) for i,x in enumerate(result) if x.choice.action=="activate"
            and (x.choice.card.code if x.choice.card else x.choice.source_code)==71625222
            and x.score>0 and (joey_pegasus_value(x.choice,v) or 0)>0]
    if wizard:
        i,w=max(wizard,key=lambda pair:pair[1].score)
        from ai.predictive import EQUIPS
        types=dict(v.card_types)
        def building(x):
            c=x.choice
            code=c.card.code if c.card else c.source_code
            return c.action in ("normal_summon","special_summon","set_monster","reposition") or (
                c.action=="activate" and (code in EQUIPS or bool(types.get(code,0)&0x40000)))
        other=max((x.score for x in result if not building(x) and x.choice.index!=w.choice.index),default=-10000)
        if w.score>=other:
            for j,x in enumerate(result):
                if building(x) and w.score<=x.score<1800:
                    result[j]=_with_score(x,w.score-.01,"resolve_time_wizard_before_board_investment")
    from ai.arkana_strings_policy import CANNON,CALL,FAITH,value as arkana_value,recovery_rank
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if v.effect_code==FAITH and c.card and not c.opposing_target and c.action in ("grave_target","select_card","select_toggle","effect_target"):
            result[i]=_with_score(item,recovery_rank(v,c.card),"faith_contextual_spell_recovery")
        elif code in (CANNON,CALL) or v.effect_code in (CANNON,CALL):
            rank=arkana_value(c,v)
            if rank is not None:
                result[i]=_with_score(item,rank,"cannon_or_call_tactical_policy")
    # Absolute field priority: never replace an active Ocean with Umi.
    # Apply last so predictive and tactical bonuses cannot override it.
    from ai.early_rules import field_codes
    own_fields, enemy_fields = field_codes(v)
    if 295517 in own_fields or (v.classic_field_spells and 295517 in enemy_fields):
        for i,item in enumerate(result):
            c=item.choice
            if c.action in ("activate","chain") and (c.card.code if c.card else c.source_code)==22702055:
                result[i]=_with_score(item,min(item.score,-1000000000),"never_replace_ocean_with_umi")
    from ai.ishizu_marik_policy import apply as apply_ishizu_marik
    apply_ishizu_marik(v,result)
    from ai.seto_shadi_policy import apply as apply_seto_shadi
    apply_seto_shadi(v,result)
    from ai.kaiba_destiny import final_zone_reservation
    final_zone_reservation(v,result)
    return result

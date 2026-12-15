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


def prefer_profitable_barrel_tribute(v,result,plan_intents=None):
    """Value a legal Barrel tribute as a lasting attack/effect upgrade.

    Do not sacrifice a ready winning attack, protected resources or bodies
    that already have greater combined ATK merely to obtain Barrel.
    """
    from ai.early_rules import tribute_groups, boosted, temporary_tribute
    from ai.predictive import initial, projected_battle, battle_restricted
    if v.opponent_turn or v.battle_active or not v.normal_available or v.extra_tribute_slots:
        return
    if v.battle_available and not v.main_phase_2 and not battle_restricted(initial(v)):
        if all(m.card is not None for m in v.opposing) and projected_battle(initial(v),rule_trades=True).enemy_life<=0:
            return
    for i,item in enumerate(result):
        c=item.choice
        if c.action!="normal_summon" or not c.card or c.card.code not in BARRELS or item.score<=-10000:
            continue
        groups=tribute_groups(c.card,v)
        if not groups:
            continue
        group=groups[0]
        if any(m.card is None for m in group):
            continue
        # The existing tribute rules cover dangerous materials and safe
        # selection. Preserve unspent FLIPs rather than counting their
        # printed ATK as their entire value.
        from ai.early_rules import is_flip
        if any(not m.face_up and is_flip(m.card,v) and not m.disabled
               and not from_view(v).monster_negated and not temporary_tribute(v,m) for m in group):
            continue
        atk=boosted(c.card,v).attack
        spent=sum(m.card.attack for m in group if not temporary_tribute(v,m))
        if atk<=spent:
            continue
        # A live Barrel adds repeatable 50% removal, even when the
        # opponent's current field is empty. A legal target increases
        # immediate value; never model a guaranteed successful coin toss.
        live=not from_view(v).monster_negated
        immediate=live and any(barrel_target_rank(v,m)>0 for m in v.opposing)
        if not live and atk-spent<500:
            continue
        if any(not source and not enemy and any(m.slot==slot for m in group)
               for source,enemy,slot,_ in v.equip_links):
            continue
        searchers=sum(m.card.code in (26202165,78010363) and not temporary_tribute(v,m)
                      and not m.disabled for m in group)
        value=330+(atk-spent)/100+25*searchers+(50 if live else 0)+(75 if immediate else 0)
        if value>item.score:
            result[i]=ScoredChoice(c,{**item.contributions,
                "barrel_tribute_attack_and_repeatable_removal":value-item.score})
            if plan_intents is not None:
                plan_intents[c.index]={"role":"tribute","slots":tuple(m.slot for m in group),"enemy_slots":()}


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


# The optional maintenance prompt belongs to the old print only.
OLD_IMPERIAL_ORDER=511002996

def imperial_order_prompt_source(description,phase,v,profile=None,known_cards=()):
    """Recover the source of the old print's generic Standby yes/no.

    Modern and legacy cores encode string IDs differently; accept both.
    The YK Counter deck's sole anonymous optional Standby upkeep is Order.
    Never infer an Order payment for a known different effect or outside
    the controller's Standby Phase.
    """
    if (description is None or phase!="standby" or v.opponent_turn
            or OLD_IMPERIAL_ORDER not in v.own_face_up_backrow):
        return 0
    if v.effect_code:
        return OLD_IMPERIAL_ORDER if v.effect_code==OLD_IMPERIAL_ORDER else 0
    candidates={description,description>>20,description>>4}
    if candidates.intersection({OLD_IMPERIAL_ORDER,61740673}):
        return OLD_IMPERIAL_ORDER
    if candidates.intersection(known_cards):
        return 0
    if profile=="kaiba_yk_counter":
        return OLD_IMPERIAL_ORDER
    return 0


def imperial_order_payment(v):
    """Keep the old lock only when a further turn is worth 700 LP.

    Use own cards, public board and known opposing hand information only.
    """
    from dataclasses import replace
    from ai.floodgates import restrictions, restriction_option_value, SPELL
    from ai.early_rules import projected_incoming, battle_out, possible_normals
    code=OLD_IMPERIAL_ORDER
    if v.opponent_turn or v.life<=2500 or code not in v.own_face_up_backrow:
        return False
    before=from_view(v)
    if code not in before.active:
        return False # Do not pay for a negated Order.
    own_face=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    enemy_face=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    after=restrictions(v.own,v.opposing,tuple(k for k in own_face if k!=code),
                       enemy_face,v.disabled_floodgates)
    if after.spell_negated or after.spell_prohibited:
        return False # Another lock already does the job.
    paid=replace(v,life=v.life-700)
    incoming=projected_incoming(paid)
    if paid.life-incoming<1500:
        return False
    own_live=tuple(m for m in v.own if m.face_up and m.card and not m.cannot_attack
                   and (m.in_attack or not m.cannot_change_position))
    enemies=tuple(m for m in v.opposing if m.face_up and m.card)
    # Standby comes before the Normal Summon: an attack-locked monster
    # can still be tributed, and a fresh attacker can restore pressure.
    normals=possible_normals(v)
    own_atk=max((m.card.attack for m in own_live),default=0)
    available_atk=max((c.attack for c,_ in normals),default=0)
    pressure=max(own_atk,available_atk)
    enemy_atk=max((m.card.attack for m in enemies),default=0)
    if pressure<1500 or not v.own and not normals:
        return False
    if any(not battle_out(v,m,include_hand=True) for m in enemies):
        return False
    # Count only actual development, not hypothetical future draws.
    prospective_count=max([len(own_live)]+[
        1+sum(m not in group for m in own_live) for _,group in normals])
    if prospective_count<=len(v.opposing) and pressure<=enemy_atk:
        return False
    if len(v.own)+int(bool(normals))<len(v.opposing):
        return False
    types=dict(v.card_types)
    own_spells=tuple(c for c in (*v.hand,*v.ready_set_spells) if types.get(c.code,0)&SPELL)
    # Especially avoid paying to deny our own immediate development,
    # removal or draw. A currently unusable spell need not be decisive.
    urgent={55144522,79571449,12580477,53129443,4031928,45986603,83764719,
            70828912,19613556,18144507,5318639}
    if any(c.code in urgent for c in own_spells):
        return False
    known=sum(types.get(c.code,0)&SPELL!=0 for c in v.known_opposing_hand)
    enemy_spell=any(k is not None and types.get(k,0)&SPELL for k in v.opposing_backrow)
    unknown_sets=sum(k is None for k in v.opposing_backrow)
    if not (v.opposing_hand_count or enemy_spell or unknown_sets):
        return False
    # The common floodgate scale already discounts unknown enemy
    # resources and charges our own blocked hand/backrow options.
    value=restriction_option_value(v,before)-restriction_option_value(v,after)
    value+=min(known,3)*10
    # Protect a commanding field from even a single potential comeback
    # spell. At healthy LP and with no spells of our own to unblock,
    # retaining the lock is worth more than a generic option count.
    if not own_spells and paid.life>=4000 and pressure>=1800 and (
            not v.opposing or prospective_count>len(v.opposing)):
        value+=10
    cost=12+18000/max(1000,paid.life)
    return value>cost


def apply_imperial_order_payment(v,result):
    if not any(item.choice.action=="yes" for item in result) or not any(item.choice.action=="no" for item in result):
        return
    if v.effect_code!=OLD_IMPERIAL_ORDER and not any(
            item.choice.source_code==OLD_IMPERIAL_ORDER for item in result):
        return
    pay=imperial_order_payment(v)
    for i,item in enumerate(result):
        if item.choice.action in ("yes","no"):
            result[i]=ScoredChoice(item.choice,{"imperial_order_optional_upkeep":
                1000 if (item.choice.action=="yes")==pay else -10000})


def prefer_equip_over_tribute(v,result,plan_intents=None):
    """Preserve a useful body and a normal summon if one legal equip
    provides at least the same immediate battle payoff.

    Only compare visible board states and the native legal equip actions.
    Do not cancel a stronger lethal tribute line, or a planned cleanup
    of borrowed monsters / Destiny Board slots.
    """
    from ai.early_rules import boosted, tribute_groups, beats, temporary_tribute
    from ai.kaiba_equip import usable_equips
    from ai.predictive import (initial, projected_battle, battle_restricted,
        equip_transition, remove_field, summon, EQUIPS)
    from ai.consequences import pendant_damage
    if (v.opponent_turn or v.battle_active or v.main_phase_2 or not v.battle_available
            or not v.normal_available or v.extra_tribute_slots or not v.opposing
            or any(not t.face_up or not t.card for t in v.opposing)
            or not result):
        return
    best=max(result,key=lambda x:x.score)
    c=best.choice
    if (c.action!="normal_summon" or not c.card or c.card.level<=4 or best.score<=0
            or c.card.code in BARRELS or c.card.code in (52675689,77585513,84636823)
            or best.contributions.get("destiny_clear_equipped_zone")
            or v.stolen_slots):
        return
    state=initial(v)
    if battle_restricted(state):return
    groups=tribute_groups(c.card,v)
    if not groups:return
    # Use the planned native group if one is known, otherwise the
    # cheapest legal group. Compare all eligible tribute groups below.
    before=projected_battle(state,rule_trades=True)
    if before.enemy_life<=0:return
    codes=set(usable_equips(v))
    # Stable, positive ATK boosts only. Megamorph may reverse after
    # inflicting damage, so leave that combination to the full planner.
    equips=[(i,x) for i,x in enumerate(result)
            if x.choice.action=="activate" and _code(x.choice) in codes
            and _code(x.choice)!=22046459 and EQUIPS.get(_code(x.choice),0)>0
            and x.score>-100000000 and not card_activation_state(x.choice,v)]
    if not equips:return
    tribute_results=[]
    for group in groups:
        slots=tuple(m.slot for m in group)
        if any(temporary_tribute(v,m) for m in group):return
        child=remove_field(state,slots)
        child=summon(child,boosted(c.card,v),True)
        if child is None:continue
        # The projection does not trigger native GY effects. Charge
        # any known opposing Pendant before comparing the battle.
        from dataclasses import replace
        child=replace(child,life=child.life-pendant_damage(v,slots))
        if child.life<=0:continue
        tribute_results.append(projected_battle(child,rule_trades=True))
        # Do not bypass a tribute+equip line that is an immediate win.
        new=next((m for m in child.own if m.slot not in {a.slot for a in state.own if a.slot not in slots}),None)
        if new is not None:
            for _,item in equips:
                t=projected_battle(equip_transition(child,_code(item.choice),new),rule_trades=True)
                if t.enemy_life<=0 and t.life>0:
                    tribute_results.append(t)
    if not tribute_results:return
    candidates=[]
    before_remaining={m.slot for m in before.opp}
    for i,item in equips:
        code=_code(item.choice)
        for body in state.own:
            if (not body.card or not body.face_up or not body.in_attack or body.cannot_attack
                    or body.effect_target_restricted or body.slot in v.stolen_slots):
                continue
            equipped=equip_transition(state,code,body)
            after=projected_battle(equipped,rule_trades=True)
            remaining={m.slot for m in after.opp}
            # Require the boost actually to solve a blocker, not just
            # decorate a monster that was already able to attack.
            if (not before_remaining-remaining or after.life<before.life
                    or after.life<=0 or not any(m.slot==body.slot for m in after.own)):
                continue
            if any(after.life<t.life or after.enemy_life>t.enemy_life
                   or not remaining.issubset({m.slot for m in t.opp})
                   or len(after.own)<len(t.own) for t in tribute_results):
                continue
            candidates.append((after.life,-after.enemy_life,-len(remaining),len(after.own),i,body.slot))
    if not candidates:return
    _,_,_,_,i,slot=max(candidates)
    item=result[i]
    result[i]=ScoredChoice(item.choice,{"equip_instead_of_unnecessary_tribute":best.score+1})
    if plan_intents is not None:
        plan_intents[item.choice.index]={"role":"equip","slot":slot,"opposing":False}


def public_battle_win(v):
    """Existing attack force can win, without a new card or paid effect.

    One visible lethal attack is enough even with unrelated unknown sets.
    Longer sequences must use a wholly public board. This is a tactical
    projection, not a guarantee against unknown hand effects.
    """
    from ai.predictive import (initial, projected_battle, battle_restricted,
        attack_step, possible_targets, ready_slots, morph_targets,
        metalmorph_slots, pendant_links, attack_cost)
    if v.opponent_turn or v.battle_active or v.main_phase_2 or not v.battle_available:
        return False
    if v.opposing_backrow:
        return False # Do not assume that a live/unknown backrow is harmless.
    s=initial(v)
    if battle_restricted(s) or s.deck<attack_cost(s):
        return False
    ready=ready_slots(s.own)
    for attacker in s.own:
        if attacker.slot not in ready or not attacker.card:continue
        for target in possible_targets(attacker,s.opp):
            if target is not None and (not target.face_up or not target.card or not target.in_attack):
                continue
            step=attack_step(s.own,s.opp,s.life,s.enemy_life,attacker,target,
                             morph_targets(s),s.own_battle_protected,metalmorph_slots(s),pendant_links(s))
            if step.life>0 and step.enemy_life<=0:return True
    if any(not m.face_up or not m.card for m in s.opp):
        return False
    battle=projected_battle(s,rule_trades=True)
    return battle.life>0 and battle.enemy_life<=0


def conserve_optional_lp(v,result):
    """Prefer a ready attack win to redundant paid development. Preserve
    paid outs and hand disruption when they really matter."""
    from ai.predictive import (CONFISCATION, DELINQUENT_DUO,
        CRITICAL_HAND_CARDS)
    from ai.early_rules import KURIBOH
    paid_hand={CONFISCATION,DELINQUENT_DUO}
    premature=70828912
    if v.opponent_turn or v.battle_active or not result:return
    paid=[i for i,x in enumerate(result) if x.choice.action=="activate"
          and _code(x.choice) in paid_hand|{premature} and x.score>0]
    if not paid:return
    known_defense=any(c.code==KURIBOH for c in v.known_opposing_hand)
    phase=next((i for i,x in enumerate(result) if x.choice.action=="battle_phase"),None)
    lethal=phase is not None and public_battle_win(v)
    declined=False
    for i in paid:
        item=result[i]
        code=_code(item.choice)
        if lethal and not known_defense:
            result[i]=ScoredChoice(item.choice,{"conserve_lp_ready_battle_win":-10000})
            declined=True
        elif code in paid_hand and v.life-1000<1500 and not any(
                c.code in CRITICAL_HAND_CARDS or c.code==KURIBOH for c in v.known_opposing_hand):
            # Recalculate after each payment. Do not spend most of the
            # remaining LP just to disrupt an unknown hand.
            result[i]=ScoredChoice(item.choice,{"preserve_lp_after_hand_cost":-10000})
    if declined and phase is not None:
        # Only outrank the declined payments, not good free effects.
        # The common monster pass can still prioritize Barrel/Megacyber.
        item=result[phase]
        result[phase]=ScoredChoice(item.choice,{"take_available_battle_win":max(item.score,1250)})

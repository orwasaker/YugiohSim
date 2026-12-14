"""Original Kaiba deck: flexible control and immediate fusion/beatdown lines.

Ancient Lamp's defensive use is primary. Native action availability is
authoritative; no hidden opposing card identities enter the scoring.
"""
from dataclasses import replace
from ai.observation import Monster
from ai.decks.beatdown import ScoredChoice
from ai.early_rules import (VOLUNTARY, boosted, beats, battle_out, target_stat,
                            projected_incoming, enemy_threat, is_flip, KURIBOH)
from ai.floodgates import from_view, card_activation_state
from ai.predictive import initial, projected_battle, battle_restricted, MESMERIC_CONTROL
from ai.kaiba_deck_destruction import crush_material_rank

LAMP=54912977
LA_JINN=97590747
TARGETS={"effect_target","select_toggle","select_card","attack_target"}
SANGAN=26202165

def crush_available(v):
    return not from_view(v).trap_negated and not from_view(v).trap_prohibited and (
        any(c.code in v.crush_card_codes for c in v.hand) or
        any(code in v.crush_card_codes for code in v.own_backrow))

def eligible_crush(c,v):
    # Printed ATK for hand/deck choices. Native legal cost choices decide
    # actual eligibility on the field, including buffs and reductions.
    return c is not None and crush_material_rank(c,v)>0

def redirect_rank(v,target,attacker=None):
    """Value battle between two monsters controlled by the opponent.

    Both sides' battle damage is paid by that opponent. Prefer proven
    removal and give extra value to removing an attacker still ready.
    """
    if attacker is None:
        attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    if target is None or (attacker is not None and target.slot==attacker.slot) or target.effect_target_restricted:
        return -10000
    if not attacker or not attacker.card:
        # A mandatory prompt can outlive the attack tracker. Rank only
        # public values rather than inventing the attacker's statistics.
        return 10+(target_stat(target) or 0)/100
    if target.card is None or not target.face_up:
        # Unknown DEF/effect: do not infer identity or guarantee a kill.
        return 25
    attack=attacker.card.attack
    defense=target_stat(target)
    if defense is None:
        return 25
    # Visible Metalmorph provides its offensive bonus against the new
    # target only; the engine supplies the final combat result.
    if not from_view(v).trap_negated:
        attack+=sum(code in (68540058,68540059) and enemy and slot==attacker.slot
                    for _,enemy,slot,code in v.equip_links)*target.card.attack//2
    delta=attack-defense
    lost=target.in_attack and delta<=0 and attack>=0 and not attacker.battle_protection
    removed=delta>0 or target.in_attack and delta==0 and attack>0
    removed=removed and not target.battle_protection
    if attacker.slot in target.protected_against:
        removed=False
    damage=abs(delta) if target.in_attack else max(0,-delta)
    if damage>=v.opposing_life:
        return 20000
    def worth(m):
        return 180+max(m.card.attack,m.card.defense*.65)/12 if m.card else 80
    score=40+damage/12
    if lost:score+=worth(attacker)
    if removed:
        score+=worth(target)
        if target.in_attack and not target.cannot_attack and target.slot not in v.opposing_attacked_slots:
            score+=100+target.card.attack/20
    # Keeping a vulnerable lamp face-up is not automatically worthwhile
    # if neither enemy monster is destroyed or damaged.
    return score

def redirect_value(v):
    if from_view(v).monster_negated:
        return -10000
    attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    lamp=next((m for m in v.own if m.slot==v.incoming_target_slot and m.card and m.card.code==LAMP),None)
    if not attacker or not attacker.card or not lamp or lamp.disabled:
        # Native optional trigger proves the relevant attack if older
        # snapshots lost its target; don't read hidden opponent identities.
        return 850 if len(v.opposing)>=2 else -10000
    best=max((redirect_rank(v,t,attacker) for t in v.opposing),default=-10000)
    if best<0:return -10000
    would_lose=attacker.card.attack>lamp.card.defense and not lamp.battle_protection
    return 1000+min(best,500)/10 if would_lose or best>=100 else -10000

def lamp_set_rank(v):
    if from_view(v).monster_negated:
        return 65
    if len(v.opposing)>=2:
        # Two opponents' monsters make the attack-redirection effect live.
        return 245
    if len(v.opposing)==1:
        return 75
    # A single fresh Normal Summon next turn would switch the effect off.
    # Retain Lamp if another useful monster can be deployed; fallback wall
    # is still possible when it is our only sensible defense.
    return 20

def lamp_offensive_lethal(v,lamp):
    """Only override the defensive preference for a concrete immediate win."""
    if not v.battle_available or not v.normal_available or len(v.own)>3 or any(t.card is None for t in v.opposing):
        return False
    if from_view(v).monster_negated or projected_battle(initial(v),rule_trades=True).enemy_life<=0:
        return False
    genies=tuple(c for c in v.hand if c.code==LA_JINN)
    if not genies:return False
    row=list(v.own)
    for c in (lamp,)+genies:
        slot=next((i for i in range(5) if all(m.slot!=i for m in row)),None)
        if slot is None:break
        row.append(Monster(slot,boosted(c,v),True,True))
    return projected_battle(initial(replace(v,own=tuple(row),normal_available=False)),rule_trades=True).enemy_life<=0

def mesmeric_rank(v):
    # Keep the existing weak-attack/strong-own-monster rule, and cover a
    # visible DEF monster whose next-turn manual switch is dangerous.
    # Wait until MP2 when there is a usable Battle Phase; re-evaluate
    # surviving monsters then. If attacks are unavailable, MP1 is fine.
    if v.opponent_turn or from_view(v).spell_negated or from_view(v).spell_prohibited:
        return -10000
    if (not v.main_phase_2 and v.battle_available and not battle_restricted(initial(v))
            and any(m.card and m.face_up and m.in_attack and not m.cannot_attack for m in v.own)):
        return -10000
    row=v.opposing
    strong=max((m.card.attack for m in v.own if m.card and m.face_up and m.in_attack and not m.cannot_attack),default=0)
    weak=any(m.card and m.face_up and m.in_attack and not m.cannot_change_position
             and m.card.attack<=2200 and m.card.attack<strong for m in row)
    dangerous_def=any(m.card and m.face_up and not m.in_attack and not m.cannot_change_position
                      and not m.cannot_attack and m.card.attack>max(strong,1500) for m in row)
    if dangerous_def:return 105
    # Locking weaker monsters in ATK is of little use if another
    # already-active opposing attacker dominates the board.
    dominant_enemy=any(m.card and m.face_up and m.in_attack and not m.cannot_attack
                       and m.card.attack>=strong for m in row)
    if strong>2200 and weak and not dominant_enemy:return 45
    return -10000

def search_bonus(v,card):
    if not card:return 0
    if crush_available(v) and eligible_crush(card,v):
        # Reuse the generic crush preference and give this deck an
        # explicit tactical bonus; never assume a future copy of Virus.
        return 300+(80 if card.code==SANGAN else 0)
    from ai.kaiba_fusion import search_bonus as fusion_bonus
    return fusion_bonus(v,card)

def shared_original_preferences(v,result,profile=None):
    optional=any(i.choice.action in VOLUNTARY for i in result)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        reason="ancient_lamp_defensive_policy"
        if item.score<=-100000000:
            continue
        if code==LAMP and a=="set_monster":
            value=lamp_set_rank(v)
            if not v.opposing and v.own:
                # The current board already supplies a blocker. Keep the
                # conditional redirect for a turn with actual enemy bodies.
                value=-10000
            elif not v.opposing:
                # Still allow Lamp as a last available opening blocker.
                alternatives=[j.score for j in result if j.choice.action in ("normal_summon","set_monster")
                              and j.choice.card and j.choice.card.code!=LAMP and j.score>0]
                if alternatives:value=min(value,max(alternatives)-1)
        elif code==LAMP and a=="normal_summon":
            value=1200 if lamp_offensive_lethal(v,c.card) else -10000
        elif code==LAMP and a=="reposition":
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m and not m.face_up:
                # Preserve the hidden redirect rather than flip for a
                # speculative extra attacker. The native special summon
                # effect is used once the lamp is naturally face-up.
                value=-10000
        elif code==LAMP and a in ("activate","chain"):
            if v.opponent_turn or v.battle_active:
                value=redirect_value(v)
            else:
                value=1000 if len(v.own)<5 and any(h.code==LA_JINN for h in v.hand) and not card_activation_state(c,v) else -10000
            reason="ancient_lamp_effect"
        elif a in ("yes","no") and (c.source_code==LAMP or v.effect_code==LAMP):
            wanted=redirect_value(v)>0 if v.opponent_turn or v.battle_active else any(h.code==LA_JINN for h in v.hand) and len(v.own)<5
            value=1000 if (a=="yes")==bool(wanted) else -10000
            reason="ancient_lamp_optional_effect"
        elif v.effect_code==LAMP and a in TARGETS and c.target_zone==4:
            target=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=redirect_rank(v,target)
            reason="ancient_lamp_redirect_target"
        elif v.effect_code==LAMP and code==LA_JINN and a in ("summon_attack","summon_defense"):
            # Prefer immediate pressure if viable; hide in DEF only where
            # that avoids damage with no usable attack on a stronger field.
            defensive=enemy_threat(v)>boosted(c.card,v).attack and not any(
                beats(boosted(c.card,v).attack,t) for t in v.opposing)
            value=100 if (a=="summon_defense")==defensive else 0
            reason="ancient_lamp_genie_position"
        elif code==MESMERIC_CONTROL and a=="activate" and optional:
            value=-10000 if card_activation_state(c,v) else mesmeric_rank(v)
            reason="mesmeric_control_public_position_lock"
        elif profile=="kaiba_gensaku" and a in ("normal_summon","set_monster") and eligible_crush(c.card,v) and crush_available(v):
            # One suitable body is sufficient. Do not waste the normal
            # placement on another weak monster if a cost is already ready.
            if not any(m.card and eligible_crush(m.card,v) for m in v.own):
                if a=="set_monster":
                    value=max(item.score,270 if code==SANGAN else 245)
                elif code==SANGAN and not v.opposing:
                    value=max(item.score,235)
                reason="prepare_actual_crush_card_cost"
        if value is not None:
            result[i]=ScoredChoice(c,{reason:value})

def score_choices(v,choices,plan_intents=None):
    # Reuse the fusion pilot (it inherits Blue-Eyes and base card rules).
    from ai.kaiba_fusion import score_choices as inherited
    result=inherited(v,choices,plan_intents)
    shared_original_preferences(v,result,profile="kaiba_gensaku")
    return result

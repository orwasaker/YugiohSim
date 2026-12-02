"""Set KK additions, shared by early pilots.

All projections use legal/native actions, known monsters, and public
continuous restrictions. Unknown set cards are not inspected.
"""
from dataclasses import replace
from ai.early_rules import (DARK_HOLE,FISSURE,REINFORCEMENTS,RAIGEKI,TRAP_HOLE,
    DANGEROUS,FLIP_REMOVAL,removable,has_out,boosted,enemy_threat,
    projected_incoming,material_cost,spell_ready,offensive_upper_hand,
    wall_holds,beats,is_flip,EXODIA,KURIBOH)
from ai.early_defense import defensive_out,pending_removed
from ai.floodgates import from_view,card_activation_state


def _lethal(v,remaining,own=None):
    if not v.battle_available or any(m.card is None for m in remaining):
        return False
    from ai.decks.yugi_set1 import clear_lethal
    board=replace(v,own=v.own if own is None else tuple(own))
    return clear_lethal(board,tuple(remaining))


def fissure_targets(v):
    # Fissure is non-targeting and selects the lowest current ATK,
    # including a face-up defender. An immune minimum is not skipped.
    face=tuple(m for m in v.opposing if m.face_up and m.card)
    if not face:
        return ()
    lowest=min(m.card.attack for m in face)
    return tuple(m for m in face if m.card.attack==lowest)


def fissure_value(v):
    targets=fissure_targets(v)
    if not targets or not all(removable(m,False) for m in targets):
        return -10000
    values=[]
    for target in targets:
        remaining=tuple(m for m in v.opposing if m!=target)
        if _lethal(v,remaining) and not _lethal(v,v.opposing):
            values.append(970); continue
        if projected_incoming(v)>=v.life and projected_incoming(v,excluded=(target.slot,))<v.life:
            values.append(930); continue
        # Removing a live dangerous effect or an otherwise unanswered
        # monster is meaningful; cheaply beatable monsters are not.
        other_out=has_out(v,target,include_delayed=False,exclude=(FISSURE,RAIGEKI,DARK_HOLE))
        dangerous=target.card.code in DANGEROUS and not target.disabled and not from_view(v).monster_negated
        if dangerous and not other_out:
            values.append(865); continue
        if other_out or defensive_out(v,target,exclude=(FISSURE,RAIGEKI,DARK_HOLE),include_delayed=True):
            values.append(-10000); continue
        # In MP1, clearing a weak minimum while a stronger threat survives
        # is wasteful; battle can remove the minimum first.
        if any(m.face_up and m.card and m.card.attack>target.card.attack and
               not has_out(v,m,False,(FISSURE,RAIGEKI,DARK_HOLE)) for m in remaining):
            values.append(-10000); continue
        values.append(865 if len(v.opposing)==1 else 790)
    # A tie must not rely on an unconfirmed favorable choice.
    return min(values)


def dark_hole_value(v):
    from ai.predictive import combat_value
    victims=tuple(m for m in v.opposing if removable(m,False) and not pending_removed(v,m))
    losses=tuple(m for m in v.own if removable(m,False))
    if not victims:
        return -10000
    survivors=tuple(m for m in v.opposing if m not in victims)
    own=tuple(m for m in v.own if m not in losses)
    after=replace(v,own=own,opposing=survivors)
    emergency=projected_incoming(v)>=v.life and projected_incoming(after)<v.life
    lethal=_lethal(v,survivors,own) and not _lethal(v,v.opposing)
    if emergency or lethal:
        return 940 if emergency else 970
    if v.main_phase_2 and len(v.opposing)==1:
        return -10000
    if len(victims)==1 and spell_ready(FISSURE,v) and fissure_value(v)>0 and victims[0] in fissure_targets(v):
        return -10000
    if losses and spell_ready(RAIGEKI,v):
        return -10000
    if len(victims)==1 and (victims[0].card is None or defensive_out(v,victims[0],exclude=(DARK_HOLE,RAIGEKI,FISSURE),include_delayed=True)):
        return -10000
    def own_value(m):
        if m.slot in v.stolen_slots:
            return 0
        if m.card and is_flip(m.card,v) and m.face_up:
            return .7
        return combat_value(m)
    # Unknown set cards cannot be counted as full-value threats merely
    # because Dark Hole would destroy them. Preserve an effective wall
    # when the known opposing row cannot overcome it or our other bodies.
    valuable_losses=tuple(m for m in losses if own_value(m)>1.0)
    known=tuple(m for m in v.opposing if m.face_up and m.card)
    attackers=tuple(m for m in known if not m.cannot_attack and
                    (m.in_attack or not m.cannot_change_position))
    threat=max((m.card.attack for m in attackers),default=0)
    def current_card(m):
        return m.card if m.face_up else boosted(m.card,v)
    walls=tuple(m for m in valuable_losses if m.card and not m.in_attack and
                current_card(m).defense>=threat)
    exposed=any(m.card and m.in_attack and m.card.attack<threat and not m.battle_protection
                for m in v.own)
    dangerous=any(m.card.code in DANGEROUS and not m.disabled and not from_view(v).monster_negated
                  for m in known if m in victims)
    if walls and not exposed and not dangerous:
        return -10000
    # A dominant attacker can clear weaker monsters over successive
    # battles. Do not trade it away merely because there are two or
    # more enemies. Compare their current battle stats and potential
    # attack position, not just their number or printed ATK.
    dominant=any(m.card and m.face_up and m.in_attack and not m.cannot_attack
                 and all(t.face_up and t.card and
                         not t.battle_target_restricted and
                         beats(m.card.attack,t,m.slot) and
                         (t.cannot_attack or t.card.attack<m.card.attack)
                         for t in v.opposing)
                 for m in valuable_losses)
    if dominant and not exposed and not dangerous:
        return -10000
    # Several retained attackers may also clear the whole known row
    # safely in the current Battle Phase.
    if valuable_losses and v.battle_available and not dangerous and all(t.face_up and t.card for t in v.opposing):
        from ai.predictive import initial, projected_battle
        result=projected_battle(initial(v),rule_trades=True)
        if not result.opp and result.life>=v.life and all(
                any(n.slot==m.slot for n in result.own) for m in valuable_losses):
            return -10000
    cost=sum(own_value(m) for m in losses)
    gain=sum(combat_value(m)*(.35 if valuable_losses and (not m.face_up or m.card is None) else 1.0)
             for m in victims)
    if gain<=cost+1.25 or projected_incoming(after)>projected_incoming(v):
        return -10000
    if losses and offensive_upper_hand(v) and all(m.card and m.card.attack<1700 for m in victims):
        return -10000
    return 840 if len(victims)>=2 else 780


def reinforcement_count(v):
    r=from_view(v)
    if r.trap_negated or r.trap_prohibited:
        return 0
    return min(2,v.ready_trap_codes.count(REINFORCEMENTS))


def reinforcement_target_slot(v):
    return v.incoming_target_slot if v.opponent_turn else v.own_attacker_slot


def boost_needed(v,own,enemy,available,pending=0,defending=False):
    """Minimum additional copies for a meaningful combat result.

    Do not boost an already winning matchup except for immediate lethal.
    A defending monster must be in attack position: this is not a DEF boost.
    """
    if not own or not own.card or not own.face_up or not own.in_attack or available<=0:
        return 0
    atk=own.card.attack+500*pending
    if enemy is None:
        if not defending and not own.cannot_direct_attack and not v.opposing_battle_protected:
            return next((n for n in range(1,available+1) if atk<v.opposing_life<=atk+500*n),0)
        return 0
    if not enemy.card or not enemy.face_up or pending_removed(v,enemy):
        return 0
    stat=enemy.card.attack if enemy.in_attack or defending else enemy.card.defense
    if not defending and v.opposing_battle_protected:
        return 0
    # Battle damage in either direction when both are in attack position.
    if enemy.in_attack and not v.opposing_battle_protected:
        lethal=next((n for n in range(1,available+1) if
                     max(0,atk-stat)<v.opposing_life<=max(0,atk+500*n-stat)),0)
        if lethal:
            return lethal
    if atk>stat:
        return 0
    can_destroy=not enemy.battle_protection and own.slot not in enemy.protected_against
    if can_destroy:
        win=next((n for n in range(1,available+1) if atk+500*n>stat),0)
        # Two cards for one ordinary small monster isn't a good exchange.
        if win and (win==1 or stat>=2300 or enemy.card.code in DANGEROUS):
            return win
        # A tie in attack position is useful only for expendable monsters
        # or genuine emergency trades.
        tie=next((n for n in range(1,available+1) if atk+500*n==stat),0)
        if tie and (defending or enemy.in_attack) and (own.slot in v.stolen_slots or
                (own.card.code in FLIP_REMOVAL and own.face_up) or
                (stat>=2500 and stat-atk>=v.life and not v.own_battle_protected)):
            return tie
    # Even without a kill, reducing otherwise lethal battle damage is useful.
    if not v.own_battle_protected:
        if stat-atk>=v.life:
            return next((n for n in range(1,available+1) if stat-atk-500*n<v.life),0)
    return 0


def reinforcement_worth(v):
    if not v.battle_active or not v.damage_step or v.battle_damage_resolved:
        return False
    pending=sum(not enemy and code==REINFORCEMENTS for enemy,_,_,code in v.chain_sources)
    own=next((m for m in v.own if m.slot==reinforcement_target_slot(v)),None)
    other_slot=v.incoming_attacker_slot if v.opponent_turn else v.own_attack_target_slot
    enemy=next((m for m in v.opposing if m.slot==other_slot),None)
    if v.opponent_turn and enemy is None:
        return False
    # The current legal activation is available even if a test fixture
    # has not populated ready_trap_codes.
    r=from_view(v)
    if r.trap_negated or r.trap_prohibited:
        return False
    return bool(boost_needed(v,own,enemy,max(1,reinforcement_count(v)),pending,v.opponent_turn))


def reinforcement_attack_scores(v,choices):
    """Bounded tactical lookahead: test at most two boosts on one attacker.
    Real activation still waits for the Damage Step and actual public stats.
    """
    from ai.predictive import battle_choice_values,initial,battle_restricted
    count=reinforcement_count(v)
    if not count or v.opponent_turn or v.main_phase_2 or battle_restricted(initial(v)):
        return {}
    attack_choices=tuple(c for c in choices if c.action in ("attack","attack_target","battle_phase"))
    if not attack_choices:
        return {}
    result={}
    for m in v.own:
        if not m.card or not m.face_up or not m.in_attack or m.cannot_attack:
            continue
        relevant=tuple(c for c in attack_choices if c.action=="battle_phase" or
                       c.action=="attack" and c.slot==m.slot or
                       c.action=="attack_target" and (v.attacking and v.attacking.slot==m.slot or v.own_attacker_slot==m.slot))
        if not relevant:
            continue
        if v.battle_ready_slots is not None and m.slot not in v.battle_ready_slots and not any(c.action=="attack_target" for c in relevant):
            continue
        targets=tuple(t for t in v.opposing if t.face_up and t.card)
        if not v.opposing:
            targets=(None,)
        for n in range(1,count+1):
            eligible=tuple(t for t in targets if boost_needed(v,m,t,count)==n)
            if not eligible:
                continue
            legal=tuple(c for c in relevant if c.action!="attack_target" or any(t and t.slot==c.slot for t in eligible))
            if not legal:
                continue
            changed=replace(m,card=replace(m.card,attack=m.card.attack+500*n))
            child=replace(v,own=tuple(changed if a.slot==m.slot else a for a in v.own),
                          attacking=changed if v.attacking and v.attacking.slot==m.slot else v.attacking)
            # Keep all legal remaining attackers in the rollout, not
            # just the proposed boosted attacker.
            scores=battle_choice_values(child,attack_choices,rule_trades=True)
            for c in legal:
                score=scores.get(c.index,-10000)-12*n
                if score>0:
                    result[c.index]=max(result.get(c.index,0),score)
    return result

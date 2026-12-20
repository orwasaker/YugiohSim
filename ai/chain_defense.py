"""Coordinate optional defensive activations using public chain commitments.

A committed target is not an already-resolved effect. A subsequent enemy
response may invalidate an earlier defense; the engine's observation
excludes challenged links rather than assuming they will resolve.
"""
from ai.monster_value_policy import SINGLE_MONSTER_LOCKS
from ai.floodgates import from_view, card_activation_state

RINGS=frozenset({511000824,511000825,83555666})
HISTORICAL_RINGS=RINGS-{83555666}
TRAP_HOLE=4206964
TORRENTIAL_TRIBUTE=53582587
MIRROR_FORCE=44095762
NEGATE_ATTACK=14315573
WABOKU=12607053
ROAR=36361633
# Single-target monster effects also commit their native selected slots.
# Bounce counts as removal from the board, not literal destruction.
MONSTER_REMOVALS=frozenset({54652250,7089711,93920745})
# Coin-toss removal is not a guaranteed commitment.
TRACKED_TARGETS=SINGLE_MONSTER_LOCKS|RINGS|{TRAP_HOLE}|MONSTER_REMOVALS
ATTACK_STOPS={NEGATE_ATTACK,WABOKU,ROAR}

def code_of(c):
    return c.card.code if c.card else c.source_code

def pending_links(v):
    if v.pending_defensive_links is not None:
        return v.pending_defensive_links
    # Backward compatibility: only infer targets already recorded, never
    # assume a Ring target from ATK or a random monster on the board.
    return tuple((code,tuple((True,s) for s in v.pending_attack_lock_slots)
                  if code in SINGLE_MONSTER_LOCKS else
                  ((True,v.opposing_normal_summon_slot),)
                  if code==TRAP_HOLE and v.opposing_normal_summon_slot is not None else ())
                 for enemy,_,_,code in v.chain_sources if not enemy)

def destroys(v,code,targets=()):
    row={m.slot:m for m in v.opposing}
    if code in RINGS|{TRAP_HOLE}|MONSTER_REMOVALS:
        return {s for enemy,s in targets if enemy and s in row and
                (code in (7089711,93920745) or not row[s].effect_protection)}
    if code==MIRROR_FORCE:
        return {m.slot for m in v.opposing if m.face_up and m.in_attack and not m.effect_protection}
    if code in v.crush_card_codes:
        # Only publicly confirmed face-up monsters meeting the threshold.
        return {m.slot for m in v.opposing if m.face_up and m.card and
                m.card.attack>=1500 and not m.effect_protection}
    return set()

def winning_ring(v,code,targets):
    if code not in HISTORICAL_RINGS:
        return set()
    result=set()
    for enemy,slot in targets:
        m=next((m for m in (v.opposing if enemy else v.own) if m.slot==slot),None)
        if m and m.card and not m.effect_protection and v.opposing_life<=m.card.attack<v.life:
            result.add((enemy,slot))
    return result

def coordinate(v,ranked):
    """Return final score adjustments, after specialist/continuation bonuses."""
    from ai.early_defense import circle_rank, incoming_damage, pronged_exchange
    from ai.early_rules import TWO_PRONGED
    from ai.kaiba_blueeyes import ring_rank
    r=from_view(v)
    if r.trap_negated or r.trap_prohibited:
        return {}
    if not any(x.choice.action in ("pass_chain","no","end_phase","battle_phase","main_phase_2","cancel_selection") for x in ranked):
        return {}
    pending=pending_links(v)
    removed=set()
    locked=set()
    win_targets=set()
    ring_targets=set()
    for code,targets in pending:
        removed.update(destroys(v,code,targets))
        if code in SINGLE_MONSTER_LOCKS:
            locked.update(s for enemy,s in targets if enemy)
        if code in RINGS:
            ring_targets.update((enemy,s) for enemy,s in targets)
            win_targets.update(winning_ring(v,code,targets))
    removed.update(v.pronged_reserved_enemy)
    codes={code for code,_ in pending}
    covered=removed|locked
    attackers={m.slot for m in v.opposing if m.face_up and m.in_attack and m.card
               and (not m.cannot_attack or m.slot==v.incoming_attacker_slot)
               and (m.slot not in v.opposing_attacked_slots or m.slot==v.incoming_attacker_slot)}
    current=v.incoming_attacker_slot
    full_stop=bool(codes&{NEGATE_ATTACK,WABOKU})
    lethal=(v.opponent_turn and v.battle_active and current is not None
            and not v.own_battle_protected and incoming_damage(v)>=v.life)
    out={}
    options={}
    def veto(i,reason):
        out[i]=(-10000000,reason)
    for i,item in enumerate(ranked):
        c=item.choice
        code=code_of(c)
        if c.action not in ("activate","chain") or item.score<=-100000000 or card_activation_state(c,v):
            continue
        if code not in TRACKED_TARGETS|ATTACK_STOPS|{MIRROR_FORCE,TWO_PRONGED}|set(v.crush_card_codes):
            continue
        # Torrential Tribute already destroys every monster on the field as
        # part of the same chain. Trap Hole's summon trigger can remain
        # technically selectable, but chaining it afterward is redundant and
        # wastes the trap.
        if code == TRAP_HOLE and any(link_code == TORRENTIAL_TRIBUTE for link_code, _ in pending):
            veto(i, "trap_hole_redundant_after_torrential")
            continue
        # Determine actual intended scope. Ring may choose between several
        # monsters; only the positively ranked, preferred target is relevant.
        targets=set()
        winning=False
        if code==TWO_PRONGED:
            if win_targets or not pronged_exchange(v):
                veto(i,"avoid_redundant_pronged_removal")
            continue
        if code==TRAP_HOLE:
            if v.opposing_normal_summon_slot is not None:
                targets={(True,v.opposing_normal_summon_slot)}
        elif code in RINGS:
            candidates=[(ring_rank(m,v,code),m) for m in v.opposing]
            candidates=[(score,m) for score,m in candidates if score>0]
            if candidates:
                _,m=max(candidates,key=lambda x:(x[0],x[1].card.attack,-x[1].slot))
                targets={(True,m.slot)}
                winning=bool(winning_ring(v,code,targets))
        elif code in SINGLE_MONSTER_LOCKS:
            candidates=[(circle_rank(m,v,code),m) for m in v.opposing]
            candidates=[(score,m) for score,m in candidates if score>0 and m.slot not in removed]
            if candidates:
                _,m=max(candidates,key=lambda x:(x[0],x[1].card.attack,-x[1].slot))
                targets={(True,m.slot)}
            elif removed:
                veto(i,"lock_target_already_committed_for_removal")
                continue
        destruction=destroys(v,code,targets)
        if win_targets:
            # Nothing in this defensive registry improves an already
            # winning Ring. In particular never destroy its target first.
            veto(i,"preserve_pending_winning_ring")
            continue
        if code in ATTACK_STOPS:
            if code in codes or NEGATE_ATTACK in codes or (code!=NEGATE_ATTACK and WABOKU in codes):
                veto(i,"duplicate_battle_defense")
                continue
            if (current is not None and current in covered and attackers<=covered
                    or current is None and attackers and attackers<=covered):
                veto(i,"battle_threats_already_covered")
                continue
            if code==ROAR and attackers-{current}<=covered and pending:
                veto(i,"remaining_attacks_already_covered")
                continue
        if code in SINGLE_MONSTER_LOCKS and targets:
            slot=next(iter(targets))[1]
            if slot in covered or full_stop:
                veto(i,"lock_threat_already_covered")
                continue
        if code in RINGS and targets:
            slot=next(iter(targets))[1]
            if (slot in removed or slot in locked) and not winning:
                veto(i,"ring_target_already_covered")
                continue
            if lethal and full_stop and not winning and next(m for m in v.opposing if m.slot==slot).card.attack>=v.life:
                veto(i,"unnecessary_ring_draw")
                continue
        if code in {TRAP_HOLE,MIRROR_FORCE}|set(v.crush_card_codes):
            if destruction and destruction<=removed:
                veto(i,"duplicate_monster_removal")
                continue
            # Once committed, do not replace a Ring's damage with another
            # destruction effect unless removing an additional lethal attacker
            # is actually necessary. Winning Ring was handled above.
            if ring_targets.intersection((True,s) for s in destruction):
                if not (lethal and current in destruction-removed):
                    veto(i,"preserve_pending_ring_damage")
                    continue
        if item.score>0:
            options[i]=(code,targets,destruction,winning)
    # Choose lasting removal over a temporary lock when both are positively
    # evaluated legal choices addressing the same monster. A winning Ring
    # always precedes competing removal. Do not invent an unavailable trap.
    for i,(code,targets,destruction,winning) in options.items():
        if winning:
            best=max((ranked[j].score for j,(k,_,_,_) in options.items() if j!=i),default=0)
            out[i]=(max(ranked[i].score,best+1),"prefer_immediate_ring_win")
            continue
        if code not in SINGLE_MONSTER_LOCKS|ATTACK_STOPS:
            continue
        relevant={s for enemy,s in targets if enemy} if code in SINGLE_MONSTER_LOCKS else attackers
        if not relevant:
            continue
        for j,(other,_,removed_by_other,other_win) in options.items():
            if j==i or other_win or not relevant<=removed_by_other:
                continue
            # A battle phase ending trap can protect against other attackers;
            # don't replace it with a removal which leaves those uncovered.
            if code in ATTACK_STOPS and not attackers<=removed_by_other|covered:
                continue
            current_score=out.get(j,(ranked[j].score,""))[0]
            out[j]=(max(current_score,ranked[i].score+1),"prefer_permanent_defensive_removal")
    return out

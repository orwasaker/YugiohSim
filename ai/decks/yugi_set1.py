"""Explicit Yugi Set #1 pilot; shared combat calculations, no generic planner."""
from dataclasses import replace
from ai.observation import Monster
from ai.decks.beatdown import score_choices as combat_scores, ScoredChoice
from ai.early_rules import *
from ai.early_fusion import POLY, fusion_options, fusion_intent, supplied_fusion
from ai.early_defense import simple_lp_value, kuriboh_worth, circle_worth, circle_rank, defensive_out, pronged_exchange, card_destruction_value, waboku_worth, pending_removed
from ai.predictive import initial, projected_battle, battle_restricted, battle_choice_values, harmful_borrowed_flip
from ai.early_kk import dark_hole_value, fissure_value, reinforcement_worth, reinforcement_target_slot


def free_slot(v):
    return next((i for i in range(5) if all(m.slot != i for m in v.own)), None)


def can_attack_now(v):
    return v.battle_available and not battle_restricted(initial(v))


def direct_power(v):
    if not can_attack_now(v):
        return 0
    return sum(m.card.attack for m in v.own if m.card and m.face_up and m.in_attack
               and not m.cannot_attack and not m.cannot_direct_attack)


def clear_lethal(v, remaining):
    if not can_attack_now(v) or any(m.card is None for m in remaining):
        return False
    board = replace(v, opposing=tuple(remaining))
    if projected_battle(initial(board), rule_trades=True).enemy_life <= 0:
        return True
    for card, group in possible_normals(board):
        row = tuple(m for m in board.own if m not in group)
        slot = next((i for i in range(5) if all(m.slot != i for m in row)), None)
        if slot is not None and projected_battle(initial(replace(board, own=row + (
                Monster(slot, card, True, True),), normal_available=False)), rule_trades=True).enemy_life <= 0:
            return True
    return False


def revival_body_rank(card, v, board, *, similar=False, attack_only=False):
    """Same tactical scale for a revived body and its actual fusion result."""
    if can_attack_now(v) and not clear_lethal(v, v.opposing) and clear_lethal(board, v.opposing):
        return 900 + card.attack / 100
    strong_targets = [m for m in v.opposing if beats(card.attack, m) and not battle_out(v, m, include_hand=False)]
    if strong_targets and can_attack_now(v) and not similar:
        return (300 + max((target_stat(t) or 0) for t in strong_targets) / 100
                + card.attack/1000 + card.defense/100000 + len(strong_targets)*.1)
    if card.attack >= max(1500, enemy_threat(v)) and not similar:
        return 170 + card.attack / 100
    # A DEF stat alone is not a reason to spend revival. Require an
    # actual improvement against visible pressure, not a weak opposing
    # monster that our existing attackers already handle.
    threat=enemy_threat(v)
    if threat and not similar and not wall_holds(v):
        row=board.own if attack_only else tuple(
            replace(m,in_attack=False) if m.slot==free_slot(v) else m for m in board.own)
        defense_board=replace(board,own=row)
        if ((card.attack if attack_only else card.defense)>=threat
                and projected_incoming(defense_board)<projected_incoming(v)):
            return 130+card.defense/100
    return -1



def wall_revival_trade(c, v, *, attack_only=False):
    """Minimum opposing card loss required to clear a revived DEF Wall.

    None means no known attacker can clear it. Zero means the opponent
    has a reusable free out; positive values count opponent-owned attached
    cards and normal tribute requirements, not the lost Normal Summon.
    Current visible ATK includes field/continuous boosts automatically.
    """
    wall=boosted(c,v)
    threshold=wall.attack if attack_only else wall.defense
    # A temporarily borrowed monster returns to the enemy at End Phase.
    row=[(m,True) for m in v.opposing]
    row.extend((m,False) for m in v.own if temporary_tribute(v,m))
    costs=[]
    for m,enemy in row:
        if not m.face_up or not m.card:
            continue
        if enemy and (m.cannot_attack or not m.in_attack and m.cannot_change_position):
            continue
        if m.card.attack<=threshold:
            continue
        tribute=0 if m.card.level<=4 else 1 if m.card.level<=6 else 2
        # A special summon may not require tributes on its next summon.
        if dict(v.card_types).get(m.card.code,0)&SPECIAL:
            tribute=0
        attached=sum(source_enemy and target_enemy==enemy and slot==m.slot
                     for source_enemy,target_enemy,slot,_ in v.equip_links)
        costs.append(tribute+attached)
    # A previously confirmed hand monster can also be the cheaper out.
    # Do not speculate about unknown cards or the next draw.
    for h in v.known_opposing_hand:
        if h.level<=4 and normal_monster(h,v) and boosted(h,v).attack>threshold:
            costs.append(0)
    return min(costs,default=None)


def wall_revival_rank(c,v, *, attack_only=False):
    """Revive Wall for an actual resource tax or necessary defense."""
    if from_view(v).monster_negated:
        return -1
    trade=wall_revival_trade(c,v,attack_only=attack_only)
    if attack_only:
        # Premature Burial cannot supply a DEF-position wall. Account for
        # the weaker ATK threshold and the actual incoming damage before
        # accepting a worthwhile bounce exchange.
        slot=free_slot(v)
        if slot is None:return -1
        board=replace(v,own=v.own+(Monster(slot,boosted(c,v),True,True),))
        if projected_incoming(board)>=v.life:return -1
    if trade==0:
        return -1
    if trade is not None:
        return 175+35*trade
    # No known out: Wall may hold against current public attackers.
    # Do not spend Reborn just to add an idle wall to an empty field.
    if not attack_only and enemy_threat(v) and not wall_holds(v):
        return 145+boosted(c,v).defense/100
    return -1


def revive_rank(c, v, *, attack_only=False):
    if c is None or len(v.own) >= 5:
        return -1
    if v.exodia_possible and c.code in EXODIA:
        return -1
    card = boosted(c, v)
    slot=free_slot(v)
    # Only a Normal/Tribute Summon still available THIS turn qualifies.
    followup=v.normal_available and revival_tribute_followup(v,c)
    board=replace(v,own=v.own+(Monster(slot,card,True,True),))
    if c.code==WALL_OF_ILLUSION:
        direct=wall_revival_rank(c,v,attack_only=attack_only)
        if followup:
            direct=max(direct,110+card.attack/100)
    elif c.code==KURIBOH:
        # A face-up Kuriboh cannot use its hand effect.
        direct=110 if followup else -1
        if can_attack_now(v) and not clear_lethal(v,v.opposing) and clear_lethal(board,v.opposing):
            direct=900+card.attack/100
    elif c.code==54912977:
        # Ancient Lamp's attack-redirection effect requires it to have
        # been face-down when attacked. A face-up revival cannot supply
        # that effect. Demand a concrete same-turn use, not a cheap wall
        # or a hypothetical La Jinn draw next turn.
        direct=110+card.attack/100 if followup else -1
        if can_attack_now(v) and not clear_lethal(v,v.opposing) and clear_lethal(board,v.opposing):
            direct=max(direct,900+card.attack/100)
        if len(v.own)<=3 and not from_view(v).monster_negated and any(h.code==97590747 for h in v.hand):
            direct=max(direct,240)
        if projected_incoming(v)>=v.life:
            defense=replace(v,own=v.own+(Monster(slot,card,True,False),))
            if (projected_incoming(board) if attack_only else min(
                    projected_incoming(board),projected_incoming(defense)))<v.life:
                direct=max(direct,100+card.defense/100)
    else:
        # Reviving a FLIP monster face-up does not trigger its FLIP effect.
        # Evaluate its actual body just like a Normal Monster. A separate
        # usable effect, e.g. Ancient Lamp summoning La Jinn, is independent.
        similar=any(n.attack>=card.attack and n.defense>=card.defense*.75 and not group
                    for n,group in possible_normals(v))
        direct=revival_body_rank(card,v,board,similar=similar,attack_only=attack_only)
        if followup and direct<300:
            direct=max(direct,110+card.attack/100)
        if direct<=0 and projected_incoming(v)>=v.life:
            # Even a weak body can be worth a revival to avoid a concrete
            # otherwise lethal attack. Monster Reborn can use either position.
            defense=replace(v,own=v.own+(Monster(slot,card,True,False),))
            if (projected_incoming(board) if attack_only else min(
                    projected_incoming(board),projected_incoming(defense)))<v.life:
                direct=100+card.defense/100
    best=direct
    # A legal recipe by itself earns no fixed 480-point bonus. Evaluate
    # the actual resulting body, casualties and extra resource expenditure.
    for rank,fused,group,projected in supplied_fusion(v,c) if v.extra_cards else ():
        final_card=boosted(fused,v)
        score=revival_body_rank(final_card,v,projected)
        if score<=0:
            # Defensive fusion is allowed only if its underlying policy
            # found a concrete survival benefit and no cheaper set.
            if projected_incoming(v)>=v.life>projected_incoming(projected):
                score=100+final_card.defense/100
            else:
                continue
        if score>=900:
            # A real immediate win remains a high-priority line, but
            # revive a lethal attacker directly when possible.
            best=max(best,score-20-5*len(group))
            continue
        # Polymerization plus all other materials are additional costs.
        # The revived body itself costs the same as a normal revival.
        cost=20+15*sum(zone=="h" for zone,_,_ in group)
        cost+=sum(15+max(0,material_cost(m,v))*.5 for zone,i,_ in group if zone=="f" and i!=slot
                  for m in v.own if m.slot==i)
        best=max(best,score-cost)
    return best


def control_rank(m, v):
    if len(v.own) >= 5 or m.effect_target_restricted:
        return -1
    rest = tuple(n for n in v.opposing if n.slot != m.slot)
    slot = free_slot(v)
    # Anonymous set monsters have no assumed attack or effect. They can
    # still be tributed or moved out of the way.
    known = m.card if m.face_up else None
    borrowed = Monster(slot, known, bool(known), bool(known), cannot_attack=m.cannot_attack,
                       cannot_direct_attack=m.cannot_direct_attack)
    board = replace(v, own=v.own + (borrowed,), opposing=rest, stolen_slots=v.stolen_slots + (slot,))
    if can_attack_now(v) and clear_lethal(board, rest):
        return 900 + (known.attack / 100 if known else 0)
    fusion = supplied_fusion(v, known, borrowed=True, source_slot=m.slot) if v.extra_cards else ()
    if fusion:
        return 920 if fusion[0][0] >= 1000 else 480 + (target_stat(m) or 0)/100
    if tribute_followup(replace(v, opposing=rest), known, borrowed=True):
        return 400 + (target_stat(m) or 0) / 100
    if known and not borrowed.cannot_attack and can_attack_now(v):
        destroy = [t for t in rest if beats(known.attack, t) and not battle_out(v, t, include_hand=False)]
        if destroy:
            return 250 + max(target_stat(t) or 0 for t in destroy) / 100
        if any(beats(known.attack, t) for t in rest):
            return 175 + known.attack / 100
        # The monster will return: temporary removal alone is not defense.
        if not rest and known.code != 71107816 and direct_power(board) >= 3000 and (
                v.own and projected_incoming(v) < v.life and any(
                    n.card and max(n.card.attack, n.card.defense) >= known.attack for n in v.own)):
            return 130 + direct_power(board) / 100
    if can_attack_now(v) and rest:
        before = projected_battle(initial(v), rule_trades=True)
        after = projected_battle(initial(board), rule_trades=True)
        if len(after.opp) < len(rest) and len(before.opp) == len(v.opposing):
            return 140
    return -1


def raigeki_worth(v):
    if conserve_raigeki_mp2(v):
        return -10000
    targets = tuple(m for m in v.opposing if removable(m, False))
    if not targets:
        return -1
    survivors = tuple(m for m in v.opposing if m not in targets)
    if clear_lethal(v, survivors):
        return 950
    if len(targets) >= 2:
        return 850
    if v.main_phase_2 and len(v.opposing)==1:
        # The shared timing check admitted only a known lethal emergency.
        return 850
    target = targets[0]
    if target.card and target.card.code in DANGEROUS | FLIP_REMOVAL and not target.disabled and not from_view(v).monster_negated:
        return 800
    if target.face_up and on_defensive(v, exclude=(RAIGEKI,)):
        return 790
    if target.card and not has_out(v, target, False, (RAIGEKI,)):
        return 780
    return -1


def pronged_targets(v):
    return tuple(dict.fromkeys(target for _,_,target in pronged_exchange(v)))


def summon_policy(c, v, choices, base, battle, plan_intents):
    card, a = c.card, c.action
    if v.exodia_possible and card.code in EXODIA:
        # Never deploy a piece during normal development. Only an immediate
        # win or a last available blocker that actually prevents lethal is
        # worth sacrificing the alternate win condition.
        slot = free_slot(v)
        if slot is None:
            return -10000
        projected = replace(v, own=v.own + (Monster(slot,boosted(card,v),
                              a == "normal_summon",a == "normal_summon"),),normal_available=False)
        if (a == "normal_summon" and can_attack_now(v) and all(m.card for m in v.opposing)
                and not clear_lethal(v,v.opposing)
                and projected_battle(initial(projected), rule_trades=True).enemy_life <= 0):
            return 1050
        if a == "set_monster" and projected_incoming(v) >= v.life and projected_incoming(projected) < v.life:
            return 1
        return -10000
    if card.code == KURIBOH:
        return -10000  # Hand trap only; no voluntary Normal Summon or Set.
    if card.level > 4:
        groups = tribute_groups(card, v, defensive=a == "set_monster")
        if not groups or a == "normal_summon" and is_flip(card, v):
            return -10000
        group = groups[0]
        if v.exodia_possible and any(m.card and m.card.code in EXODIA and m.slot not in v.stolen_slots for m in group):
            return -10000
        stolen = any(temporary_tribute(v,m) for m in group)
        if card.code == REAPER and a == "set_monster" and not stolen:
            threat=enemy_threat(v)
            wall=threat>0 and boosted(card,v).defense>=threat and all(
                m.card is None or m.card.defense<boosted(card,v).defense for m in group)
            if not wall and any(other.action=="set_monster" and other.card and other.card.code==TRAP_MASTER for other in choices):
                return -10000
        if stolen and can_attack_now(v) and not any(m.card is None for m in v.opposing) and any(
                other.action == "battle_phase" and battle.get(other.index, -1) > 0 for other in choices):
            result = projected_battle(initial(v), rule_trades=True)
            if result.enemy_life <= 0:
                return -10000
            if result.moves and result.life >= v.life and all(any(n.slot == m.slot for n in result.own) for m in group) and (
                    result.enemy_life < v.opposing_life or len(result.opp) < len(v.opposing)):
                # Compare the attacks available AFTER tributing, not just
                # whether our existing attackers can do something useful.
                # A borrowed face-down body often contributes no damage at all.
                if a != "normal_summon":
                    return -10000
                from ai.predictive import remove_field, battle_reward
                state=initial(v)
                consumed=tuple(m.slot for m in group)
                future=remove_field(state,consumed)
                slot=next(i for i in range(5) if all(m.slot!=i for m in future.own))
                future=replace(future,own=future.own+(Monster(slot,boosted(card,v),True,True),),normal=False)
                after=projected_battle(future,rule_trades=True)
                immediate_win=after.enemy_life<=0
                better=(after.life>=result.life and
                        (after.enemy_life<result.enemy_life or len(after.opp)<len(result.opp)) and
                        battle_reward(after,v.life,v.opposing_life)>battle_reward(result,v.life,v.opposing_life))
                if not (immediate_win or better):
                    return -10000
                if plan_intents is not None:
                    plan_intents[c.index]={"role":"tribute","slots":consumed,"enemy_slots":()}
                return 1050 if immediate_win else 760+min(100,(result.enemy_life-after.enemy_life)/100)
        if plan_intents is not None:
            plan_intents[c.index] = {"role": "tribute", "slots": tuple(m.slot for m in group), "enemy_slots": ()}
        if stolen:
            return 720 + boosted(card, v).attack / 100
        stat = boosted(card, v).defense if a == "set_monster" else boosted(card, v).attack
        gain = stat - max((m.card.defense if a == "set_monster" else m.card.attack for m in group if m.card), default=0)
        if a == "normal_summon":
            new_card = boosted(card, v)
            row = tuple(m for m in v.own if m not in group)
            slot = next(i for i in range(5) if all(m.slot != i for m in row))
            projected = replace(v, own=row + (Monster(slot, new_card, True, True),), normal_available=False)
            if can_attack_now(v) and not any(m.card is None for m in v.opposing) and projected_battle(initial(projected), rule_trades=True).enemy_life <= 0:
                return 1050
            if any(beats(new_card.attack, t) and not battle_out(v, t, include_hand=False) for t in v.opposing):
                return 260 + gain / 100
            # A second independent attacker may contribute more than an
            # upgrade that consumes a body. Compare useful added attack.
            spent = sum(m.card.attack for m in group if m.card and m.face_up and m.in_attack and not m.cannot_attack)
            added = new_card.attack - spent
            if any(n.level <= 4 and not is_flip(n, v) and boosted(n, v).attack > added
                   and (not v.opposing or boosted(n, v).attack > enemy_threat(v))
                   for n in v.hand if normal_monster(n, v)) and len(v.own) < 5:
                return 140 + added / 100
        return 210 + gain / 100 - 8 * (len(group) - 1)
    if is_flip(card, v):
        if a != "set_monster":
            return -10000
        threat = enemy_threat(v)
        normal_wall = any(other.action == "set_monster" and other.card and other.card.level <= 4
                          and not is_flip(other.card, v) and boosted(other.card, v).defense >= threat
                          for other in choices)
        if from_view(v).monster_negated:
            return 90 + card.defense / 100
        if card.code in BACKROW_FLIPS:
            targets = trap_master_targets(v)
            if not targets:
                return 45 + card.defense/100
            dangerous = any(face and code in IMPORTANT_TRAPS for _,code,face in targets)
            return 245 if dangerous else 170 if any(face for _,_,face in targets) else 145
        targets = tuple(m for m in v.opposing if flip_removable(card.code,m,v))
        worthwhile = bool(targets)
        no_battle_out = any(not battle_out(v,m) for m in targets)
        if threat and normal_wall:
            return 105
        priority = 160 if no_battle_out else 100 if worthwhile else 85
        if card.code in (BUG,HANE_HANE):
            waiting = sum(m.card and m.card.code == card.code and not m.face_up and not m.disabled for m in v.own if m.card)
            unanswered = sum(not battle_out(v,m) for m in targets)
            if waiting and unanswered <= waiting:
                useful_attacker = any(other.action == "normal_summon" and other.card and other.card.level <= 4
                    and not is_flip(other.card,v) and not (v.exodia_possible and other.card.code in EXODIA)
                    and (not v.opposing or any(beats(boosted(other.card,v).attack,t) for t in v.opposing))
                    and boosted(other.card,v).attack >= enemy_threat(v) for other in choices)
                if useful_attacker:
                    priority = min(priority,70)
        if card.code == HANE_HANE and targets:
            bonus = max(bounce_priority(m,v) for m in targets)
            priority += 12 if bonus else -8
            if any(m.effect_protection and not removable(m) for m in targets):
                priority += 15
        return priority
    card = boosted(card, v)
    threat = enemy_threat(v)
    if a == "set_monster":
        if card.code==WALL_OF_ILLUSION and threat and not from_view(v).monster_negated:
            return 175+card.defense/100+(20 if any(m.card and m.card.level>4 and m.face_up for m in v.opposing) else 0)
        if threat and card.defense >= threat:
            return 180 + card.defense / 100
        return 90 + max(-20, min(30, base)) + card.defense / 300
    viable = not v.opposing or any(beats(card.attack, t) for t in v.opposing)
    if can_attack_now(v) and not any(m.card is None for m in v.opposing) and free_slot(v) is not None:
        projected = replace(v, own=v.own + (Monster(free_slot(v), card, True, True),), normal_available=False)
        if projected_battle(initial(projected), rule_trades=True).enemy_life <= 0:
            return 1050
    if card.attack<=600 and v.life<=2500:
        # At low LP avoid voluntarily exposing tiny attackers, unless
        # the lethal line above applies. Defense sets remain available.
        return -10000
    if not viable and threat > card.attack:
        return 40 + card.attack / 150 + card.defense / 10000
    if viable and card.attack > threat:
        return 205 + card.attack / 100 + card.defense / 10000
    # Use actual attack first, DEF to resolve ties rather than a legacy
    # generic score which can prefer a strictly inferior Normal Monster.
    return 125 + card.attack / 150 + card.defense / 10000


def score_choices(v, choices, plan_intents=None):
    base = {s.choice.index: s.score for s in combat_scores(v, choices)}
    mandatory = not any(c.action in VOLUNTARY for c in choices)
    battle = battle_choice_values(v, choices, rule_trades=True) if any(c.action in ("attack", "attack_target", "battle_phase") for c in choices) else {}
    result = []
    for c in choices:
        a, card = c.action, c.card
        code = card.code if card else c.source_code
        score, reason = base.get(c.index, -1000), "legal_combat_or_selection"
        if a in ("activate", "chain"):
            if code in (POT, CHARITY):
                score, reason = ((1200 if code == POT else 1190) if v.deck_count >= (2 if code == POT else 3) else -10000), "draw_first"
            elif code in SIMPLE_HEAL or code in SIMPLE_BURN:
                score, reason = simple_lp_value(code,v), "immediate_lp_effect"
            elif code == CARD_DESTRUCTION:
                score, reason = card_destruction_value(v,c), "refresh_weak_hand"
            elif code == WABOKU:
                score, reason = (820 if waboku_worth(v) else -10000), "protect_full_battle_phase"
            elif code == KURIBOH:
                score, reason = (1100 if kuriboh_worth(v) else -10000), "kuriboh_damage_timing"
            elif code == SPELLBINDING:
                score, reason = (880 if circle_worth(v) else -10000), "spellbinding_threat_lock"
            elif code == RAIGEKI:
                score, reason = raigeki_worth(v), "raigeki_rule"
            elif code == DARK_HOLE:
                score, reason = dark_hole_value(v), "symmetric_wipe_exchange"
            elif code == FISSURE:
                score, reason = fissure_value(v), "lowest_attack_removal"
            elif code == REINFORCEMENTS:
                score, reason = (890 if reinforcement_worth(v) else -10000), "temporary_combat_boost"
            elif code == POLY:
                options = fusion_options(v)
                score, reason = (options[0][0] if options else -10000), "fusion_material_payoff"
                if options and plan_intents is not None:
                    plan_intents[c.index] = fusion_intent(options[0])
            elif code == CHANGE:
                value = max((control_rank(m, v) for m in v.opposing), default=-1)
                score, reason = (960 if value >= 900 else 740 + value / 100 if value > 0 else -10000), "control_payoff"
            elif code == REBORN:
                value = max((revive_rank(m, v) for m in grave_monsters(v)), default=-1)
                score, reason = (960 if value >= 900 else 700 + value / 100 if value > 0 else -10000), "revival_payoff"
            elif code in SIMPLE_FIELDS:
                score, reason = (650 if simple_field_worthwhile(code, v) else -10000), "field_spell_rule"
            elif code == SWORDS:
                active = SWORDS in (v.active_own_backrow if v.active_own_backrow is not None else v.own_face_up_backrow)
                score, reason = (580 if not active and on_defensive(v, exclude=(SWORDS,)) else -10000), "swords_when_no_immediate_out"
            elif code == TRAP_HOLE:
                target = next((m for m in v.opposing if m.slot == v.opposing_normal_summon_slot), None)
                duplicate = any(source == TRAP_HOLE for _, _, _, source in v.chain_sources)
                clear = any(source == RAIGEKI for enemy, _, _, source in v.chain_sources if not enemy)
                reserved = target is not None and target.slot in v.reserved_removal_slots + v.pronged_reserved_enemy
                score, reason = (1000 if not duplicate and not clear and not reserved and (target is None or removable(target)) else -10000), "trap_hole_use_legal_summon"
            elif code == MIRROR_FORCE:
                score, reason = (1000 if mirror_force_worth(v) else -10000), "mirror_force_full_board"
            elif code == TWO_PRONGED:
                score, reason = (850 if len(v.own) >= 2 and pronged_targets(v) else -10000), "two_pronged_only_without_out"
            elif code in BACKROW_FLIPS:
                score, reason = (900 if mandatory or trap_master_targets(v) else -10000), "resolve_trap_master"
            elif code == MORPHING_JAR:
                score, reason = 900, "resolve_mandatory_morphing_jar"
            elif is_flip(card, v) or code in FLIP_REMOVAL | RESET_FLIPS:
                score, reason = (900 if mandatory or v.opposing else -10000), "resolve_flip"
            elif not mandatory:
                score, reason = -10000, "unhandled_optional_effect"
            blocked = card_activation_state(c, v)
            if blocked and not mandatory:
                score, reason = -10000, blocked
        elif a == "set_spell_trap" and card:
            delayed = delayed_spell_value(card, v)
            if delayed is not None:
                r=from_view(v)
                if (code in SIMPLE_HEAL or code in SIMPLE_BURN) and r.spell_delayed and not (r.spell_prohibited or r.spell_negated) and len(v.own_backrow)<5 and code not in v.set_spell_codes and simple_lp_value(code,v)>0:
                    score,reason=510,"anti_spell_lp_preparation"
                else:
                    score, reason = ((500 if code in (POT, CHARITY) else 300) + delayed if delayed > 0 else -10000), "anti_spell_preparation"
            elif code in (TRAP_HOLE, TWO_PRONGED, MIRROR_FORCE,SPELLBINDING,WABOKU,REINFORCEMENTS):
                score, reason = ({TRAP_HOLE:75,TWO_PRONGED:55,MIRROR_FORCE:85,SPELLBINDING:70,WABOKU:65,REINFORCEMENTS:65}[code] if not from_view(v).trap_negated else -10000), "prepare_trap"
            else:
                score = -10000
        elif a in ("normal_summon", "set_monster") and card:
            score, reason = summon_policy(c, v, choices, score, battle, plan_intents), "monster_development"
            if code == MORPHING_JAR and not from_view(v).monster_negated:
                if a == "normal_summon":
                    score, reason = -10000, "set_morphing_jar"
                else:
                    hand = list(v.hand)
                    if card in hand:
                        hand.remove(card)
                    priority = morphing_jar_priority(v, hand=hand)
                    if priority > 0:
                        score, reason = max(score, min(245, priority / 3)), "prepare_morphing_jar"
            if v.exodia_possible and card.code not in EXODIA and 0 < score < 1000:
                pieces = len({h.code for h in v.hand if h.code in EXODIA})
                if pieces >= 3 and v.opposing:
                    # Modest protection, not an alternative stall-only pilot.
                    if a == "set_monster" and (is_flip(card,v) or boosted(card,v).defense >= enemy_threat(v) > 0):
                        score += 12 if pieces == 3 else 28
                    elif card.level > 4 and a == "normal_summon" and any(
                            m.card and not m.in_attack and m.card.defense >= enemy_threat(v) > 0
                            and m.slot in (plan_intents or {}).get(c.index,{}).get("slots",()) for m in v.own
                        ) and not any(beats(boosted(card,v).attack,t) and not battle_out(v,t,False) for t in v.opposing):
                        score -= 30
            if v.stolen_slots and can_attack_now(v) and card.level <= 4 and any(
                    other.action in ("normal_summon", "set_monster") and other.card and other.card.level > 4
                    and any(any(m.slot in v.stolen_slots for m in g)
                            for g in tribute_groups(other.card, v, defensive=other.action == "set_monster"))
                    for other in choices):
                score, reason = -10000, "reserve_normal_for_borrowed_tribute"
        elif a == "reposition" and card:
            m = next((m for m in v.own if m.slot == c.slot), None)
            if m and not m.face_up and m.slot in v.stolen_slots and harmful_borrowed_flip(
                    card, v.opposing, len(v.hand), v.opposing_hand_count):
                score, reason = -10000, "avoid_harmful_borrowed_flip"
            elif m and not m.face_up and code == MORPHING_JAR:
                score, reason = (morphing_jar_priority(v, slot=m.slot) if not m.disabled else -10000), "morphing_jar_context"
            elif m and not m.face_up and is_flip(card, v):
                useful = (bool(trap_master_targets(v)) if card.code in BACKROW_FLIPS else
                          any(flip_removable(card.code,t,v) for t in v.opposing))
                useful = useful and not from_view(v).monster_negated and not m.disabled
                score, reason = (550 if useful else -10000), "flip_only_with_opposing_target"
            elif m and not m.in_attack and card.code==WALL_OF_ILLUSION and enemy_threat(v)>card.attack:
                score,reason=-10000,"retain_repeatable_battle_wall"
            elif score > 0:
                score += 100
        elif a == "grave_target" and card and v.effect_code == REBORN:
            score, reason = revive_rank(card, v), "revival_target"
        elif a in ("summon_attack", "summon_defense") and card and v.effect_code == REBORN:
            prefer_defense = card.code in (KURIBOH,WALL_OF_ILLUSION) or (enemy_threat(v) > boosted(card, v).attack and
                boosted(card, v).defense >= enemy_threat(v) and not any(beats(boosted(card, v).attack, t) for t in v.opposing))
            score, reason = (100 if (a == "summon_defense") == prefer_defense else 0), "revival_position"
        elif a in ("effect_target", "select_toggle") and c.target_zone in (8,256) and v.effect_code in BACKROW_FLIPS:
            score, reason = trap_master_target_rank(c,v), "trap_master_target"
        elif a in ("effect_target", "equip_target", "select_toggle") and c.target_zone == 4:
            target = next((m for m in (v.opposing if c.opposing_target else v.own) if m.slot == c.slot), None)
            if v.effect_code == REINFORCEMENTS:
                score, reason = (1000 if not c.opposing_target and c.slot==reinforcement_target_slot(v) else -10000), "boost_current_combatant"
            elif v.effect_code == SPELLBINDING:
                score, reason = (circle_rank(target,v) if target and c.opposing_target else -10000), "spellbinding_target"
            elif v.effect_code == CHANGE:
                score, reason = (control_rank(target, v) if target and c.opposing_target else -10000), "control_target"
            elif v.effect_code == TWO_PRONGED:
                options=pronged_exchange(v)
                score, reason = (max((s for s,_,t in options if t==target),default=-10000) if target and c.opposing_target else -10000), "pronged_target"
                if not c.opposing_target and target:
                    score = -material_cost(target,v)
                    if options and c.slot in options[0][1]:
                        score += 10000
                    if c.slot in doomed_pronged_slots(v):
                        score += 100000
                if c.slot in (v.pronged_reserved_enemy if c.opposing_target else v.pronged_reserved_own):
                    score = -100000
            elif v.effect_code in FLIP_REMOVAL | {TRAP_HOLE}:
                score, reason = (1000 + (target_stat(target) or 0) / 100 + (30 if target.card and target.card.code in DANGEROUS else 0)
                                 + (bounce_priority(target,v) if v.effect_code == HANE_HANE else 0)
                                 if target and c.opposing_target and flip_removable(v.effect_code,target,v) else
                                 -material_cost(target, v) if target and not c.opposing_target else -10000), "remove_opponent_not_self"
                if c.opposing_target and c.slot in v.reserved_removal_slots and score > 0:
                    # Prefer a distinct target, but a mandatory effect must
                    # still pick the opponent rather than destroy our own.
                    score -= 700
        elif a == "tribute" and not c.opposing_target:
            m = next((m for m in v.own if m.slot == c.slot), None)
            score, reason = (-material_cost(m, v) if m else -1000), "tribute_material"
        elif a in ("tribute_group", "effect_group"):
            score, reason = -sum(material_cost(m, v) for m in v.own if m.slot in c.slots), "least_cost_materials"
            if v.effect_code == TWO_PRONGED and a == "effect_group":
                options=pronged_exchange(v)
                if options and set(c.slots)==set(options[0][1]):
                    score += 10000
                score += 100000*len(set(c.slots).intersection(doomed_pronged_slots(v)))
                if set(c.slots).intersection(v.pronged_reserved_own):
                    score, reason = -100000, "avoid_already_targeted_materials"
        elif a == "discard_group":
            score, reason = -discard_cost(c.slots, v), "preserve_hand_resources"
        elif a == "discard" and c.slot is not None:
            score, reason = -discard_cost((c.slot,), v), "preserve_hand_resources"
        elif a in ("attack", "attack_target", "battle_phase") and c.index in battle:
            value = battle[c.index]
            if a == "battle_phase" and value > 0:
                lethal = not any(m.card is None for m in v.opposing) and projected_battle(initial(v), rule_trades=True).enemy_life <= 0
                score = 1050 if lethal else 110 + min(35, value)
            else:
                score = value
            reason = "legal_battle_calculation"
        elif a == "main_phase_2":
            score = 0.1
        elif a in ("end_phase", "pass_chain", "no", "cancel_selection"):
            score = 0
        result.append(ScoredChoice(c, {reason: score}))
    return result

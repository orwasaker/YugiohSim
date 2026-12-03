"""Small, explicit Fusion policy for the opt-in rule-driven deck pilots.

The native core still determines valid materials and positions. Only known
recipes and visible cards are projected, with no hidden opponent information.
"""
from dataclasses import replace
from ai.observation import Monster
from ai.predictive import FUSIONS, material_sets, initial, projected_battle, battle_restricted, remove_field
from ai.early_rules import (boosted, beats, battle_out, enemy_threat, material_cost,
                            projected_incoming, spell_ready, removable, REBORN, CHANGE, target_stat)

POLY = 24094653


def fusion_options(v, next_turn=False, require_spell=True, extra_body_slot=None):
    """Return (priority, fusion card, exact materials, projected observation).
    Positive priorities require a real improvement, not merely a legal recipe.
    """
    if require_spell and not spell_ready(POLY, v, next_turn):
        return ()
    s = initial(v)
    before = projected_battle(s, rule_trades=True) if v.battle_available and not battle_restricted(s) else None
    options = []
    for fusion in v.extra_cards:
        recipe = FUSIONS.get(fusion.code)
        if not recipe:
            continue
        for group in material_sets(s, recipe):
            slots = {i for zone, i, c in group if zone == "f"}
            hand_slots = {i for zone, i, c in group if zone == "h"}
            if extra_body_slot is not None and extra_body_slot not in slots:
                continue
            row = tuple(m for m in v.own if m.slot not in slots)
            if len(row) >= 5:
                continue
            slot = next(i for i in range(5) if all(m.slot != i for m in row))
            card = boosted(fusion, v)
            extra = list(v.extra_cards)
            extra.remove(fusion)
            # The used Polymerization and equipment attached to materials
            # are gone; do not apply their bonuses to a reused zone.
            hand=list(c for i,c in enumerate(v.hand) if i not in hand_slots)
            poly=next((c for c in hand if c.code==POLY),None)
            if poly is not None:hand.remove(poly)
            cleaned=remove_field(s,slots)
            projected = replace(v, own=row + (Monster(slot, card, True, True),),
                hand=tuple(hand),equip_links=cleaned.equips,own_backrow=cleaned.back,
                opposing_backrow=cleaned.other_back,
                extra_cards=tuple(extra),
                stolen_slots=tuple(i for i in v.stolen_slots if i not in slots),
                position_locks=tuple(i for i in v.position_locks if i not in slots))
            after = projected_battle(initial(projected), rule_trades=True) if before is not None else None
            # A hypothetical lethal line must not rely on guessing a set card.
            lethal = after is not None and all(m.card is not None for m in v.opposing) and after.enemy_life <= 0
            already_lethal = before is not None and before.enemy_life <= 0
            breaks_wall = any(beats(card.attack, t) and not battle_out(v, t, include_hand=False)
                              for t in v.opposing)
            own_materials = [m for m in v.own if m.slot in slots and m.slot not in v.stolen_slots]
            permanent_field_count = len(own_materials)
            cost = sum(material_cost(m,v) for m in own_materials)
            stolen = len(slots.intersection(v.stolen_slots))
            incoming = projected_incoming(v)
            new_incoming = projected_incoming(projected)
            saves_lethal = incoming >= v.life and new_incoming < v.life
            attack_sum = sum(m.card.attack for m in own_materials
                             if m.card and m.face_up and m.in_attack and not m.cannot_attack)
            battle_gain = after is not None and (len(after.opp) < len(before.opp) or
                before.enemy_life - after.enemy_life >= 1000) and after.life >= before.life
            # Only commit a fusion that can actually compete. An existing
            # stronger attacker is not a reason to turn hand cards into a
            # vulnerable new body, unless the fusion provides a concrete out.
            blockers=tuple(t for t in v.opposing if t.face_up and t.card and
                           (target_stat(t) or 0)>=card.attack and not battle_out(v,t,include_hand=False))
            equip_plan=()
            if blockers and not (lethal or breaks_wall or saves_lethal or battle_gain):
                from ai.kaiba_equip import best_combo
                atk,equip_plan=best_combo(projected,card)
                if equip_plan and any(beats(atk,t) for t in blockers) and all(
                        beats(atk,t) or battle_out(v,t,include_hand=False) for t in blockers):
                    # An actual usable combination, including floodgate checks.
                    breaks_wall=True
                else:
                    continue
            if card.attack<enemy_threat(v) and not (lethal or breaks_wall or saves_lethal or battle_gain):
                continue
            if lethal and not already_lethal:
                rank = 1080
            elif already_lethal or incoming < v.life <= new_incoming:
                continue
            elif permanent_field_count == 0:
                rank = 825 if card.attack >= enemy_threat(v) or saves_lethal or breaks_wall else 680
            elif fusion.code==23995348 and permanent_field_count>=2 and not (breaks_wall or saves_lethal):
                continue  # preserve multiple independent Blue-Eyes attackers
            elif stolen:
                rank = 845 if breaks_wall or permanent_field_count <= 1 else 700
            elif permanent_field_count == 1:
                old = own_materials[0]
                if fusion.code==94905343 and not (breaks_wall or saves_lethal or battle_gain):
                    continue
                old_attack = old.card.attack if old.card else 0
                # A hand material is often stranded as an expensive tribute.
                # 300+ ATK or a real defensive/battle advantage is sufficient.
                if breaks_wall or saves_lethal:
                    rank = 820
                elif card.attack - old_attack >= 500 or battle_gain:
                    rank = 760
                elif card.attack - old_attack >= 300 and not v.opposing:
                    rank = 665
                else:
                    continue
            else:
                if not (breaks_wall or saves_lethal or battle_gain):
                    continue
                if not breaks_wall and not saves_lethal and attack_sum >= card.attack and not battle_gain:
                    continue
                rank = 800 if breaks_wall or saves_lethal else 690
            # Prefer fewer permanent field materials and expendable borrowed
            # monsters when multiple exact groups give the same payoff.
            options.append((rank - cost*.05 + stolen*2 - 15*len(equip_plan), fusion, group, projected))
    return tuple(sorted(options, key=lambda x: x[0], reverse=True))


def fusion_intent(option):
    _, card, group, _ = option
    return {"role": "fusion", "code": card.code,
            "materials": tuple((2 if zone == "h" else 4, i, c.code) for zone,i,c in group)}


def supplied_fusion(v, card, borrowed=False, source_slot=None):
    """A public missing material supplied by Reborn or temporary control."""
    if card is None or len(v.own) >= 5 or not spell_ready(POLY, v):
        return ()
    slot = next(i for i in range(5) if all(m.slot != i for m in v.own))
    body = Monster(slot, card if borrowed else boosted(card, v), True, True)
    future = replace(v, own=v.own + (body,),
        opposing=tuple(m for m in v.opposing if not borrowed or m.slot != source_slot),
        stolen_slots=v.stolen_slots + ((slot,) if borrowed else ()))
    # An extra resource is only spent if the actual Fusion uses this body.
    return fusion_options(future, extra_body_slot=slot)


def fusion_out(v, target, exclude=()):
    if POLY in exclude or not spell_ready(POLY, v, v.opponent_turn):
        return False
    def answers(option):
        _, fusion, _, _ = option
        return beats(boosted(fusion, v).attack, target)
    if any(answers(o) for o in fusion_options(v, next_turn=v.opponent_turn)):
        return True
    if len(v.own) >= 5:
        return False
    future = replace(v, opponent_turn=False, normal_available=v.normal_available or v.opponent_turn)
    if v.opponent_turn and not spell_ready(POLY, future) and POLY in v.set_spell_codes:
        from ai.observation import Card
        future = replace(future, ready_set_spells=future.ready_set_spells + (Card(POLY,0,0,0),))
    if REBORN not in exclude and spell_ready(REBORN, v, v.opponent_turn):
        from ai.early_rules import grave_monsters
        if any(answers(o) for c in grave_monsters(v) for o in supplied_fusion(future,c)):
            return True
    if CHANGE not in exclude and spell_ready(CHANGE, v, v.opponent_turn):
        for m in v.opposing:
            if not m.face_up or m.card is None or m.effect_target_restricted:
                continue
            options = supplied_fusion(future,m.card,borrowed=True,source_slot=m.slot)
            if options and (m.slot == target.slot or any(answers(o) for o in options)):
                return True
    return False

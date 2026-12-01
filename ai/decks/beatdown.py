"""Beatdown scoring over the engine's offered actions."""

from dataclasses import dataclass, replace

from ..evaluation import attack_power, is_winning, strongest_attack
from ..observation import Card, Choice, Monster, Observation
from ..mass_removal import mass_removal_priority, MASS_TRAPS
from ..card_strength import hand_removal_score
from ..floodgates import card_activation_state, delayed_spell_value, floodgate_activation_value, BACKROW_GATES
from ..backrow_removal import removal_activation_value, removal_target_value

HANE_HANE = 7089711
MAN_EATER_BUG = 54652250
NEEDLE_WORM = 81843628
POT_OF_GREED = 55144522
RAIGEKI = 12580477
SWORD_OF_DEEP_SEATED = 98495314
PREMATURE_BURIAL = 70828912
BARREL_DRAGON = 81480460
FLIP_MONSTERS = frozenset((HANE_HANE, MAN_EATER_BUG, NEEDLE_WORM))


@dataclass(frozen=True)
class ScoredChoice:
    choice: Choice
    contributions: dict[str, float]

    @property
    def score(self) -> float:
        return sum(self.contributions.values())


def is_defensive(card: Card) -> bool:
    return card.defense >= 1500 and card.defense - card.attack >= 500


def is_attacker(card: Card) -> bool:
    return card.attack >= 1500 or card.attack - card.defense >= 500


def can_probe(card: Card, life: int) -> bool:
    return life > 3000 and card.attack >= 1200 and not is_defensive(card)


def has_viable_target(card: Card, view: Observation) -> bool:
    for target in view.opposing:
        if target.card is None:
            if can_probe(card, view.life):
                return True
        elif card.attack > (target.card.attack if target.in_attack else target.card.defense):
            return True
    return False


def can_punish_weak_attacker(card: Card, view: Observation) -> bool:
    return view.life > 3000 and not is_defensive(card) and any(
        target.card is not None and target.in_attack and target.card.attack < min(1000, card.attack)
        for target in view.opposing
    )


def battle_score(attacker: Monster, defender: Monster | None,
                 view: Observation) -> dict[str, float]:
    attack = attacker.card.attack
    if attacker.cannot_attack:
        return {'attack_locked': -1000}
    if defender is None:
        if attacker.cannot_direct_attack:
            return {'direct_attack_locked': -1000}
        return {"direct_damage": attack / 100, "lethal": 1000 if attack >= view.opposing_life else 0}
    if defender.battle_target_restricted:
        # A restriction may be conditional, so do not forbid native legal choices.
        restriction = -30
    else:
        restriction = 0
    if defender.card is None:
        if can_probe(attacker.card, view.life):
            return {"probe_face_down": 2000, "attacker_strength": attack / 100}
        if is_defensive(attacker.card):
            return {"preserve_defender": -20}
        return {"unknown_defense": (attack - 1700) / 35}
    defense = defender.card.attack if defender.in_attack else defender.card.defense
    difference = attack - defense
    if defender.in_attack:
        damage = difference
        remove = difference >= 0
        lose = difference <= 0
    else:
        damage = min(0, difference)
        remove = difference > 0
        lose = False
    # Known battle-indestructible defenders: do not waste attacks without damage.
    if attacker.slot in defender.protected_against or (not defender.capabilities_known and defender.card.code == 31305911):
        remove = False
        if damage <= 0 and not lose:
            return {"battle_indestructible": -100, "battle_damage": damage / 100}
    if defender.slot in attacker.protected_against:
        lose = False
    return {
        "target_restriction": restriction,
        "opposing_monster_removed": 18 + defender.card.attack / 200 if remove else 0,
        "own_monster_lost": -(20 + attack / 180) if lose else 0,
        "battle_damage": damage / 100,
        "damage_priority": 3000 if defender.in_attack and damage > 0 else 0,
        "lethal": 1000 if damage >= view.opposing_life else 0,
        "lethal_risk": -1000 if -damage >= view.life else 0,
    }


def attack_options(attacker: Monster, view: Observation, direct: bool) -> dict[str, float]:
    outcomes = [battle_score(attacker, target, view) for target in view.opposing]
    if direct:
        outcomes.append(battle_score(attacker, None, view))
    return max(outcomes, key=lambda parts: sum(parts.values()), default={"no_target": -100})


def tribute_cost(monster: Monster) -> float:
    return (9 + (monster.card.attack if monster.in_attack else monster.card.defense) / 120) * (0.25 if monster.cannot_attack else 1.0)


def discard_cost(card: Card) -> float:
    return max(card.attack, card.defense) / 100 + (5 if card.level > 4 else 0)


def contribution(choice: Choice, view: Observation, threat: int,
                 defending: bool, protect_board: bool,
                 attacking_summon_available: bool) -> dict[str, float] | None:
    action, card = choice.action, choice.card
    if action == "activate" and card and card.code == POT_OF_GREED:
        return {"draw_two_first": 10000}
    if action == "activate" and card and card.code == RAIGEKI:
        if view.opposing and attack_power(view.own) >= view.opposing_life:
            return {"clear_path_to_lethal": 1000}
        if len(view.opposing) >= 2 or (view.opposing and defending):
            return {"raigeki_board_clear": 76}
        return {"conserve_raigeki": -100}
    if action == "activate" and card and card.code == SWORD_OF_DEEP_SEATED and any(
            monster.face_up and not monster.cannot_attack for monster in view.own):
        return {"equip_own_monster": 30}
    if action == "activate" and card and card.code == PREMATURE_BURIAL and view.life > 1800:
        return {"revive_monster": 43}
    if action == "activate" and card and card.code == BARREL_DRAGON:
        return {"remove_opposing_monster": 60}
    if action == "grave_target":
        return {"revival_attack": card.attack / 100 if card else 0}
    if action == "equip_target":
        attack = card.attack if card else 0
        target = next((m for m in (view.opposing if choice.opposing_target else view.own) if m.slot == choice.slot), None)
        return {"equip_target": attack / 100 + (0 if choice.opposing_target else 50),
                "locked_target": -100 if target and target.cannot_attack and not choice.opposing_target else 0}
    if action == "special_summon" and card:
        return {"free_development": 65}
    if action in ("summon_attack", "summon_defense", "summon_set_attack", "summon_set_defense"):
        # Compare actual available positions, including face-down defense
        # (Cyber Jar offers attack or set defense, not face-up defense).
        if card is None:
            return {"summon_position": 0}
        attack_position = action in ("summon_attack", "summon_set_attack")
        viable = not view.opposing or has_viable_target(card, view)
        shelter = (card.code in FLIP_MONSTERS or is_defensive(card)
                   or (threat > card.attack and not viable)
                   or (view.opponent_turn and threat > card.attack)
                   or (not viable and card.defense > card.attack))
        score = 10 if attack_position != shelter else 0
        if not attack_position and action == "summon_set_defense":
            score += 1 if card.code in FLIP_MONSTERS or shelter else 0
        return {"summon_position": score}
    if action == "effect_target":
        attack = card.attack if card else -1
        return {"flip_target": 1000 + attack / 100 if choice.opposing_target else -attack / 100}
    if action == "chain":
        return {"flip_effect": 10 if card and card.code in FLIP_MONSTERS else -1}
    if card and card.code in FLIP_MONSTERS:
        if action == "normal_summon":
            return {"preserve_flip": -100}
        if action == "set_monster":
            if card.code == HANE_HANE:
                return {"defensive_bounce": 31 if defending else -100}
            return {"set_removal": 34 if defending or not attacking_summon_available else -100}
    can_probe_field = card is not None and can_probe(card, view.life) and any(
        not monster.face_up for monster in view.opposing
    )
    if action == "normal_summon" and card:
        parts = {"develop": 12, "attack": card.attack / 130,
                 "exposure": min(0, card.attack - threat) / 40,
                 "prepare_face_down_attack": 12 if can_probe_field else 0}
        if not view.opposing:
            # Continuous stat-based scoring instead of a discontinuous
            # attacker classification bonus (e.g. 1000 ATK/500 DEF).
            parts["open_field_pressure"] = card.attack / 60
        if defending:
            if can_punish_weak_attacker(card, view):
                parts["exposure"] *= 0.25
                parts["punish_weak_attacker"] = 18
            else:
                parts["prefer_defense"] = -24
        if card.level <= 4 and threat > strongest_attack(view.own) and card.attack > threat:
            parts["out_visible_threat"] = 16
        if card.level > 4:
            required = 2 if card.level >= 7 else 1
            if len(view.own) < required:
                return None
            strong_defense = max((monster.card.defense for monster in view.opposing
                                  if not monster.in_attack and monster.card), default=0)
            opposing_barrier = max(threat, strong_defense)
            own_attack = strongest_attack(view.own)
            parts["tribute_cost"] = -sum(sorted(tribute_cost(monster) for monster in view.own)[:required])
            parts["break_board"] = 23 if own_attack <= opposing_barrier < card.attack else 0
            if not view.opposing:
                spent_attack = sorted(monster.card.attack if monster.in_attack else 0 for monster in view.own)
                added_attack = card.attack - sum(spent_attack[:required])
                parts["direct_pressure"] = added_attack / 150
        return parts
    if action == "set_monster" and card and card.level <= 4:
        return {"develop": 10, "defense": card.defense / 145,
                "wall": 6 if is_defensive(card) and card.defense >= threat else 0,
                "defend_board": 11 if defending else 0,
                "open_attack": -min(9,card.attack/200) if not view.opposing else 0,
                "weak_defense": min(0, card.defense - threat) / 50}
    if action == "reposition" and card:
        current = next((monster for monster in view.own if monster.slot == choice.slot), None)
        if current and not current.face_up and card.code in FLIP_MONSTERS:
            return {"flip_removal": 80 if view.opposing else -100}
        if current and current.in_attack and current.cannot_attack:
            return {'protect_locked_monster': 12 if threat > card.attack or card.defense >= card.attack else -2}
        if current and current.in_attack:
            return {"protect_monster": 8 if protect_board and card.attack < threat else -3}
        if current:
            if defending and not can_punish_weak_attacker(card, view):
                return {"stay_in_defense": -4}
            projected = replace(current, card=card, face_up=True, in_attack=True)
            attack = sum(attack_options(projected, view, direct=not view.opposing).values())
            return {"offense": min(9, attack / 3) if attack > 0 and
                    (can_probe_field or card.attack >= 1500 or is_winning(view)) else -4}
    if action == "battle_phase":
        if view.attack_declarations_blocked or view.opposing_battle_protected:
            return {"global_battle_restriction":-1000}
        if 72302403 in view.opposing_backrow:
            return {"global_battle_restriction":1 if view.battle_removal_available else -1000}
        best = max((sum(attack_options(monster, view, direct=not view.opposing).values())
                    for monster in view.own if monster.in_attack and monster.card), default=0)
        direct_lethal = not view.opposing and attack_power(view.own) >= view.opposing_life
        return {"available_attack": 0.5 if best > 0 else -0.5,
                "lethal": 1000 if direct_lethal else 0}
    if action == "attack" and card and choice.slot is not None:
        attacker = next((m for m in view.own if m.slot == choice.slot), Monster(choice.slot, card, True, True))
        return attack_options(attacker, view, choice.direct)
    if action == "attack_target" and view.attacking:
        target = next((monster for monster in view.opposing if monster.slot == choice.slot), None)
        if target is not None:
            return battle_score(view.attacking, target, view)
    if action == "tribute" and card:
        monster = next((monster for monster in view.own if monster.slot == choice.slot), None)
        if monster:
            return {"tribute_cost": -tribute_cost(monster)}
    if action == "tribute_group" and choice.slots:
        return {"tribute_cost": -sum(tribute_cost(monster) for monster in view.own
                                     if monster.slot in choice.slots)}
    if action == "discard" and card:
        return {"discard_lower_stats": -discard_cost(card)}
    if action == "discard_group":
        return {"discard_lower_stats": -sum(discard_cost(view.hand[slot]) for slot in choice.slots)}
    if action in ("hand_to_deck_target", "opponent_hand_target"):
        if choice.opposing_target:
            return {"opposing_hand_removal": discard_cost(card) if card else 0}
        return {"return_to_deck": -discard_cost(card) if card else 0}
    if action == "hand_to_deck_group":
        return {"return_to_deck": -sum(discard_cost(view.hand[slot]) for slot in choice.slots)}
    if action == "search_card" and card:
        tribute_costs = 0 if card.level <= 4 else (1 if card.level <= 6 else 2)
        return {"search_value": max(card.attack, card.defense * 0.9) / 100 - 7 * tribute_costs}
    if action == "fusion_target" and card:
        return {"fusion_value": max(card.attack, card.defense * 0.9) / 100}
    if action in ("select_group", "select_toggle"):
        return {action: -1}
    if action in ("end_phase", "main_phase_2", "pass_chain", "place", "yes", "no", "finish_selection",
                  "coin_heads", "coin_tails", "announce_number", "sort_deck", "sort_chain", "select_option"):
        return {action: 0.1 if action == "main_phase_2" else -0.1 if action == "no" else 0}
    return None


def capability_adjustments(choice, view):
    """Apply after deck-specific and predictive scores, not instead of legality."""
    action = choice.action
    row = view.opposing if choice.opposing_target else view.own
    target = next((m for m in row if m.slot == choice.slot), None)
    if action == "equip_target" and target and not choice.opposing_target and target.cannot_attack:
        return {"attack_locked_equip": -120}
    if action == "tribute" and target and target.cannot_attack and not choice.opposing_target:
        return {"expendable_locked_monster": 35}
    if action == "tribute_group":
        return {"expendable_locked_monsters": 35 * sum(m.cannot_attack for m in view.own if m.slot in choice.slots)}
    if action == "effect_target" and choice.target_zone == 8:
        locks = sum(opposing == choice.opposing_target and slot == choice.slot
                    for opposing, slot, victim in view.attack_lock_sources)
        if locks:
            return {"restore_attack_capability": 90 * locks}
    if action == "battle_phase" and not any(m.in_attack and m.card and not m.cannot_attack for m in view.own):
        return {"no_usable_attackers": -1000}
    return {}


def score_choices(view: Observation, choices: tuple[Choice, ...]) -> list[ScoredChoice]:
    threat = strongest_attack(view.opposing)
    attackers = [monster.card for monster in view.own if monster.in_attack and monster.card and not monster.cannot_attack]
    active_slots = {monster.slot for monster in view.own if monster.in_attack}
    attacking_summon_available = any(
        choice.action == "normal_summon" and choice.card and choice.card.code not in FLIP_MONSTERS
        and choice.card.attack > 0 for choice in choices
    )
    attackers.extend(choice.card for choice in choices if choice.card and choice.card.code not in FLIP_MONSTERS and (
        choice.action == "normal_summon"
        or (choice.action == "reposition" and choice.slot not in active_slots and not any(m.slot == choice.slot and m.cannot_attack for m in view.own))
    ))
    defending = threat > max((card.attack for card in attackers), default=0)
    protect_board = defending and not any(has_viable_target(card, view) for card in attackers)
    revealed=tuple(c.card for c in choices if c.opposing_target and c.action in ("opponent_hand_target","hand_to_deck_target") and c.card is not None)
    scores = []
    for choice in choices:
        parts = contribution(choice, view, threat, defending, protect_board, attacking_summon_available)
        if choice.opposing_target and choice.action in ("opponent_hand_target","hand_to_deck_target"):
            parts={"opponent_hand_strength":hand_removal_score(choice.card,revealed or view.known_opposing_hand,dict(view.card_types),len(view.hand))}
        priority = mass_removal_priority(choice, view)
        if priority is not None:
            parts = {"mass_destruction_priority": priority}
        elif choice.action == "set_spell_trap" and choice.card and choice.card.code in MASS_TRAPS:
            parts = {"set_mass_removal_trap": 28}
        voluntary=any(c.action in ("end_phase","battle_phase","main_phase_2","pass_chain","no","cancel_selection") for c in choices)
        removal=removal_activation_value(choice,view)
        if removal is not None and (removal>0 or voluntary):
            parts={"meaningful_backrow_removal":removal}
        target=removal_target_value(choice,view)
        if target is not None:
            parts={"backrow_target_value":target}
        code=choice.card.code if choice.card else choice.source_code
        if choice.action in ("activate","chain") and code in BACKROW_GATES and voluntary:
            parts={"net_floodgate_value":floodgate_activation_value(code,view)}
        blocked=card_activation_state(choice,view)
        if blocked and voluntary:
            parts={blocked:-10000000}
        if choice.action=="set_spell_trap" and choice.card:
            delayed=delayed_spell_value(choice.card,view)
            if delayed is not None:parts={"delayed_spell_preparation":delayed}
        if parts is not None:
            parts.update(capability_adjustments(choice, view))
            scores.append(ScoredChoice(choice, parts))
    return scores

"""Yugi Set #1: defensive midrange pilot layered over shared beatdown combat."""
from ai.decks.beatdown import score_choices as combat_scores, ScoredChoice
from ai.early_effects import effect_score, hand_value, monster_value, BUG, SPELLS, TRAPS
from ai.evaluation import strongest_attack, attack_power

def score_choices(view, choices):
    base = {s.choice.index:s for s in combat_scores(view, choices)}
    result = []
    threat = strongest_attack(view.opposing)
    for choice in choices:
        card, action = choice.card, choice.action
        parts = dict(base[choice.index].contributions) if choice.index in base else {}
        effect = effect_score(choice, view)
        if effect is not None:
            parts = {"early_effect": effect}
        if action == "normal_summon" and card and card.level > 4 and parts:
            required = 2 if card.level >= 7 else 1
            if len(view.own) >= required:
                if view.stolen_slots:
                    parts["convert_temporary_control"] = 100
                if card.attack <= strongest_attack(view.own) and not view.stolen_slots:
                    parts["avoid_redundant_tribute"] = -35
        if action == "set_monster" and card and card.code not in SPELLS | TRAPS and parts:
            if threat > strongest_attack(view.own) and card.defense >= threat:
                parts["hold_defensive_line"] = 14
            if card.code == BUG and view.opposing:
                parts["preserve_removal"] = 12
        if action == "battle_phase" and view.stolen_slots:
            parts["use_temporary_monster"] = 15
        if action == "discard_group":
            parts = {"preserve_resources": -sum(hand_value(view.hand[i], view) for i in choice.slots)}
        if action == "yes" and choice.source_code == BUG:
            parts = {"optional_removal": 25 if view.opposing else -30}
        if action == "no":
            parts = {"decline": 0}
        if parts:
            result.append(ScoredChoice(choice, parts))
    # Mandatory unfamiliar prompts must still receive a legal response. Never
    # invent actions or bypass the core. Voluntary unknown actions are ignored.
    if not result:
        result = [ScoredChoice(c, {"legal_fallback": -100}) for c in choices]
    return result

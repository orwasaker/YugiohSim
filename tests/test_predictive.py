"""Regression scenarios for the public-information forward planner."""
import unittest
from dataclasses import replace

from ai.observation import Card, Choice, Monster, Observation
from ai.predictive import plan, initial, equip_transition
from ai.decks.early_era import score_choices

MEGAMORPH = Card(22046459, 0, 0, 0)
WALL = Card(58528964, 500, 2000)
ENEMY = Card(75953262, 1700, 1600)
ATTACKER = Card(123, 1400, 900)
WEAK = Card(124, 600, 800)
PROFILE = "kaiba_blueeyes"

def board(card, slot=0, attack=True):
    return Monster(slot, card, True, attack)

def position(own, hand=(MEGAMORPH,), normal=False):
    return Observation(
        own, (board(ENEMY),), hand, 3, 8000, 6000, 4,
        normal_available=normal, battle_available=True,
        card_types=((MEGAMORPH.code, 0x40002), (WALL.code, 0x11),
                    (ENEMY.code, 0x11), (ATTACKER.code, 0x11), (WEAK.code, 0x11)),
        original_attacks=((ENEMY.code, 1700),),
    )

ACTIVATE = Choice(0, "activate", MEGAMORPH)
END = Choice(1, "end_phase")
KEY = ("activate", MEGAMORPH.code)

class PredictiveTests(unittest.TestCase):
    def test_save_equip_when_already_safe(self):
        view = position((board(WALL, attack=False),))
        self.assertLess(plan(view, (ACTIVATE, END), PROFILE)[KEY], 0)
        self.assertEqual(max(score_choices(view, (ACTIVATE, END), PROFILE, planning=True),
                             key=lambda item: item.score).choice, END)

    def test_use_equip_when_it_enables_profitable_battle(self):
        view = position((board(WALL, attack=False), board(ATTACKER, 1)))
        self.assertGreater(plan(view, (ACTIVATE, END), PROFILE)[KEY], 0)
        self.assertEqual(max(score_choices(view, (ACTIVATE, END), PROFILE, planning=True),
                             key=lambda item: item.score).choice, ACTIVATE)

    def test_unrelated_summon_does_not_justify_equip(self):
        view = position((board(WALL, attack=False),), (MEGAMORPH, WEAK), True)
        choices = (ACTIVATE, END, Choice(2, "normal_summon", WEAK), Choice(3, "set_monster", WEAK))
        self.assertLess(plan(view, choices, PROFILE)[KEY], 0)

    def test_equip_can_enable_followup_summon(self):
        view = position((board(WALL, attack=False),), (MEGAMORPH, ATTACKER), True)
        choices = (ACTIVATE, END, Choice(2, "normal_summon", ATTACKER), Choice(3, "set_monster", ATTACKER))
        self.assertGreater(plan(view, choices, PROFILE)[KEY], 0)

    def test_megamorph_uses_original_attack(self):
        view = position((board(WALL, attack=False),))
        modified = replace(view.opposing[0], card=replace(ENEMY, attack=1900))
        state = initial(replace(view, opposing=(modified,)))
        result = equip_transition(state, MEGAMORPH.code, modified, True)
        self.assertEqual(result.opp[0].card.attack, 1050)

    def test_hidden_identity_is_not_needed(self):
        view = replace(position((board(WALL, attack=False),)),
                       opposing=(Monster(0, None, False, False),))
        self.assertLess(plan(view, (ACTIVATE, END), PROFILE)[KEY], 0)

if __name__ == "__main__":
    unittest.main()

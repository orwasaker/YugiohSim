"""Regression coverage for excessive destruction costs in Yugi batches."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import *
from ai.early_defense import pronged_exchange
from ai.early_kk import dark_hole_value
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import apply_shared_preferences

ELF=Card(15025844,1000,2200,4)
NEO=Card(50930991,1700,1000,4)
IMP=Card(41392891,1500,1600,4)
BEAVER=Card(32452818,1200,1500,4)
SKULL=Card(70781052,2500,1200,6)
BLUE=Card(89631139,3000,2500,8)
BUG_CARD=Card(BUG,450,600,2)
PRONG=Card(TWO_PRONGED,0,0,0)
DARK=Card(DARK_HOLE,0,0,0)
def m(c,slot=0,attack=True,face=True):
    return Monster(slot,c,face,attack)
def view(own=(),opp=(),**kwargs):
    types=tuple((c.code,17) for c in (ELF,NEO,IMP,BEAVER,SKULL,BLUE))+((BUG,0x200021),(TWO_PRONGED,4),(DARK_HOLE,2))
    return replace(Observation(tuple(own),tuple(opp),(),3,8000,8000,8,
                   card_types=types),**kwargs)
class DestructionEconomy(unittest.TestCase):
    def test_no_pronged_against_harmless_defender_in_either_phase(self):
        v=view((m(IMP),m(BEAVER,1)),(m(IMP,attack=False),))
        self.assertFalse(pronged_exchange(v))
        self.assertFalse(pronged_exchange(replace(v,opponent_turn=True,battle_active=True)))
        self.assertFalse(pronged_exchange(replace(v,battle_available=True,normal_available=True)))
    def test_no_pronged_two_good_attackers_for_one_similar_attacker(self):
        v=view((m(SKULL),m(BEAVER,1)),(m(SKULL),),opponent_turn=True)
        self.assertFalse(pronged_exchange(v))
    def test_cheap_used_flip_materials_against_strong_threat(self):
        v=view((m(BUG_CARD),m(BUG_CARD,1)),(m(BLUE),),opponent_turn=True)
        self.assertTrue(pronged_exchange(v))
    def test_pending_wipe_still_allows_removing_defender(self):
        v=view((m(NEO),m(BEAVER,1)),(m(ELF,attack=False),),
               opponent_turn=True,chain_code=RAIGEKI,chain_sources=((True,8,0,RAIGEKI),))
        self.assertTrue(pronged_exchange(v))
    def test_immediate_lethal_exception(self):
        v=view((m(SKULL),m(BEAVER,1),m(BEAVER,2)),(m(ELF,attack=False),),
               battle_available=True,opposing_life=2000)
        # A stronger defender is required to prevent the existing
        # attackers from winning without the trap.
        v=replace(v,opposing=(m(Card(101,0,3000,4),attack=False),))
        self.assertTrue(pronged_exchange(v))
    def test_shared_activation_guard(self):
        v=view((m(NEO),m(NEO,1)),(m(ELF,attack=False),))
        chain=Choice(0,"chain",PRONG)
        passed=Choice(1,"pass_chain")
        result=apply_shared_preferences(v,[ScoredChoice(chain,{"base":900}),ScoredChoice(passed,{"base":0})])
        self.assertEqual(max(result,key=lambda x:x.score).choice,passed)
    def test_dark_hole_preserves_wall_with_unknown_set(self):
        v=view((m(ELF,attack=False),),(m(NEO),m(None,1,attack=False,face=False)))
        self.assertLess(dark_hole_value(v),0)
    def test_dark_hole_preserves_wall_with_only_unknown_sets(self):
        v=view((m(ELF,attack=False),),(m(None,0,False,False),m(None,1,False,False)))
        self.assertLess(dark_hole_value(v),0)
    def test_dark_hole_still_clears_strong_attackers_when_empty(self):
        self.assertGreater(dark_hole_value(view(opp=(m(BLUE),m(SKULL,1)))),0)
    def test_dark_hole_prevents_known_lethal(self):
        v=view((m(ELF,attack=False),),(m(BLUE),m(SKULL,1)),life=1000)
        self.assertGreater(dark_hole_value(v),0)
if __name__=="__main__":
    unittest.main()

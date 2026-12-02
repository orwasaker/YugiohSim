"""Minimum-cost Two-Pronged rules and Exodia lethal regressions."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import *
from ai.early_defense import pronged_exchange
from ai.decks.yugi_set1 import summon_policy
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import apply_shared_preferences

BUG_CARD=Card(BUG,450,600,2)
WEAK=Card(101,1400,1200,4)
MINIMUM=Card(102,1600,0,4)
SKULL=Card(70781052,2500,1200,6)
CURSE=Card(28279543,2000,1500,5)
ELF=Card(15025844,800,2000,4)
NEO=Card(50930991,1700,1000,4)
HEAD=Card(33396948,1000,1000,3)
LIMB=Card(7902349,200,300,1)
def m(c,slot=0,attack=True,face=True):
    return Monster(slot,c,face,attack)
def view(own=(),opp=(),hand=(),**kwargs):
    types=tuple((c.code,17) for c in (WEAK,MINIMUM,SKULL,CURSE,ELF,NEO,HEAD,LIMB))+((BUG,0x200021),)
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),3,8000,8000,8,card_types=types),**kwargs)
def rank(v,*choices):
    return max(apply_shared_preferences(v,[ScoredChoice(c,{"base":-10000}) for c in choices]),key=lambda item:item.score).choice

class ProngedExodia(unittest.TestCase):
    def test_minimum_attack_is_current_attack(self):
        own=(m(BUG_CARD),m(BUG_CARD,1))
        v=view(own,(m(WEAK),),opponent_turn=True)
        self.assertFalse(pronged_exchange(v))
        v=replace(v,opposing=(m(replace(WEAK,attack=1600)),))
        self.assertTrue(pronged_exchange(v))
    def test_defender_needs_three_for_ordinary_exchange(self):
        v=view((m(BUG_CARD),m(BUG_CARD,1)),(m(ELF,attack=False),),opponent_turn=True)
        self.assertFalse(pronged_exchange(v))
        self.assertTrue(pronged_exchange(replace(v,own=v.own+(m(NEO,2),))))
    def test_raigeki_exception_below_threshold_and_defender(self):
        v=view((m(NEO),m(ELF,1)),(m(WEAK,attack=False),),opponent_turn=True,
               chain_code=RAIGEKI,chain_sources=((True,8,0,RAIGEKI),))
        self.assertTrue(pronged_exchange(v))
    def test_saved_target_after_chain_changes(self):
        own=(m(NEO),m(ELF,1))
        opp=(m(CURSE),m(SKULL,1))
        v=view(own,opp,opponent_turn=True,effect_code=TWO_PRONGED,
               chain_code=TWO_PRONGED,chain_is_own=True,
               pronged_plan_own=(0,1),pronged_plan_enemy=1)
        low=Choice(0,"effect_target",CURSE,slot=0,opposing_target=True,target_zone=4)
        high=Choice(1,"effect_target",SKULL,slot=1,opposing_target=True,target_zone=4)
        self.assertEqual(rank(v,low,high),high)
    def test_saved_material_after_partial_selection(self):
        v=view((m(NEO),m(ELF,1),m(BUG_CARD,2)),(m(SKULL),),
               effect_code=TWO_PRONGED,pronged_plan_own=(0,1),
               pronged_plan_enemy=0,pronged_selected_own=(0,))
        planned=Choice(0,"effect_target",ELF,slot=1,target_zone=4)
        other=Choice(1,"effect_target",BUG_CARD,slot=2,target_zone=4)
        self.assertEqual(rank(v,planned,other),planned)
    def test_exodia_not_needed_when_board_already_lethal(self):
        v=view((m(SKULL),m(NEO,1)),hand=(HEAD,),opposing_life=3400,
               exodia_possible=True,battle_available=True,normal_available=True)
        c=Choice(0,"normal_summon",HEAD)
        self.assertLess(summon_policy(c,v,(c,),0,{},None),0)
    def test_exodia_not_needed_when_ordinary_summon_lethal(self):
        v=view((m(SKULL),),hand=(HEAD,NEO),opposing_life=3400,
               exodia_possible=True,battle_available=True,normal_available=True)
        c=Choice(0,"normal_summon",HEAD)
        self.assertLess(summon_policy(c,v,(c,),0,{},None),0)
    def test_exodia_piece_allowed_when_needed_for_lethal(self):
        v=view((m(SKULL),),hand=(LIMB,),opposing_life=2700,
               exodia_possible=True,battle_available=True,normal_available=True)
        c=Choice(0,"normal_summon",LIMB)
        self.assertGreater(summon_policy(c,v,(c,),0,{},None),0)
if __name__=="__main__":
    unittest.main()

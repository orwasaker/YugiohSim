"""Final Yugi audit regressions: preserve resources when battle or FLIP wins."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import *
from ai.early_kk import dark_hole_value
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import apply_shared_preferences

SKULL=Card(70781052,2700,1400,6)
NEO=Card(50930991,1700,1000,4)
CHEST=Card(13723605,1800,1200,4)
BEAVER=Card(32452818,1200,1500,4)
CURSE=Card(28279543,2000,1500,5)
ZOMBIE=Card(66672569,1600,0,3)
HANE=Card(HANE_HANE,450,500,2)
PRONG=Card(TWO_PRONGED,0,0,0)
BLUE=Card(89631139,3000,2500,8)
ELF=Card(15025844,800,2000,4)
def m(c,slot=0,attack=True,face=True):
    return Monster(slot,c,face,attack)
def view(own=(),opp=(),hand=(),**kwargs):
    types=tuple((c.code,17) for c in (SKULL,NEO,CHEST,BEAVER,CURSE,ZOMBIE,BLUE,ELF))
    types+=((HANE_HANE,0x200021),(TWO_PRONGED,4),(DARK_HOLE,2))
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),3,8000,8000,33,card_types=types),**kwargs)
class FinalYugiAudit(unittest.TestCase):
    def test_dark_hole_preserves_dominant_skull(self):
        v=view((m(SKULL),),(m(CHEST),m(BEAVER,1)),battle_available=True)
        self.assertLess(dark_hole_value(v),0)
        self.assertLess(dark_hole_value(replace(v,battle_available=False,main_phase_2=True)),0)
    def test_dark_hole_still_clears_an_unanswered_threat(self):
        v=view((),(m(BLUE),m(CHEST,1)))
        self.assertGreater(dark_hole_value(v),0)
    def test_dark_hole_preserves_multiple_safe_attackers(self):
        v=view((m(SKULL),m(NEO,1)),(m(CHEST),m(BEAVER,1)),battle_available=True)
        self.assertLess(dark_hole_value(v),0)
    def test_hane_before_expensive_lethal(self):
        v=view((m(HANE,0,False,False),m(NEO,1),m(CURSE,2)),
               (m(None,0,False,False),),(ZOMBIE,),opposing_life=2600,
               battle_available=True,normal_available=True)
        flip=Choice(0,"reposition",HANE,slot=0)
        pronged=Choice(1,"activate",PRONG)
        end=Choice(2,"end_phase")
        def pick(choices):
            return max(apply_shared_preferences(v,[ScoredChoice(c,{"base":s}) for c,s in choices]),key=lambda i:i.score).choice
        self.assertEqual(pick(((flip,550),(pronged,850),(end,0))),flip)
        # Without a legal Flip Summon, the expensive winning play is
        # still an available option.
        self.assertEqual(pick(((pronged,850),(end,0))),pronged)
if __name__=="__main__":
    unittest.main()

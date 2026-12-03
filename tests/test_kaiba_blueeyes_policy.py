import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.kaiba_blueeyes import *
from ai.decks.beatdown import ScoredChoice
def view(**kw):
    return replace(Observation((),(),(),5,8000,8000,2),**kw)
class KaibaBlueEyes(unittest.TestCase):
    def test_recruiter_beats_flip(self):
        v=view()
        self.assertGreater(recruiter_rank(Card(TOMATO,1400,1100),v,TOMATO),recruiter_rank(Card(JAR,900,900),v,TOMATO))
    def test_counter_every_opposing_spell(self):
        v=view(chain_code=123,card_types=((123,2),),hand=(Card(BLUE,3000,2500,8),))
        self.assertTrue(counter_worth(JAMMER,v))
        self.assertFalse(counter_worth(JAMMER,replace(v,chain_is_own=True)))
    def test_counter_every_opposing_trap(self):
        v=view(chain_code=124,card_types=((124,4),))
        self.assertTrue(counter_worth(SEVEN,v))
    def test_jar_on_when_behind(self):
        v=view(opposing=(Monster(0,Card(BLUE,3000,2500,8),True,True),))
        self.assertTrue(jar_on(v))
    def test_jar_off_when_dominant(self):
        v=view(own=(Monster(0,Card(BLUE,3000,2500,8),True,True),),opposing=(Monster(0,Card(TOMATO,1400,1100),True,True),))
        self.assertFalse(jar_on(v))
    def test_negate_not_on_weak_attack_into_wall(self):
        v=view(own=(Monster(0,Card(549481,500,2000),False,False),),
            opposing=(Monster(0,Card(TOMATO,1400,1100),True,True),),
            opponent_turn=True,battle_active=True,incoming_attacker_slot=0,incoming_target_slot=0)
        self.assertFalse(negate_worth(v))
    def test_registered(self):
        self.assertIn("kaiba_blueeyes",RULE_PILOTS)
if __name__=="__main__":unittest.main()

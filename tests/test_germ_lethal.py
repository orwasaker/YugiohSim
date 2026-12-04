import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.germ_lethal import winning_crashes, prefer_germ_lethal
from ai.early_rules import discard_cost

G=Card(95178994,1000,100,2)
D=Card(76446915,1350,1000,4)
B=Card(87564352,1500,800,4)
R=Card(549481,500,2000,4)
def view(**kw):
    return replace(Observation((Monster(0,G,True,False),Monster(1,G,True,False)),
        (Monster(0,R,True,False),Monster(1,D,True,True),Monster(2,B,True,True)),
        (),0,2650,950,8,battle_available=True),**kw)

class GermLethal(unittest.TestCase):
    def test_two_crashes_from_defense(self):
        v=view()
        c=(Choice(0,"reposition",G,slot=0),Choice(1,"reposition",G,slot=1),Choice(2,"battle_phase"))
        self.assertEqual(len(winning_crashes(v,c)),2)
        r=[ScoredChoice(x,{"base":-10000}) for x in c]
        prefer_germ_lethal(v,r)
        self.assertGreater(r[0].score,0)
        self.assertGreater(r[1].score,0)
        self.assertLess(r[2].score,0)
        self.assertFalse(winning_crashes(replace(v,opposing_life=1001),c))
        self.assertFalse(winning_crashes(replace(v,life=700),c))
    def test_attack_target_and_no_nonlethal_crash(self):
        v=view(own=(Monster(0,G,True,True),),opposing_life=500,battle_available=False,
               battle_active=True,battle_ready_slots=(0,),attacking=Monster(0,G,True,True))
        c=(Choice(0,"attack_target",D,slot=1,opposing_target=True),Choice(1,"attack_target",B,slot=2,opposing_target=True))
        self.assertEqual(winning_crashes(v,c),((0,1),))
        self.assertFalse(winning_crashes(replace(v,opposing_life=501),c))
    def test_discard_preferences(self):
        v=view(hand=(Card(48642904,0,0,0),Card(3027001,0,0,0),D,B))
        self.assertLess(discard_cost((0,),v),discard_cost((2,),v))
        self.assertLess(discard_cost((1,),v),discard_cost((3,),v))

if __name__=="__main__":unittest.main()

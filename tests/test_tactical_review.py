import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.predictive import battle_choice_values, initial, projected_battle
from ai.kaiba_blueeyes import soul_options, ring_rank, INVITATION, RING
from ai.shared_decisions import apply_shared_preferences

J=Card(30113682,2200,1500,5)
M=Card(68516705,1300,1550,4)
R=Card(24611934,1600,1200,4)
D=Card(87564352,2000,800,4)
I=Card(INVITATION,1500,1800,5)
W=Card(78010363,2100,1200,4)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,6,
        card_types=tuple((c.code,0x21) for c in (J,M,R,D,I,W))),**kw)
def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})

class TacticalReview(unittest.TestCase):
    def test_no_suicide_before_later_lethal(self):
        v=view(own=(Monster(0,M,True,True),Monster(1,J,True,True),Monster(2,R,True,True)),
               opposing=(Monster(0,D,True,True),),opposing_life=950,battle_available=True)
        choices=tuple(Choice(i,"attack",m.card,slot=m.slot) for i,m in enumerate(v.own))
        values=battle_choice_values(v,choices,rule_trades=True)
        self.assertLess(values[0],0)
        self.assertGreater(values[1],0)
        self.assertLess(projected_battle(initial(v),rule_trades=True).enemy_life,1)
    def test_pendant_lethal_remains_legal(self):
        v=view(own=(Monster(0,M,True,True),),opposing=(Monster(0,J,True,True),),
               opposing_life=500,equip_links=((False,False,0,65169794),))
        self.assertGreater(battle_choice_values(v,(Choice(0,"attack",M,slot=0),),True)[0],0)
    def test_granted_tribute_is_not_own_loss(self):
        v=view(hand=(I,),opposing=(Monster(0,W,True,True),Monster(1,D,True,True)),
               normal_available=True,extra_tribute_slots=(0,))
        self.assertTrue(soul_options(v,committed=True))
        result=apply_shared_preferences(v,[scored(0,"normal_summon",I,-10000),
                                           scored(1,"set_monster",I,-10000),scored(2,"end_phase")])
        self.assertGreater(result[0].score,result[2].score)
        self.assertGreater(result[0].score,result[1].score)
    def test_cyber_jar_pending_ring(self):
        v=view(opposing=(Monster(0,D,True,True),),chain_sources=((False,4,0,34124316),))
        self.assertLess(ring_rank(v.opposing[0],v,RING),0)
        self.assertGreater(ring_rank(v.opposing[0],replace(v,opposing_life=2000),RING),0)

if __name__=="__main__":unittest.main()

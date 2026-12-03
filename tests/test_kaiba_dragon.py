import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_dragon import *
from ai.early_rules import RULE_PILOTS

BARREL=Card(81480460,2600,2200,7)
BEWD=Card(89631139,3000,2500,8)
DM=Card(46986414,2500,2100,7)
VORSE=Card(14898066,1900,1200,4)
RAT=Card(PREVENT_RAT,500,2000,4)
SNATCH_CARD=Card(SNATCH,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,
        card_types=((SNATCH,0x40002),(BARREL.code,0x21),(BEWD.code,0x11),
                    (DM.code,0x11),(VORSE.code,0x11),(RAT.code,0x11))),**kw)
def ranked(*pairs):
    return [ScoredChoice(c,{"base":n}) for c,n in pairs]

class DragonPolicy(unittest.TestCase):
    def test_registered(self):
        self.assertIn("kaiba_dragon",RULE_PILOTS)
    def test_barrel_before_any_normal_summon(self):
        v=view(own=(Monster(0,BARREL,True,True),),opposing=(Monster(0,BEWD,True,True),))
        r=ranked((Choice(0,"activate",BARREL),1),(Choice(1,"normal_summon",VORSE),1200),(Choice(2,"end_phase"),0))
        shared_dragon_preferences(v,r)
        self.assertEqual(max(r,key=lambda x:x.score).choice.index,0)
    def test_snatch_boss_even_if_ahead(self):
        v=view(own=(Monster(0,BEWD,True,True),),opposing=(Monster(0,DM,True,True),))
        self.assertGreater(snatch_rank(v.opposing[0],v),0)
    def test_snatch_prefers_strongest(self):
        v=view(opposing=(Monster(0,DM,True,True),Monster(1,BEWD,True,True)))
        self.assertGreater(snatch_rank(v.opposing[1],v),snatch_rank(v.opposing[0],v))
    def test_snatch_save_against_small_monster(self):
        v=view(own=(Monster(0,BEWD,True,True),),opposing=(Monster(0,VORSE,True,True),))
        self.assertLess(snatch_rank(v.opposing[0],v),0)
    def test_opening_rat(self):
        v=view(turn=1)
        r=ranked((Choice(0,"set_monster",RAT),100),(Choice(1,"normal_summon",VORSE),225),(Choice(2,"end_phase"),0))
        shared_dragon_preferences(v,r)
        self.assertEqual(max(r,key=lambda x:x.score).choice.index,0)

    def test_snatch_does_not_spend_on_weak_tribute_in_main2(self):
        invitation=Card(INVITATION,1500,1800,5)
        v=view(own=(Monster(0,Card(87564352,2500,800,4),True,True),
                    Monster(1,Card(5053103,2200,1500,4),True,True)),
               opposing=(Monster(0,RAT,True,False),),
               hand=(invitation,BARREL,SNATCH_CARD),normal_available=True,
               main_phase_2=True,life=6950,opposing_life=5850)
        self.assertLess(snatch_rank(v.opposing[0],v),0)

    def test_snatch_weak_victim_for_worthwhile_boss(self):
        skull=Card(70781052,2500,1200,6)
        v=view(own=(Monster(0,VORSE,True,True),),
               opposing=(Monster(0,RAT,True,False),),
               hand=(skull,SNATCH_CARD),normal_available=True,main_phase_2=True)
        self.assertGreater(snatch_rank(v.opposing[0],v),0)

    def test_snatch_weak_victim_if_immediate_lethal(self):
        v=view(own=(Monster(0,VORSE,True,True),),
               opposing=(Monster(0,RAT,True,False),),
               battle_available=True,opposing_life=1800)
        self.assertGreater(snatch_rank(v.opposing[0],v),0)

    def test_no_invitation_special_bonus_against_empty_field(self):
        invitation=Card(INVITATION,1500,1800,5)
        v=view(own=(Monster(0,VORSE,True,True),),
               hand=(invitation,),normal_available=True)
        choices=(Choice(0,"normal_summon",invitation),Choice(1,"end_phase"))
        result=score_choices(v,choices)
        self.assertLess(next(item.score for item in result if item.choice.index==0),0)

if __name__=="__main__":unittest.main()

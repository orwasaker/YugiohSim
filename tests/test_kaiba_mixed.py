import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_mixed import apply_mixed_monster_preferences, barrel_target_rank, MEGACYBER

BARREL=81480460
B=Card(BARREL,2600,2200,7)
M=Card(MEGACYBER,2200,1200,6)
RAT=Card(549481,500,2000,4)
OX=Card(5053103,1700,1000,4)
BLUE=Card(89631139,3000,2500,8)
JAR=Card(34124316,900,900,3)

def v(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,battle_available=True,normal_available=True),**kw)

def c(i,action,card=None,score=0,**kw):
    return ScoredChoice(Choice(i,action,card,**kw),{"base":score})

class MixedMonsterTests(unittest.TestCase):
    def test_barrel_before_predicted_lethal(self):
        view=v(own=(Monster(0,B,True,True),),opposing=(Monster(0,OX,True,True),))
        options=[c(0,"activate",B,100000,origin_zone=4,origin_slot=0),
                 c(1,"battle_phase",score=1010000)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[0].score,options[1].score)

    def test_barrel_does_not_override_disabled_or_no_safe_target(self):
        view=v(own=(Monster(0,B,True,True,disabled=True),),opposing=(Monster(0,OX,True,True),))
        a=c(0,"activate",B,-10000,origin_zone=4,origin_slot=0)
        options=[a,c(1,"battle_phase",score=200)]
        apply_mixed_monster_preferences(view,options)
        self.assertEqual(options[0].score,-10000)
        options=[a,c(1,"end_phase")]
        view=replace(view,own=(Monster(0,B,True,True),),life=500,
                     equip_links=((True,True,0,65169794),))
        apply_mixed_monster_preferences(view,options)
        self.assertEqual(options[0].score,-10000)

    def test_barrel_prioritizes_unbeatable_monster(self):
        view=v(own=(Monster(0,B,True,True),),opposing=(Monster(0,OX,True,True),Monster(1,BLUE,True,True)),
               effect_code=BARREL)
        options=[c(0,"effect_target",OX,1000000,slot=0,target_zone=4,opposing_target=True),
                 c(1,"effect_target",BLUE,0,slot=1,target_zone=4,opposing_target=True)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[1].score,options[0].score)

    def test_megacyber_before_normal_and_control_spell(self):
        view=v(own=(Monster(0,RAT,False,False),),
               opposing=(Monster(0,OX,True,True),Monster(1,OX,True,True),Monster(2,OX,True,True)))
        options=[c(0,"special_summon",M,65),c(1,"normal_summon",M,1000000),
                 c(2,"activate",Card(4031928,0,0,0),1100000)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[0].score,options[2].score)
        self.assertLess(options[1].score,0)

    def test_simultaneous_barrel_and_megacyber(self):
        view=v(own=(Monster(0,B,True,True),),
               opposing=(Monster(0,OX,True,True),Monster(1,OX,True,True),Monster(2,OX,True,True)))
        options=[c(0,"special_summon",M,65),c(1,"activate",B,100000,origin_zone=4,origin_slot=0),
                 c(2,"battle_phase",score=1000000)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[0].score,options[1].score)
        self.assertGreater(options[1].score,options[2].score)

    def test_megacyber_retained_before_imminent_cyber_jar_reset(self):
        view=v(own=(Monster(0,JAR,False,False),),
               opposing=(Monster(0,OX,True,True),Monster(1,OX,True,True),Monster(2,OX,True,True)))
        options=[c(0,"special_summon",M,65),c(1,"reposition",JAR,300,slot=0)]
        apply_mixed_monster_preferences(view,options)
        self.assertLess(options[0].score,options[1].score)

if __name__=="__main__":
    unittest.main()

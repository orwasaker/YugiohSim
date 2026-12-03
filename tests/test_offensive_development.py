import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.early_rules import offensive_control, tribute_groups
from ai.shared_decisions import apply_shared_preferences
from ai.predictive import initial, disruption_allowed, DELINQUENT_DUO, CONFISCATION, FORCEFUL_SENTRY

OX=Card(5053103,1700,1000,4)
SWORD=Card(50005633,1000,1600,6)
GADGET=Card(86281779,1800,2000,6)
BABY=Card(88819587,1200,700,3)
WALL=Card(549481,500,2000,4)
BLUE=Card(89631139,3000,2500,8)
TRAP=Card(14315573,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,5,
        card_types=tuple((c.code,0x11) for c in (OX,SWORD,GADGET,BABY,WALL,BLUE))+((TRAP.code,4),)),**kw)
def scored(index,action,card=None,score=0,**kw):
    return ScoredChoice(Choice(index,action,card,**kw),{"base":score})

class OffensiveDevelopment(unittest.TestCase):
    def test_megamorph_case_89(self):
        v=view(own=(Monster(0,OX,True,True),),opposing=(Monster(0,SWORD,True,True),),
               hand=(GADGET,BABY),battle_available=True,normal_available=True)
        r=apply_shared_preferences(v,[scored(0,"set_monster",GADGET,220),
            scored(1,"normal_summon",BABY,217.07),scored(2,"battle_phase",score=145),
            scored(3,"end_phase",score=0)])
        self.assertTrue(offensive_control(v))
        self.assertLess(r[0].score,0)
        self.assertEqual(max(r,key=lambda x:x.score).choice.index,1)
    def test_prefer_offense_over_ordinary_wall(self):
        v=view(own=(Monster(0,OX,True,True),),opposing=(Monster(0,SWORD,True,True),),
               hand=(BABY,WALL),normal_available=True,battle_available=True)
        r=apply_shared_preferences(v,[scored(0,"set_monster",WALL,250),
            scored(1,"normal_summon",BABY,215),scored(2,"battle_phase",score=145),
            scored(3,"end_phase",score=0)])
        self.assertGreater(r[1].score,r[0].score)
    def test_keep_attack_position_and_traps(self):
        v=view(own=(Monster(0,OX,True,True),),opposing=(Monster(0,SWORD,True,True),),
               main_phase_2=True,hand=(TRAP,))
        r=apply_shared_preferences(v,[scored(0,"reposition",OX,100,slot=0),
            scored(1,"set_spell_trap",TRAP,75),scored(2,"end_phase")])
        self.assertLess(r[0].score,0)
        self.assertGreater(r[1].score,0)
    def test_unknown_set_does_not_prevent_offense(self):
        v=view(own=(Monster(0,OX,True,True),),opposing=(Monster(0,None,False,False),),
               hand=(GADGET,BABY),normal_available=True,battle_available=True)
        self.assertTrue(offensive_control(v))
        r=apply_shared_preferences(v,[scored(0,"reposition",OX,100,slot=0),
            scored(1,"normal_summon",BABY,215),scored(2,"set_monster",GADGET,220),
            scored(3,"battle_phase",score=145),scored(4,"end_phase",score=0)])
        self.assertLess(r[0].score,0)
        self.assertEqual(max(r,key=lambda x:x.score).choice.index,1)
    def test_paid_disruption_under_visible_pressure_above_old_floor(self):
        v=view(life=2600,opposing_hand_count=5,opposing=(Monster(0,BLUE,True,True),))
        self.assertFalse(disruption_allowed(initial(v),DELINQUENT_DUO))
        self.assertTrue(disruption_allowed(initial(v),FORCEFUL_SENTRY))
    def test_not_ahead_against_real_threat(self):
        v=view(own=(Monster(0,OX,True,True),),opposing=(Monster(0,BLUE,True,True),))
        self.assertFalse(offensive_control(v))
        self.assertFalse(offensive_control(replace(v,opposing=(),stolen_slots=(0,))))
    def test_do_not_suppress_ordinary_defense_when_behind(self):
        v=view(own=(Monster(0,OX,True,True),),opposing=(Monster(0,BLUE,True,True),),
               hand=(WALL,),normal_available=True,battle_available=True)
        r=apply_shared_preferences(v,[scored(0,"set_monster",WALL,200),scored(1,"end_phase")])
        self.assertGreater(r[0].score,0)
    def test_paid_disruption_lp_floor(self):
        v=view(life=1100,opposing_hand_count=6,own=(Monster(0,BLUE,True,True),))
        for code in (DELINQUENT_DUO,CONFISCATION):
            self.assertFalse(disruption_allowed(initial(v),code))
        self.assertTrue(disruption_allowed(initial(v),FORCEFUL_SENTRY))

if __name__=="__main__":unittest.main()

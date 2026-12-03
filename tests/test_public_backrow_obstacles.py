import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.backrow_removal import critical_sweep_value, target_value, HEAVY_STORM, WAVE_MOTION, CHAIN_ENERGY, ROYAL_DECREE
from ai.shared_decisions import apply_shared_preferences
from ai.attack_lock_policy import LEVEL_LIMIT

J=Card(30113682,2200,1500,5)
M=Card(68516705,1300,1550,4)
S=Card(HEAVY_STORM,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,6,
        card_types=((J.code,0x11),(M.code,0x11),(HEAVY_STORM,2),(WAVE_MOTION,0x20002),
                    (CHAIN_ENERGY,0x20002),(ROYAL_DECREE,0x20004),(LEVEL_LIMIT,0x20002),(14315573,4))),**kw)
def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})

class PublicBackrowObstacles(unittest.TestCase):
    def test_wipe_before_lethal_battle(self):
        v=view(own=(Monster(0,J,True,True),),opposing_life=1000,opposing_backrow=(None,None),
               battle_available=True,hand=(S,))
        result=apply_shared_preferences(v,[scored(0,"activate",S,830,origin_zone=2),
                                           scored(1,"battle_phase",value=1050),scored(2,"end_phase")])
        self.assertGreater(result[0].score,result[1].score)
    def test_cannon_next_standby_lethal(self):
        v=view(life=3000,opposing_backrow=(WAVE_MOTION,),wave_motion_turns=((True,0,2),))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
        self.assertLess(critical_sweep_value(HEAVY_STORM,replace(v,wave_motion_turns=((True,0,1),))),0)
    def test_chain_energy_actual_hand_play(self):
        v=view(opposing_backrow=(CHAIN_ENERGY,),hand=(S,M),normal_available=True)
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
    def test_level_limit(self):
        v=view(opposing_backrow=(LEVEL_LIMIT,),hand=(S,M),normal_available=True)
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
    def test_decree_does_not_justify_storm(self):
        v=view(opposing_backrow=(ROYAL_DECREE,),own_backrow=(14315573,),ready_trap_codes=(14315573,))
        self.assertLess(critical_sweep_value(HEAVY_STORM,v),0)
        self.assertGreater(target_value(5318639,True,0,ROYAL_DECREE,True,v),35)

if __name__=="__main__":unittest.main()

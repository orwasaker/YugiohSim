import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.backrow_removal import critical_sweep_value, HEAVY_STORM, SNATCH, PREMATURE
from ai.kaiba_blueeyes import activation_value, DUSTER
from ai.shared_decisions import apply_shared_preferences
from ai.kaiba_original import shared_original_preferences, LAMP, mesmeric_rank

B=Card(89631139,3000,2500,8)
V=Card(14898066,1900,1200,4)
S=Card(HEAVY_STORM,0,0,0)
D=Card(DUSTER,0,0,0)
L=Card(LAMP,900,1400,3)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,
        card_types=((HEAVY_STORM,2),(DUSTER,2),(SNATCH,0x40002),(PREMATURE,0x40002),
                    (B.code,0x11),(V.code,0x11),(LAMP,0x21))),**kw)

class TacticalSweep(unittest.TestCase):
    def test_single_live_snatch_is_worth_heavy_storm(self):
        v=view(opposing=(Monster(0,B,True,True),),opposing_backrow=(SNATCH,),
               equip_links=((True,True,0,SNATCH),),hand=(S,),battle_available=True)
        self.assertGreater(activation_value(HEAVY_STORM,v),825)
        self.assertGreater(activation_value(DUSTER,v),825)
        result=apply_shared_preferences(v,[ScoredChoice(Choice(0,"activate",S,origin_zone=2),{"base":-10000}),
                                            ScoredChoice(Choice(1,"end_phase"),{"base":0})])
        self.assertGreater(result[0].score,0)
    def test_own_control_collateral_counts(self):
        v=view(own=(Monster(0,B,True,True),),opposing=(Monster(0,V,True,True),),
               own_backrow=(SNATCH,),own_face_up_backrow=(SNATCH,),opposing_backrow=(SNATCH,),
               equip_links=((True,True,0,SNATCH),(False,False,0,SNATCH)))
        self.assertLess(critical_sweep_value(HEAVY_STORM,v),0)
        self.assertGreater(critical_sweep_value(DUSTER,v),0)
    def test_no_live_link_no_special_sweep_bonus(self):
        self.assertLess(critical_sweep_value(HEAVY_STORM,view(opposing_backrow=(SNATCH,))),0)
    def test_net_card_advantage(self):
        v=view(own_backrow=(12345,),opposing_backrow=(None,None,None))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
        self.assertLess(critical_sweep_value(HEAVY_STORM,replace(v,opposing_backrow=(None,None))),0)
        v=replace(v,own_backrow=(HEAVY_STORM,12345))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v,Choice(0,"activate",S,origin_zone=8,origin_slot=0)),0)
    def test_own_snatch_protected_even_against_many_sets(self):
        v=view(own=(Monster(0,B,True,True),),own_backrow=(SNATCH,),
               own_face_up_backrow=(SNATCH,),opposing_backrow=(None,None,None,None,None),
               equip_links=((False,False,0,SNATCH),))
        self.assertLess(critical_sweep_value(HEAVY_STORM,v),0)
        self.assertGreater(critical_sweep_value(DUSTER,v),0)
    def test_toll_exception(self):
        v=view(own=(Monster(0,B,True,True),Monster(1,V,True,True)),own_backrow=(SNATCH,),
               own_face_up_backrow=(SNATCH,),opposing_backrow=(82003859,),
               equip_links=((False,False,0,SNATCH),))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
    def test_combined_enemy_equips_exception(self):
        weaker=Card(5053103,2700,1000,4)
        own=Card(97590747,1800,1000,4)
        v=view(own=(Monster(0,own,True,True),),opposing=(Monster(0,weaker,True,True),),
               opposing_backrow=(65169794,98495314),equip_links=((True,True,0,65169794),(True,True,0,98495314)),
               own_backrow=(12345,67890))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
    def test_battle_protection_equip_exception(self):
        m=Monster(0,Card(5053103,1700,1000,4),True,True,battle_protection=True)
        v=view(own=(Monster(0,V,True,True),),opposing=(m,),opposing_backrow=(21175632,),
               equip_links=((True,True,0,21175632),))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)
    def test_premature_single_live_target(self):
        v=view(opposing=(Monster(0,B,True,True),),opposing_backrow=(PREMATURE,),
               equip_links=((True,True,0,PREMATURE),))
        self.assertGreater(critical_sweep_value(DUSTER,v),0)
    def test_preserve_lamp_with_existing_blocker(self):
        v=view(own=(Monster(0,V,True,True),),hand=(L,),normal_available=True)
        result=[ScoredChoice(Choice(0,"set_monster",L),{"base":20})]
        shared_original_preferences(v,result)
        self.assertLess(result[0].score,0)
    def test_mesmeric_weak_targets_with_active_dominant_enemy(self):
        own=Monster(0,Card(70781052,2500,1200,6),True,True)
        v=view(own=(own,),opposing=(Monster(0,B,True,True),Monster(1,V,True,True)))
        self.assertLess(mesmeric_rank(v),0)

if __name__=="__main__":unittest.main()

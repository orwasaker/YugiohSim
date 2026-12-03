import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.consequences import pendant_damage, unsafe_materials, wipe_damage
from ai.backrow_removal import critical_sweep_value, HEAVY_STORM
from ai.kaiba_blueeyes import soul_options
from ai.early_rules import tribute_groups, invitation_material
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import apply_shared_preferences

P=65169794
OX=Card(5053103,1700,1000,4)
V=Card(14898066,2400,1200,4)
B=Card(89631139,3000,2500,8)
J=Card(30113682,2200,1500,5)
I=Card(52675689,1500,1800,5)
U=Card(23995348,4500,3800,12)
R=Card(549481,500,2000,4)
L=Card(97590747,1800,1000,4)
W=Card(78010363,1100,1200,4)
S=Card(HEAVY_STORM,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,6,
        card_types=tuple((c.code,0x21) for c in (OX,V,B,J,I,R,L,W))+((U.code,0x41),(P,0x40002),(HEAVY_STORM,2))),**kw)
def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})

class LethalConsequences(unittest.TestCase):
    def test_sweep_lethal(self):
        v=view(life=300,opposing_backrow=(P,None),equip_links=((True,True,0,P),))
        self.assertEqual(wipe_damage(HEAVY_STORM,v),500)
        self.assertLess(critical_sweep_value(HEAVY_STORM,v),0)
        self.assertGreater(critical_sweep_value(HEAVY_STORM,replace(v,life=501)),0)
    def test_two_pendants_and_control(self):
        v=view(life=1000,equip_links=((True,False,0,P),(True,True,1,P),(False,True,1,P)))
        self.assertTrue(unsafe_materials(v,(0,),(1,)))
        self.assertEqual(pendant_damage(v,(),(1,)),500)
    def test_soul_chooses_safe_enemy(self):
        v=view(life=150,own=(Monster(0,OX,True,True),),hand=(B,),normal_available=True,
               opposing=(Monster(0,V,True,True),Monster(1,OX,True,True)),equip_links=((True,True,0,P),))
        self.assertTrue(soul_options(v))
        self.assertTrue(all(t.slot==1 for _,t,_,_ in soul_options(v)))
    def test_own_tribute_not_lethal(self):
        v=view(life=500,own=(Monster(0,OX,True,True),),hand=(J,),normal_available=True,equip_links=((True,False,0,P),))
        self.assertFalse(tribute_groups(J,v))
    def test_invitation_prefers_normal_out(self):
        m=Monster(0,R,True,False)
        v=view(own=(m,),opposing=(Monster(0,OX,True,True),),hand=(I,L),normal_available=True,battle_available=True)
        self.assertFalse(invitation_material(v,m))
    def test_invitation_equal_atk_no_special_lock_bonus(self):
        m=Monster(0,R,True,False)
        v=view(own=(m,),opposing=(Monster(0,Card(87564352,1500,1000,4),True,True),),hand=(I,),normal_available=True)
        self.assertFalse(invitation_material(v,m))
    def test_invitation_single_strong_target(self):
        m=Monster(0,R,True,False)
        v=view(own=(m,),opposing=(Monster(0,B,True,True),),hand=(I,),normal_available=True)
        self.assertFalse(invitation_material(v,m))
        self.assertFalse(tribute_groups(I,v))
        two=replace(v,opposing=v.opposing+(Monster(1,W,True,True),))
        self.assertFalse(invitation_material(two,m))
        self.assertFalse(tribute_groups(I,two))
    def test_invitation_preserves_level_five_or_higher(self):
        for body in (J,B,U,I):
            m=Monster(0,body,True,False)
            v=view(own=(m,),opposing=(Monster(0,B,True,True),),hand=(I,),normal_available=True,stolen_slots=(0,))
            self.assertFalse(invitation_material(v,m))
            self.assertFalse(tribute_groups(I,v))
            self.assertFalse(tribute_groups(I,v,defensive=True))
    def test_invitation_preserves_position_change_out(self):
        gadget=Monster(0,Card(86281779,1800,2000,5),True,False)
        v=view(own=(gadget,),opposing=(Monster(0,I,True,True),Monster(1,W,True,True)),hand=(I,),normal_available=True,battle_available=True)
        self.assertFalse(tribute_groups(I,v))
        self.assertFalse(invitation_material(replace(v,opposing=(Monster(0,OX,True,True),)),gadget))
    def test_invitation_no_flat_bonus(self):
        v=view(own=(Monster(0,R,True,False),),opposing=(Monster(0,B,True,True),),hand=(I,J),normal_available=True)
        result=apply_shared_preferences(v,[scored(0,"normal_summon",I,220),scored(1,"normal_summon",J,230),scored(2,"end_phase")])
        self.assertGreater(result[1].score,result[0].score)
    def test_preserve_normal_for_borrowed_body(self):
        v=view(own=(Monster(0,OX,True,True),Monster(1,U,True,True)),stolen_slots=(1,),
               hand=(J,I),normal_available=True,battle_available=True,opposing_life=8000)
        r=apply_shared_preferences(v,[scored(0,"set_monster",I,220),scored(1,"normal_summon",J,-10000),
                                       scored(2,"battle_phase",value=145),scored(3,"end_phase")])
        self.assertGreater(r[2].score,r[0].score)

if __name__=="__main__":unittest.main()

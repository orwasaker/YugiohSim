import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_fusion import *
from ai.early_fusion import fusion_options
from ai.search_policy import search_rank
from ai.floodgates import IMPERIAL_ORDER

TD=Card(THUNDER,1600,1500,5)
G=Card(SUB,1200,1000,4)
P=Card(POLY,0,0,0)
T=Card(TWIN,2800,2100,7)
H=Card(HORSEMAN,2000,1700,6)
B=Card(89631139,3000,2500,8)
U=Card(ULTIMATE,4500,3800,12)
OX=Card(5053103,1700,1000,4)
MH=Card(68516705,1300,1550,4)
AXE=Card(40619825,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,
        card_types=((POLY,2),(TD.code,0x21),(G.code,0x21),(T.code,0x41),
                    (H.code,0x41),(B.code,0x11),(U.code,0x41),
                    (OX.code,0x11),(MH.code,0x11),(AXE.code,0x40002))),**kw)

class FusionPolicy(unittest.TestCase):
    def test_thunder_only_two_remaining(self):
        for count in (0,1,2):
            v=view(hand=(TD,),own_deck_counts=((THUNDER,count),))
            result=[ScoredChoice(Choice(0,"activate",TD,origin_zone=2),{"base":100}),
                    ScoredChoice(Choice(1,"end_phase"),{"base":0})]
            shared_fusion_preferences(v,result)
            self.assertEqual(result[0].score>0,count==2)
    def test_hand_horseman_is_good_on_empty_field(self):
        self.assertTrue(fusion_options(view(hand=(P,OX,MH),extra_cards=(H,))))
    def test_horseman_not_waste_field_ox(self):
        self.assertFalse(fusion_options(view(hand=(P,MH),own=(Monster(0,OX,True,True),),extra_cards=(H,))))
    def test_horseman_not_into_blue_eyes(self):
        v=view(hand=(P,OX,MH),extra_cards=(H,),opposing=(Monster(0,B,True,True),))
        self.assertFalse(fusion_options(v))
    def test_horseman_can_use_equip_to_answer_threat(self):
        target=Monster(0,Card(70781052,2500,1200,6),True,True)
        v=view(hand=(P,OX,MH,AXE),extra_cards=(H,),opposing=(target,))
        self.assertTrue(fusion_options(v))
        self.assertFalse(fusion_options(replace(v,opposing_backrow=(IMPERIAL_ORDER,))))
    def test_keep_separate_blue_eyes(self):
        v=view(hand=(P,),extra_cards=(U,),own=tuple(Monster(i,B,True,True) for i in range(3)))
        self.assertFalse(fusion_options(v))
    def test_equipped_control_is_not_free_fusion_material(self):
        v=view(hand=(P,MH),extra_cards=(H,),own=(Monster(0,OX,True,True),),
               stolen_slots=(0,),equipped_control_slots=(0,))
        self.assertFalse(fusion_options(v))
        self.assertTrue(fusion_options(replace(v,equipped_control_slots=())))
    def test_exact_recipe_preserves_substitute(self):
        v=view(hand=(P,TD,TD,G),extra_cards=(T,))
        self.assertTrue(fusion_options(v))
        self.assertEqual([c.code for _,_,c in fusion_options(v)[0][2]],[THUNDER,THUNDER])
    def test_full_backrow_blocks_hand_poly(self):
        v=view(hand=(P,TD,TD),extra_cards=(T,),
               backrow_slots=tuple((False,i,12345,False) for i in range(5)))
        self.assertFalse(fusion_options(v))
    def test_emergency_fusion_not_needed_if_single_set_saves(self):
        v=view(hand=(P,OX,G),extra_cards=(H,),opposing=(Monster(0,U,True,True),),
               life=3700,normal_available=True,battle_available=True)
        self.assertFalse(fusion_options(v))
    def test_emergency_fusion_allowed_without_normal(self):
        v=view(hand=(P,OX,G),extra_cards=(H,),opposing=(Monster(0,U,True,True),),
               life=3700,normal_available=False,battle_available=True)
        self.assertTrue(fusion_options(v))
    def test_reborn_strong_body_beats_expensive_weak_fusion(self):
        from ai.decks.yugi_set1 import revive_rank
        v=view(hand=(P,MH),extra_cards=(H,),own=(Monster(0,U,True,True),),
               opposing=(Monster(0,T,True,True),Monster(1,OX,True,True)),
               own_grave=(B,OX),battle_available=True,life=3400,opposing_life=7000)
        self.assertGreater(revive_rank(B,v),revive_rank(OX,v))
    def test_equip_is_cheaper_than_field_horseman(self):
        v=view(hand=(P,MH,AXE),extra_cards=(H,),own=(Monster(0,OX,True,True),),
               opposing=(Monster(0,OX,True,True),),battle_available=True)
        self.assertFalse(fusion_options(v))
        self.assertTrue(fusion_options(replace(v,hand=(P,MH))))
    def test_search_completes_fusion(self):
        v=view(hand=(P,TD),extra_cards=(T,))
        self.assertGreater(search_rank(G,v,"kaiba_fusion",26202165),search_rank(OX,v,"kaiba_fusion",26202165))
        self.assertGreater(search_bonus(v,G),0)
        self.assertEqual(search_bonus(replace(v,opposing_backrow=(IMPERIAL_ORDER,)),G),0)

if __name__=="__main__":unittest.main()

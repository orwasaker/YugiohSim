import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.early_rules import material_cost
from ai.kaiba_position import block_target_rank, share_material_rank, doomed_target_rank
from ai.kaiba_equip import best_combo
from ai.backrow_removal import target_value
from ai.shared_decisions import _strongest_lethal_removal, _preserve_tribute_resources, _avoid_topdeck_equips, apply_shared_preferences

OX=Card(5053103,1700,1000,4)
J=Card(30113682,2200,1500,5)
B=Card(89631139,3000,2500,8)
S=Card(26202165,1000,600,3)
G=Card(95178994,1000,100,2)
H=Card(68516705,1300,1550,4)
I=Card(52675689,1500,1800,5)
P=Card(62762898,2000,1300,5)
MST=5318639
AXE=40619825
SWORD=98495314
PENDANT=65169794
DOOMED=79759861
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,8,
        card_types=tuple((c.code,0x21) for c in (OX,J,B,S,G,H,I,P))+
        ((MST,0x10002),(AXE,0x40002),(SWORD,0x40002),(PENDANT,0x40002),(DOOMED,2))),**kw)
def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})

class PositionFollowups(unittest.TestCase):
    def test_block_attack_strongest_not_weak_recruiter(self):
        own=(Monster(0,OX,True,True),)
        judge=Monster(1,J,True,True)
        sangan=Monster(0,S,True,True)
        v=view(own=own,opposing=(judge,sangan),battle_available=True)
        self.assertGreater(block_target_rank(v,judge),0)
        self.assertLess(block_target_rank(v,sangan),0)
        self.assertLess(block_target_rank(replace(v,opposing=(judge,Monster(2,B,True,True))),judge),0)
    def test_germ_full_recruitment_only(self):
        m=Monster(0,G,False,False)
        v=view(own=(m,),opposing=(Monster(0,J,True,True),),own_deck_counts=((G.code,2),))
        self.assertLess(share_material_rank(v,m),0)
        other=replace(v,own_deck_counts=((G.code,1),))
        self.assertGreater(share_material_rank(other,m),0)
        self.assertGreater(material_cost(m,v),material_cost(m,other))
    def test_lethal_target_stronger(self):
        v=view(life=3800,opposing=(Monster(0,H,True,True),Monster(1,B,True,True)),effect_code=DOOMED)
        self.assertGreater(doomed_target_rank(v,v.opposing[1]),doomed_target_rank(v,v.opposing[0]))
        r=[scored(0,"effect_target",H,1020,slot=0,target_zone=4,opposing_target=True),
           scored(1,"effect_target",B,1020,slot=1,target_zone=4,opposing_target=True)]
        _strongest_lethal_removal(v,r)
        self.assertGreater(r[1].score,r[0].score)
    def test_mst_new_set_order_and_threatening_equipment(self):
        v=view(opponent_turn=True,opposing_backrow=(None,None,None),opposing_newly_set_backrow_slots=(1,2))
        self.assertGreater(target_value(MST,True,1,None,False,v),target_value(MST,True,2,None,False,v))
        self.assertGreater(target_value(MST,True,2,None,False,v),target_value(MST,True,0,None,False,v))
        enemy=Monster(0,replace(OX,attack=3700),True,True)
        v=view(opposing=(enemy,),opposing_backrow=(AXE,AXE),equip_links=((True,True,0,AXE),(True,True,0,AXE)))
        self.assertGreaterEqual(target_value(MST,True,0,AXE,True,v),100)
    def test_equip_after_tribute(self):
        v=view(own=(Monster(0,G,True,True),),hand=(P,Card(SWORD,0,0,0)),normal_available=True,battle_available=True,opposing_life=1350)
        r=[scored(0,"activate",Card(SWORD,0,0,0),1250),scored(1,"normal_summon",P,1050),scored(2,"battle_phase",value=145)]
        _preserve_tribute_resources(v,r)
        self.assertGreater(r[1].score,r[0].score)
    def test_prefer_non_recycling_equip(self):
        v=view()
        self.assertEqual(best_combo(v,OX,2000,codes=(SWORD,PENDANT))[1],(PENDANT,))
        r=[scored(0,"activate",Card(SWORD,0,0,0),1250),scored(1,"activate",Card(PENDANT,0,0,0),1250)]
        _avoid_topdeck_equips(v,r)
        self.assertGreater(r[1].score,r[0].score)
    def test_parrot_over_invitation(self):
        v=view(own=(Monster(0,H,True,True),),hand=(I,P),opposing=(Monster(0,Card(549481,500,2000,4),True,False),),
               normal_available=True,battle_available=True)
        r=apply_shared_preferences(v,[scored(0,"set_monster",I,218),scored(1,"normal_summon",P,216.5),scored(2,"end_phase")])
        self.assertGreater(r[1].score,r[0].score)

    def test_quick_removal_end_phase_only_for_sets(self):
        from ai.backrow_removal import quick_removal_priority
        c=Choice(0,"chain",Card(MST,0,0,0),origin_zone=8,origin_slot=0)
        v=view(opponent_turn=True,opposing_backrow=(None,),opposing_newly_set_backrow_slots=(0,))
        self.assertLess(quick_removal_priority(c,v),0)
        self.assertGreater(quick_removal_priority(c,replace(v,end_phase=True)),0)
        self.assertGreater(quick_removal_priority(c,replace(v,threatened_own_backrow_slots=(0,))),0)
        self.assertGreater(quick_removal_priority(c,replace(v,chain_sources=((True,8,2,19613556),))),0)
        self.assertLess(quick_removal_priority(c,replace(v,end_phase=True,reserved_backrow_targets=((True,0),))),0)
    def test_reserved_backrow_uses_another_target(self):
        v=view(opponent_turn=True,end_phase=True,opposing_backrow=(None,None),
               opposing_newly_set_backrow_slots=(0,1),reserved_backrow_targets=((True,0),))
        self.assertLess(target_value(MST,True,0,None,False,v),0)
        self.assertGreater(target_value(MST,True,1,None,False,v),0)
    def test_block_attack_preserves_invitation_defense(self):
        own=Monster(0,I,True,False)
        ox=Monster(0,OX,True,True)
        second=Monster(1,OX,True,True)
        v=view(own=(own,),opposing=(ox,second),battle_available=True)
        self.assertLess(block_target_rank(v,ox),0)
        self.assertLess(block_target_rank(replace(v,own=(replace(own,in_attack=True),)),ox),0)
    def test_decline_axe_grave_recycle(self):
        v=view(effect_code=AXE)
        r=apply_shared_preferences(v,[scored(0,"yes",value=900,source_code=AXE),scored(1,"no",value=0,source_code=AXE)])
        self.assertGreater(r[1].score,r[0].score)

if __name__=="__main__":unittest.main()

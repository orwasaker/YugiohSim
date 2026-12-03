import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_position import (BLOCK_ATTACK, SHARE_PAIN, DOOMED, MAIDEN, FAKE_TRAP,
    block_target_rank, share_value, share_material_rank, doomed_value,
    doomed_target_rank, shared_position_preferences)
from ai.early_rules import RULE_PILOTS

OX=Card(5053103,1700,1000,4)
BLUE=Card(89631139,3000,2500,8)
JUDGE=Card(30113682,2200,1500,5)
BABY=Card(88819587,1200,700,3)
DISK=Card(76446915,1350,1000,4)
M=Card(MAIDEN,0,100,1)
D=Card(DOOMED,0,0,0)
S=Card(SHARE_PAIN,0,0,0)
B=Card(BLOCK_ATTACK,0,0,0)
F=Card(FAKE_TRAP,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,6,
        card_types=tuple((c.code,0x11) for c in (OX,BLUE,JUDGE,BABY,DISK))+((M.code,0x21),(D.code,2),(S.code,2),(B.code,2),(F.code,4))),**kw)
def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})
def scores(v,*items):
    result=list(items)
    shared_position_preferences(v,result)
    return [x.score for x in result]

class PositionControl(unittest.TestCase):
    def test_registered(self):
        self.assertIn("kaiba_inifu",RULE_PILOTS)
    def test_block_attack_creates_battle_out(self):
        t=Monster(0,JUDGE,True,True)
        v=view(own=(Monster(0,OX,True,True),),opposing=(t,),battle_available=True)
        self.assertGreater(block_target_rank(v,t),0)
        self.assertLess(block_target_rank(replace(v,own=(Monster(0,BLUE,True,True),)),t),0)
        self.assertLess(block_target_rank(replace(v,battle_available=False),t),0)
    def test_share_pain_weak_body_for_boss_not_weakest_other_enemy(self):
        own=Monster(0,M,False,False)
        enemy=Monster(0,BLUE,True,True)
        v=view(own=(own,),opposing=(enemy,),life=5000)
        self.assertGreater(share_value(v),0)
        self.assertLess(share_value(replace(v,opposing=(enemy,Monster(1,None,False,False)))),0)
    def test_share_pain_borrowed_and_safe(self):
        m=Monster(0,OX,True,True)
        v=view(own=(m,),opposing=(Monster(0,BABY,True,True),),stolen_slots=(0,))
        self.assertGreater(share_material_rank(v,m),0)
        self.assertLess(share_material_rank(replace(v,life=500,equip_links=((True,False,0,65169794),)),m),0)
    def test_doomed_needs_discard_and_target(self):
        target=Monster(0,BLUE,True,True)
        v=view(hand=(D,BABY),opposing=(target,),normal_available=True,battle_available=True)
        c=Choice(0,"activate",D,origin_zone=2,origin_slot=0)
        self.assertGreater(doomed_value(v,c),0)
        self.assertLess(doomed_value(replace(v,hand=(D,)),c),0)
        self.assertLess(doomed_target_rank(replace(v,life=500,equip_links=((True,True,0,65169794),)),target),0)
    def test_maiden_no_attack_and_hold_empty_field(self):
        v=view(hand=(M,),normal_available=True)
        self.assertLess(max(scores(v,scored(0,"normal_summon",M,999),scored(1,"set_monster",M,999))),0)
        v=replace(v,opposing=(Monster(0,BLUE,True,True),))
        self.assertGreater(scores(v,scored(0,"set_monster",M,0))[0],0)
        v=replace(v,own=(Monster(0,M,False,False),))
        self.assertLess(scores(v,scored(0,"reposition",M,999,slot=0))[0],0)
    def test_maiden_prefers_defense_against_two(self):
        v=view(hand=(M,DISK),opposing=(Monster(0,BLUE,True,True),Monster(1,JUDGE,True,True)),normal_available=True)
        self.assertGreater(scores(v,scored(0,"set_monster",M,10),scored(1,"set_monster",DISK,100))[0],100)
    def test_fake_trap_always_legal_chain(self):
        self.assertGreater(scores(view(),scored(0,"chain",F,-100),scored(1,"pass_chain"))[0],0)

if __name__=="__main__":unittest.main()

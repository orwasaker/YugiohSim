import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Choice
from ai.early_rules import *
from ai.early_fusion import POLY, fusion_options, fusion_intent
from ai.decks.yugi_set1 import revive_rank, control_rank
from ai.decks.early_era import score_choices
from ai.observation import Observation

NEO=Card(50930991,1700,1000,4)
BUG_CARD=Card(BUG,450,600,2)
ELF=Card(15025844,800,2000,4)
WEAK=Card(40374923,1200,800,3)
STRONG=Card(112,3000,2500,8)
END=Choice(99,"end_phase")
PASS=Choice(98,"pass_chain")
def m(card,slot=0,attack=True,face=True):
    return Monster(slot,card,face,attack)
def spell(code):
    return Card(code,0,0,0)
def view(own=(),opp=(),hand=(),**kwargs):
    types=tuple((c.code,0x200021 if c.code==BUG else 0x11) for c in (NEO,BUG_CARD,ELF,WEAK,STRONG))
    types+=tuple((c,4 if c in (TRAP_HOLE,TWO_PRONGED) else 2) for c in SPELL_VALUES)
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),5,8000,8000,2,
                   card_types=types,races=((NEO.code,2),(ELF.code,2)),
                   normal_available=True,battle_available=True),**kwargs)

GAIA = Card(6368038,2300,2100,7)
CURSE = Card(28279543,2000,1500,5)
CHAMPION = Card(66889139,2600,2100,7)
HANE = Card(HANE_HANE,450,500,2)
MASTER = Card(TRAP_MASTER,500,400,3)
BOSS = Card(12345,2500,1200,6)
POLY_CARD = spell(POLY)
POLY_ACTION = Choice(0,"activate",POLY_CARD)
def fv(own=(),opp=(),hand=(),**kwargs):
    v=view(own,opp,hand,**kwargs)
    return replace(v,extra_cards=(CHAMPION,),card_types=v.card_types+(
        (GAIA.code,17),(CURSE.code,17),(CHAMPION.code,0x41),(POLY,2),
        (HANE.code,0x200021),(MASTER.code,0x200021),(BOSS.code,17),(82732705,4)))
def choose(v,*choices, intents=None):
    return max(score_choices(v,choices,"yugi_cpu02",planning=True,plan_intents=intents),key=lambda x:x.score).choice

class SetTwoRules(unittest.TestCase):
    def test_both_in_hand_and_intent(self):
        v=fv(hand=(GAIA,CURSE,POLY_CARD,NEO))
        intents={}
        self.assertEqual(choose(v,POLY_ACTION,Choice(1,"normal_summon",NEO),END,intents=intents),POLY_ACTION)
        self.assertEqual(intents[0]["code"],CHAMPION.code)
        self.assertEqual(set(intents[0]["materials"]),{(2,0,GAIA.code),(2,1,CURSE.code)})
    def test_two_field_materials_preserve_damage(self):
        self.assertFalse(fusion_options(fv((m(GAIA),m(CURSE,1)),hand=(POLY_CARD,))))
    def test_fusion_breaks_wall(self):
        v=fv((m(GAIA),m(CURSE,1)),(m(BOSS),),(POLY_CARD,))
        self.assertTrue(fusion_options(v))
        self.assertTrue(has_out(v,v.opposing[0]))
    def test_reborn_and_control_supply_fusion_materials(self):
        v=fv(opp=(m(BOSS),),hand=(GAIA,POLY_CARD,spell(REBORN)),own_grave=(CURSE,))
        self.assertGreater(revive_rank(CURSE,v),300)
        v=fv(opp=(m(CURSE),),hand=(GAIA,POLY_CARD,spell(CHANGE)))
        self.assertGreater(control_rank(v.opposing[0],v),400)
    def test_hane_preferred_against_tribute(self):
        v=fv(opp=(m(BOSS),),hand=(HANE,BUG_CARD))
        self.assertEqual(choose(v,Choice(0,"set_monster",HANE),Choice(1,"set_monster",BUG_CARD),END).card,HANE)
    def test_bug_preferred_against_low_level(self):
        v=fv(opp=(m(STRONG),),hand=(HANE,BUG_CARD))
        v=replace(v,opposing=(m(replace(STRONG,level=4)),))
        self.assertEqual(choose(v,Choice(0,"set_monster",HANE),Choice(1,"set_monster",BUG_CARD),END).card,BUG_CARD)
    def test_hane_bounces_destruction_protected_monster(self):
        target=replace(m(BOSS),effect_protection=True)
        v=fv(opp=(target,),hand=(HANE,BUG_CARD))
        self.assertTrue(flip_removable(HANE_HANE,target,v))
        self.assertFalse(flip_removable(BUG,target,v))
        self.assertEqual(choose(v,Choice(0,"set_monster",HANE),Choice(1,"set_monster",BUG_CARD),END).card,HANE)
    def test_hane_no_revival_without_followup(self):
        v=fv(opp=(m(BOSS),),own_grave=(HANE,))
        self.assertLess(revive_rank(HANE,v),0)
    def test_trap_master_prefers_enemy_and_own_spell_if_forced(self):
        v=fv(effect_code=TRAP_MASTER,backrow_slots=((True,0,None,False),(False,0,TRAP_HOLE,False),(False,1,YAMI,False)))
        enemy=Choice(0,"effect_target",slot=0,opposing_target=True,target_zone=8)
        own_trap=Choice(1,"effect_target",spell(TRAP_HOLE),slot=0,target_zone=8)
        own_spell=Choice(2,"effect_target",spell(YAMI),slot=1,target_zone=8)
        self.assertEqual(choose(v,enemy,own_trap,own_spell),enemy)
        self.assertEqual(choose(v,own_trap,own_spell),own_spell)
    def test_no_voluntary_trap_master_flip_without_target(self):
        v=fv((m(MASTER,attack=False,face=False),),backrow_slots=((False,0,TRAP_HOLE,False),))
        self.assertEqual(choose(v,Choice(0,"reposition",MASTER,slot=0),END),END)
    def test_trap_master_only_enemy_spells_not_useful(self):
        v=fv((m(MASTER,attack=False,face=False),),backrow_slots=((True,0,YAMI,True),))
        self.assertFalse(trap_master_targets(v))
        self.assertEqual(choose(v,Choice(0,"reposition",MASTER,slot=0),END),END)
    def test_pronged_does_not_reuse_targets(self):
        v=fv((m(WEAK),m(ELF,1,attack=False)),(m(BOSS),),opponent_turn=True,
             normal_available=False,battle_available=False,pronged_reserved_own=(0,1),pronged_reserved_enemy=(0,))
        self.assertEqual(choose(v,Choice(0,"chain",spell(TWO_PRONGED)),PASS),PASS)
    def test_distinct_pronged_second_activation(self):
        v=fv((m(WEAK),m(ELF,1,attack=False),m(WEAK,2),m(WEAK,3)),
             (m(BOSS),m(STRONG,1)),opponent_turn=True,normal_available=False,battle_available=False,
             pronged_reserved_own=(0,1),pronged_reserved_enemy=(0,))
        self.assertEqual(choose(v,Choice(0,"chain",spell(TWO_PRONGED)),PASS).action,"chain")
    def test_yami_actual_races(self):
        doma=Card(16972957,1600,1400,5)
        v=fv(own_face_up_backrow=(YAMI,),races=((doma.code,4),(NEO.code,2)))
        self.assertEqual(boosted(doma,v).attack,1400)
        self.assertEqual(boosted(NEO,v).attack,1900)

if __name__=="__main__":
    unittest.main()

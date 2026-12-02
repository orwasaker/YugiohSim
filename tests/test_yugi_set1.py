import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import *
from ai.decks.early_era import score_choices
from ai.decks.yugi_set1 import revive_rank, control_rank, raigeki_worth

NEO=Card(50930991,1700,1000,4)
SKULL=Card(70781052,2500,1200,6)
GAIA=Card(6368038,2300,2100,7)
BUG_CARD=Card(BUG,450,600,2)
ELF=Card(15025844,800,2000,4)
FAIRY=Card(123,2300,2000,4)
FIEND=Card(124,1300,1400,4)
WEAK=Card(40374923,1200,800,3)
ENEMY=Card(111,2000,1500,4)
STRONG=Card(112,3000,2500,8)
END=Choice(99,"end_phase")
PASS=Choice(98,"pass_chain")
def m(card,slot=0,attack=True,face=True):
    return Monster(slot,card,face,attack)
def spell(code):
    return Card(code,0,0,0)
def view(own=(),opp=(),hand=(),**kwargs):
    types=tuple((c.code,0x21 if c.code==BUG else 0x11) for c in (NEO,SKULL,GAIA,BUG_CARD,ELF,FAIRY,FIEND,WEAK,ENEMY,STRONG))
    types+=tuple((c,4 if c in (TRAP_HOLE,TWO_PRONGED) else 2) for c in SPELL_VALUES)
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),5,8000,8000,2,
                   card_types=types,races=((NEO.code,2),(ELF.code,2),(FAIRY.code,4),(FIEND.code,8)),
                   normal_available=True,battle_available=True),**kwargs)
def choose(v,*choices):
    return max(score_choices(v,choices,"yugi_cpu01",planning=True),key=lambda x:x.score).choice

class SetOneRules(unittest.TestCase):
    def test_equal_tribute_veto(self):
        v=view((m(NEO),),hand=(Card(555,1700,1200,5),))
        self.assertEqual(choose(v,Choice(0,"normal_summon",v.hand[0]),END),END)
    def test_stolen_tribute(self):
        v=view((m(STRONG),),hand=(SKULL,),stolen_slots=(0,),battle_available=False)
        self.assertEqual(choose(v,Choice(0,"normal_summon",SKULL),END).action,"normal_summon")
    def test_two_tributes(self):
        v=view((m(NEO),m(NEO,1)),hand=(GAIA,))
        self.assertEqual(choose(v,Choice(0,"normal_summon",GAIA),END),END)
    def test_defensive_tribute_requires_wall(self):
        wall=Card(777,1000,2500,5)
        v=view((m(WEAK),),(m(ENEMY),),(wall,))
        self.assertTrue(tribute_groups(wall,v,defensive=True))
        self.assertFalse(tribute_groups(wall,replace(v,opposing=(m(STRONG),)),defensive=True))
    def test_flip_revival_requires_tribute(self):
        v=view(opp=(m(ENEMY),),hand=(SKULL,),own_grave=(BUG_CARD,))
        self.assertGreater(revive_rank(BUG_CARD,v),0)
        self.assertLess(revive_rank(BUG_CARD,replace(v,normal_available=False)),0)
        self.assertLess(revive_rank(BUG_CARD,replace(v,hand=(GAIA,))),0)
        self.assertGreater(revive_rank(BUG_CARD,replace(v,own=(m(WEAK),),hand=(GAIA,))),0)
    def test_yami(self):
        v=view(hand=(NEO,spell(YAMI)))
        self.assertFalse(simple_field_worthwhile(YAMI,v))
        self.assertTrue(simple_field_worthwhile(YAMI,replace(v,own=(m(NEO),))))
        self.assertFalse(simple_field_worthwhile(YAMI,replace(v,own=(m(FAIRY),m(FIEND,1)))))
        self.assertTrue(simple_field_worthwhile(YAMI,replace(v,own=(m(FIEND),m(replace(FAIRY,attack=500,defense=500),1)))))
        self.assertTrue(simple_field_worthwhile(YAMI,replace(v,opposing_backrow=(86318356,))))
        self.assertFalse(simple_field_worthwhile(YAMI,replace(v,opposing_backrow=(YAMI,))))
    def test_draw_and_negation(self):
        pot=Choice(0,"activate",spell(POT))
        charity=Choice(1,"activate",spell(CHARITY))
        v=view(hand=(pot.card,charity.card))
        self.assertEqual(choose(v,pot,charity,END),pot)
        self.assertEqual(choose(replace(v,opposing_backrow=(61740673,)),pot,charity,END),END)
    def test_raigeki(self):
        v=view(opp=(m(ENEMY),m(WEAK,1)),hand=(spell(RAIGEKI),))
        self.assertGreater(raigeki_worth(v),0)
        self.assertGreater(raigeki_worth(replace(v,opposing=(m(STRONG),))),0)
        self.assertLess(raigeki_worth(replace(v,own=(m(SKULL),),opposing=(m(WEAK),))),0)
    def test_swords_not_just_defense_position(self):
        v=view((m(ELF,attack=False,face=False),),(m(WEAK),),hand=(spell(SWORDS),))
        self.assertFalse(on_defensive(v))
        self.assertTrue(on_defensive(replace(v,opposing=(m(STRONG),))))
    def test_trap_hole_and_pronged(self):
        hole=Choice(0,"chain",spell(TRAP_HOLE))
        pronged=Choice(1,"chain",spell(TWO_PRONGED))
        v=view((m(WEAK),m(ELF,1,attack=False)),(m(ENEMY),),hand=(SKULL,),opponent_turn=True,normal_available=False,battle_available=False)
        self.assertEqual(choose(v,hole,PASS),hole)
        self.assertEqual(choose(v,pronged,PASS),PASS)
        self.assertEqual(choose(replace(v,hand=(),opposing=(m(STRONG),)),pronged,PASS),pronged)
    def test_skill_drain(self):
        v=view(opp=(m(STRONG),),hand=(BUG_CARD,),opponent_turn=True,normal_available=False,battle_available=False)
        self.assertTrue(has_out(v,v.opposing[0]))
        self.assertFalse(has_out(replace(v,opposing_backrow=(82732705,)),v.opposing[0]))
    def test_control_unknown_set(self):
        v=view(opp=(m(None,attack=False,face=False),))
        self.assertLess(control_rank(v.opposing[0],v),0)
        self.assertGreater(control_rank(v.opposing[0],replace(v,hand=(SKULL,))),0)
    def test_discard(self):
        v=view(hand=(WEAK,NEO,BUG_CARD,SKULL,spell(RAIGEKI),spell(REBORN)))
        picks=best_discards(v,range(len(v.hand)),2)
        self.assertNotIn(4,picks)
        self.assertNotIn(5,picks)
        self.assertIn(0,picks)
    def test_stronger_attacker_preferred_to_wall(self):
        v=view(opp=(m(WEAK),),hand=(NEO,ELF))
        attack=Choice(0,"normal_summon",NEO)
        wall=Choice(1,"set_monster",ELF)
        self.assertEqual(choose(v,attack,wall,END),attack)
    def test_reborn_keeps_flip_for_direct_tribute(self):
        v=view(own=(m(WEAK),),hand=(SKULL,spell(REBORN)),own_grave=(BUG_CARD,),normal_available=True)
        self.assertGreater(revive_rank(BUG_CARD,v),0)
        self.assertLess(revive_rank(BUG_CARD,replace(v,stolen_slots=(0,))),0)
    def test_bug_no_target(self):
        v=view((m(BUG_CARD,attack=False,face=False),))
        self.assertEqual(choose(v,Choice(0,"reposition",BUG_CARD,slot=0),END),END)

if __name__=="__main__":
    unittest.main()

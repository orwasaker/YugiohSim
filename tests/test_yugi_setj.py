"""Set J and shared policy regressions."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import *
from ai.early_defense import kuriboh_worth, simple_lp_value, circle_worth, defensive_out
from ai.decks.early_era import score_choices

PETIT=Card(75356564,600,700,2)
REAP=Card(REAPER,1380,1930,5)
MASTER=Card(TRAP_MASTER,500,400,3)
KURI=Card(KURIBOH,300,200,1)
ELF=Card(15025844,800,2000,4)
NEO=Card(50930991,1700,1000,4)
GAIA=Card(6368038,2300,2100,7)
DARK=Card(46986414,2500,2100,7)
BEAVER=Card(32452818,1200,1500,4)
BOSS=Card(70781052,2500,1200,6)
WEAK=Card(90357090,1200,800,3)
DIAN=Card(84257639,0,0,0)
FLAME=Card(73134081,0,0,0)
CIRCLE=Card(SPELLBINDING,0,0,0)
END=Choice(99,"end_phase")
PASS=Choice(98,"pass_chain")
SOGEN=86318356

def m(c,slot=0,attack=True,face=True,**kw):
    return Monster(slot,c,face,attack,**kw)

def view(own=(),opp=(),hand=(),**kw):
    types=tuple((c.code,0x200021 if c.code in BACKROW_FLIPS else 0x21 if c.code==KURIBOH else 0x11)
        for c in (PETIT,REAP,MASTER,KURI,ELF,NEO,GAIA,DARK,BEAVER,BOSS,WEAK))
    types+=((DIAN.code,2),(FLAME.code,2),(YAMI,0x80002),(SOGEN,0x80002),(SPELLBINDING,0x20004),
            (40633297,0x20004),(82732705,0x20004))
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),5,8000,8000,2,
        card_types=types,races=((DARK.code,2),(NEO.code,2),(BEAVER.code,0x8000),(GAIA.code,1),(REAP.code,8)),
        normal_available=True,battle_available=True),**kw)

def choose(v,*choices):
    return max(score_choices(v,choices,"yugi_cpuj",planning=True),key=lambda s:s.score).choice

class SetJ(unittest.TestCase):
    def test_registered(self):
        self.assertIn("yugi_cpuj",RULE_PILOTS)

    def test_weak_attacker_above_threshold(self):
        v=view((m(NEO),),hand=(PETIT,),life=2501)
        self.assertEqual(choose(v,Choice(0,"normal_summon",PETIT),END).action,"normal_summon")
        self.assertEqual(choose(replace(v,life=2500),Choice(0,"normal_summon",PETIT),END),END)
        self.assertEqual(choose(replace(v,life=2500,opposing_life=600,own=()),Choice(0,"normal_summon",PETIT),END).action,"normal_summon")

    def test_weak_set_at_low_lp(self):
        v=view(opp=(m(BOSS),),hand=(PETIT,),life=2500)
        self.assertEqual(choose(v,Choice(0,"normal_summon",PETIT),Choice(1,"set_monster",PETIT),END).action,"set_monster")

    def test_reaper_wall_and_stolen(self):
        v=view((m(PETIT),),(m(NEO),),(REAP,))
        self.assertTrue(tribute_groups(REAP,v,defensive=True))
        self.assertFalse(tribute_groups(REAP,replace(v,opposing=(m(BOSS),)),defensive=True))
        self.assertTrue(tribute_groups(REAP,replace(v,stolen_slots=(0,),opposing=()),defensive=True))

    def test_reaper_prefers_trap_master_for_removal(self):
        v=view((m(PETIT),),hand=(REAP,MASTER),backrow_slots=((True,0,SPELLBINDING,True),))
        self.assertEqual(choose(v,Choice(0,"set_monster",REAP),Choice(1,"set_monster",MASTER),END).card,MASTER)

    def test_reaper_target_own_set_spell_if_forced(self):
        v=view(effect_code=REAPER,backrow_slots=((False,0,DIAN.code,False),(False,1,SPELLBINDING,False)))
        spell=Choice(0,"effect_target",DIAN,slot=0,target_zone=8)
        trap=Choice(1,"effect_target",CIRCLE,slot=1,target_zone=8)
        self.assertEqual(choose(v,spell,trap),spell)

    def test_kuriboh_hold_for_larger_attacker(self):
        v=view(opp=(m(WEAK),m(BOSS,1)),hand=(KURI,),life=4000,opponent_turn=True,
            incoming_attacker_slot=0,pending_battle_damage=1200,battle_active=True)
        self.assertFalse(kuriboh_worth(v))
        v=replace(v,incoming_attacker_slot=1,pending_battle_damage=2500,opposing_attacked_slots=(0,))
        self.assertTrue(kuriboh_worth(v))
        self.assertTrue(kuriboh_worth(replace(v,life=500,pending_battle_damage=600)))
        self.assertFalse(kuriboh_worth(replace(v,pending_battle_damage=0)))

    def test_kuriboh_ignores_future_attacks_on_own_turn(self):
        v=view(opp=(m(WEAK),m(BOSS,1)),life=3000,pending_battle_damage=1500,opponent_turn=False)
        self.assertTrue(kuriboh_worth(v))
        self.assertFalse(kuriboh_worth(replace(v,life=1000,chain_sources=((False,2,0,KURIBOH),))))
    def test_kuriboh_preserved(self):
        v=view(hand=(KURI,))
        self.assertEqual(choose(v,Choice(0,"normal_summon",KURI),Choice(1,"set_monster",KURI),END),END)

    def test_lp_spells(self):
        v=view(hand=(DIAN,FLAME))
        self.assertEqual(choose(v,Choice(0,"activate",DIAN),END).action,"activate")
        self.assertEqual(choose(v,Choice(0,"activate",FLAME),END).action,"activate")
        self.assertLess(simple_lp_value(DIAN.code,replace(v,opposing_backrow=(40633297,))),0)

    def test_circle_lock_and_permanent_distinction(self):
        v=view(opp=(m(BOSS),),opponent_turn=True,battle_active=True,life=2000,
            incoming_attacker_slot=0,pending_battle_damage=2500,ready_trap_codes=(SPELLBINDING,))
        self.assertTrue(circle_worth(v))
        self.assertTrue(defensive_out(v,v.opposing[0]))
        self.assertFalse(has_out(v,v.opposing[0]))
        self.assertFalse(circle_worth(replace(v,opposing=(m(BOSS,cannot_attack=True),))))
        self.assertEqual(choose(v,Choice(0,"chain",CIRCLE),PASS).action,"chain")

    def test_circle_retains_against_safe_wall(self):
        v=view((m(ELF,attack=False,face=False),),(m(WEAK),),opponent_turn=True,battle_active=True,
            incoming_attacker_slot=0,incoming_target_slot=0,pending_battle_damage=0)
        self.assertFalse(circle_worth(v))

    def test_field_replacement_checks_both_rows(self):
        v=view((m(DARK),m(BEAVER,1)),own_face_up_backrow=(YAMI,))
        self.assertFalse(simple_field_worthwhile(SOGEN,v))
        v=view((m(GAIA),),own_face_up_backrow=(YAMI,))
        self.assertTrue(simple_field_worthwhile(SOGEN,v))
        self.assertFalse(simple_field_worthwhile(SOGEN,replace(v,opposing=(m(GAIA),))))
        self.assertFalse(simple_field_worthwhile(YAMI,v))

if __name__=="__main__":
    unittest.main()

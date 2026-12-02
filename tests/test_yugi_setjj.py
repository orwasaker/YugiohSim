"""Shared preferences and Set JJ registration."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.decks.early_era import score_choices
from ai.early_rules import BUG,HANE_HANE,TWO_PRONGED,RULE_PILOTS
from ai.early_defense import defensive_out
from ai.shared_decisions import apply_shared_preferences

ZOMBIE=Card(66672569,1600,0,3)
FANG=Card(90357090,1200,800,3)
CLAW=Card(41218256,1000,800,3)
MW=Card(56342351,1000,500,3)
CELTIC=Card(91152256,1400,1200,4)
SOLDIER=Card(13039848,1300,2000,3)
GROTTO=Card(29172562,1400,1800,5)
HANE=Card(HANE_HANE,450,500,2)
PRONG=Card(TWO_PRONGED,0,0,0)
END=Choice(99,"end_phase")
def m(c,slot=0,attack=True,face=True,**kw):
    return Monster(slot,c,face,attack,**kw)
def view(own=(),opp=(),hand=(),**kw):
    types=tuple((c.code,0x200021 if c.code==HANE_HANE else 0x11)
                for c in (ZOMBIE,FANG,CLAW,MW,CELTIC,SOLDIER,GROTTO,HANE))+((TWO_PRONGED,4),)
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),5,8000,8000,2,
                   card_types=types,normal_available=True,battle_available=True),**kw)
def ranked(v,choices,scores):
    return apply_shared_preferences(v,[ScoredChoice(c,{"original":s}) for c,s in zip(choices,scores)])
def best(items):
    return max(items,key=lambda i:(i.score,-(i.choice.slot or 0))).choice

class SharedJJ(unittest.TestCase):
    def test_registered(self):
        self.assertIn("yugi_cpujj",RULE_PILOTS)
    def test_identical_unspent_beats_slot_and_plan_bias(self):
        v=view(opp=(m(ZOMBIE),m(ZOMBIE,1)),opponent_turn=True,
               effect_code=BUG,opposing_attacked_slots=(0,))
        choices=(Choice(0,"effect_target",ZOMBIE,slot=0,opposing_target=True,target_zone=4),
                 Choice(1,"effect_target",ZOMBIE,slot=1,opposing_target=True,target_zone=4))
        self.assertEqual(best(ranked(v,choices,(1000000,30))).slot,1)
        self.assertEqual(best(ranked(v,choices,(30,30))).slot,1)
        self.assertEqual(best(ranked(replace(v,opponent_turn=False),choices,(40,30))).slot,0)
        changed=replace(v,opposing=(m(replace(ZOMBIE,attack=2100)),m(ZOMBIE,1)))
        self.assertEqual(best(ranked(changed,choices,(40,30))).slot,0)
        self.assertEqual(best(ranked(replace(v,equip_links=((True,True,0,123),)),choices,(40,30))).slot,0)
        self.assertEqual(best(ranked(replace(v,reserved_removal_slots=(1,)),choices,(40,30))).slot,0)
        self.assertEqual(best(ranked(replace(v,effect_code=0),choices,(40,30))).slot,0)
        self.assertEqual(best(ranked(replace(v,effect_code=999,selection_hint=502),choices,(40,30))).slot,1)
        self.assertEqual(best(ranked(replace(v,effect_code=999,selection_hint=518),choices,(40,30))).slot,0)

    def test_defensive_set_spends_weakest_attacker(self):
        v=view(opp=(m(ZOMBIE),),hand=(FANG,CLAW,MW))
        choices=tuple(Choice(i,"set_monster",c) for i,c in enumerate(v.hand))+(END,)
        self.assertEqual(best(ranked(v,choices,(80,70,60,0))).card,MW)
    def test_real_wall_beats_more_expendable_attacker(self):
        v=view(opp=(m(ZOMBIE),),hand=(CELTIC,SOLDIER,MW))
        choices=tuple(Choice(i,"set_monster",c) for i,c in enumerate(v.hand))+(END,)
        self.assertEqual(best(ranked(v,choices,(80,60,70,0))).card,SOLDIER)
    def test_does_not_override_flip_or_other_action(self):
        v=view(opp=(m(ZOMBIE),),hand=(FANG,MW,HANE))
        choices=tuple(Choice(i,"set_monster",c) for i,c in enumerate(v.hand))+(END,)
        self.assertEqual(best(ranked(v,choices,(80,60,90,0))).card,HANE)
        self.assertEqual(best(ranked(v,choices,(80,60,50,100))),END)
    def test_offensive_option_keeps_original_ranking(self):
        v=view(opp=(m(FANG),),hand=(CELTIC,MW,FANG))
        choices=(Choice(0,"set_monster",FANG),Choice(1,"set_monster",MW),Choice(2,"normal_summon",CELTIC))
        self.assertEqual(best(ranked(v,choices,(80,60,40))).card,FANG)
    def test_pronged_set_capacity(self):
        c=Choice(0,"set_spell_trap",PRONG)
        v=view(own=(m(FANG),m(MW,1)),backrow_slots=((False,0,TWO_PRONGED,False),))
        self.assertEqual(best(ranked(v,(c,END),(90,0))),END)
        self.assertEqual(best(ranked(replace(v,own=v.own+(m(FANG,2),m(MW,3))), (c,END),(90,0))),c)
        self.assertEqual(best(ranked(replace(v,own=(),backrow_slots=()),(c,END),(90,0))),c)
    def test_hane_duplicate_development(self):
        v=view(own=(m(HANE,attack=False,face=False),),opp=(m(FANG),),hand=(HANE,CELTIC))
        c=(Choice(0,"set_monster",HANE),Choice(1,"normal_summon",CELTIC),END)
        self.assertEqual(best(score_choices(v,c,"yugi_cpujj",planning=True)).card,CELTIC)
    def test_achievable_defensive_tribute_is_out(self):
        v=view(own=(m(MW,attack=False,face=False),),opp=(m(ZOMBIE),),hand=(GROTTO,))
        self.assertTrue(defensive_out(v,v.opposing[0]))
        self.assertFalse(defensive_out(replace(v,hand=()),v.opposing[0]))
if __name__=="__main__":
    unittest.main()

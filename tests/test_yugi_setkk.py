"""Set KK and offensive sequencing regressions."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.early_rules import *
from ai.early_kk import *
from ai.decks.yugi_set1 import revive_rank
from ai.shared_decisions import apply_shared_preferences

NEO=Card(50930991,1700,1000,4)
CHEST=Card(13723605,1600,1000,4)
BEAVER=Card(32452818,1200,1500,4)
DOMA=Card(16972957,1600,1400,5)
SKULL=Card(70781052,2500,1200,6)
BLUE=Card(89631139,3000,2500,8)
ELF=Card(15025844,800,2000,4)
LA=Card(97590747,1800,1000,4)
ZOMBIE=Card(66672569,1600,0,3)
DARK=Card(DARK_HOLE,0,0,0)
FISS=Card(FISSURE,0,0,0)
BOOST=Card(REINFORCEMENTS,0,0,0)
BP=Choice(90,"battle_phase")
END=Choice(91,"end_phase")
PASS=Choice(92,"pass_chain")
def m(c,slot=0,attack=True,face=True):
    return Monster(slot,c,face,attack)
def view(own=(),opp=(),hand=(),**kw):
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),4,8000,8000,6,
        card_types=tuple((c.code,17) for c in (NEO,CHEST,BEAVER,DOMA,SKULL,BLUE,ELF,LA,ZOMBIE))+((DARK_HOLE,2),(FISSURE,2),(REINFORCEMENTS,4)),
        normal_available=True,battle_available=True),**kw)
def pick(v,*pairs):
    return max(apply_shared_preferences(v,[ScoredChoice(c,{"original":s}) for c,s in pairs]),key=lambda item:item.score).choice

class SetKK(unittest.TestCase):
    def test_registered(self):
        self.assertIn("yugi_cpukk",RULE_PILOTS)
    def test_offensive_normal_before_battle_and_tribute_after(self):
        v=view((m(NEO),),(m(None,0,False,False),),(CHEST,SKULL))
        normal=Choice(0,"normal_summon",CHEST)
        tribute=Choice(1,"normal_summon",SKULL)
        self.assertEqual(pick(v,(normal,135),(tribute,300),(BP,145),(END,0)),normal)
        self.assertEqual(pick(v,(tribute,300),(BP,145),(END,0)),BP)
    def test_probe_with_adequate_attacker(self):
        v=view((m(BEAVER),m(CHEST,1),m(NEO,2)),(m(None,0,False,False),),battle_active=True)
        a,b,c=(Choice(i,"attack",x.card,slot=x.slot) for i,x in enumerate(v.own))
        self.assertEqual(pick(v,(a,51),(b,47),(c,46)),b)
    def test_revival_not_for_weak_tribute_when_ahead(self):
        v=view((m(NEO),),hand=(DOMA,CHEST))
        self.assertFalse(revival_tribute_followup(v,BEAVER))
        self.assertLess(revive_rank(BEAVER,v),0)
    def test_revival_for_real_upgrade(self):
        v=view(opp=(m(LA),),hand=(SKULL,))
        self.assertTrue(revival_tribute_followup(v,BEAVER))
    def test_dark_hole_preserves_wall(self):
        v=view((m(ELF,attack=False),),(m(ZOMBIE),))
        self.assertLess(dark_hole_value(v),0)
        self.assertGreater(dark_hole_value(view(opp=(m(BLUE),))),0)
    def test_fissure_lowest_and_non_targeting(self):
        v=view((m(NEO),),(m(ZOMBIE),m(BLUE,1)))
        self.assertEqual(fissure_targets(v),(v.opposing[0],))
        self.assertLess(fissure_value(v),0)
        self.assertGreater(fissure_value(replace(v,opposing=(v.opposing[1],),main_phase_2=True,battle_available=False)),0)
    def test_boost_waits_for_damage_step_and_avoids_redundant_copy(self):
        v=view((m(NEO),),(m(LA),),battle_active=True,own_attacker_slot=0,
               own_attack_target_slot=0,ready_trap_codes=(REINFORCEMENTS,REINFORCEMENTS))
        self.assertFalse(reinforcement_worth(v))
        v=replace(v,damage_step=True)
        self.assertTrue(reinforcement_worth(v))
        self.assertFalse(reinforcement_worth(replace(v,chain_sources=((False,8,0,REINFORCEMENTS),))))
    def test_two_boosts_against_blue_eyes(self):
        v=view((m(SKULL),),(m(BLUE),))
        self.assertEqual(boost_needed(v,v.own[0],v.opposing[0],2),2)
    def test_attack_planning_with_a_ready_boost(self):
        v=view((m(NEO),),(m(LA),),ready_trap_codes=(REINFORCEMENTS,))
        self.assertIn(BP.index,reinforcement_attack_scores(v,(BP,END)))
        self.assertFalse(reinforcement_attack_scores(replace(v,ready_trap_codes=()),(BP,END)))
    def test_direct_boost_only_lethal(self):
        v=view((m(NEO),),opposing_life=2000)
        self.assertEqual(boost_needed(v,v.own[0],None,1),1)
        self.assertEqual(boost_needed(replace(v,opposing_life=8000),v.own[0],None,1),0)
    def test_dark_hole_does_not_waste_pronged_on_doomed_target(self):
        v=view((m(NEO),m(BEAVER,1)),(m(BLUE),),chain_code=DARK_HOLE,chain_sources=((True,8,0,DARK_HOLE),))
        self.assertEqual(doomed_pronged_slots(v),(0,1))
        self.assertFalse(doomed_pronged_targets(v))

if __name__=="__main__":
    unittest.main()

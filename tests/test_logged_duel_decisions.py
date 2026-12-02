"""Regressions for duel 20261202-185210-4ee529f4."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.decks.yugi_set1 import revive_rank, raigeki_worth, pronged_targets
from ai.early_rules import RAIGEKI,TWO_PRONGED,conserve_raigeki_mp2,doomed_pronged_slots
from ai.shared_decisions import apply_shared_preferences

NEO=Card(50930991,1700,1000,4)
CLAW=Card(41218256,1000,800,3)
SKULL=Card(70781052,2500,1200,6)
ZOMBIE=Card(66672569,1600,0,3)
SORCERER=Card(49218300,1450,1200,4)
ELF=Card(15025844,800,2000,4)
WIPE=Card(RAIGEKI,0,0,0)
PRONG=Card(TWO_PRONGED,0,0,0)
PASS=Choice(99,"pass_chain")
END=Choice(98,"end_phase")
def m(c,slot=0,attack=True,face=True,**kw):
    return Monster(slot,c,face,attack,**kw)
def view(own=(),opp=(),hand=(),**kw):
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),5,8000,8000,12,
        card_types=tuple((c.code,17) for c in (NEO,CLAW,SKULL,ZOMBIE,SORCERER,ELF))+((RAIGEKI,2),(TWO_PRONGED,4)),
        normal_available=True,battle_available=True),**kw)
def best(v,*pairs):
    return max(apply_shared_preferences(v,[ScoredChoice(c,{"original":s}) for c,s in pairs]),key=lambda item:item.score).choice

class LoggedErrors(unittest.TestCase):
    def test_reborn_prefers_stronger_equivalent_out(self):
        v=view(opp=(m(ZOMBIE),m(SORCERER,1)),hand=(CLAW,),life=1800)
        self.assertGreater(revive_rank(SKULL,v),revive_rank(NEO,v))
    def test_save_raigeki_single_wall(self):
        v=view((m(NEO),),(m(ELF,attack=False),),hand=(WIPE,),main_phase_2=True,battle_available=False)
        self.assertTrue(conserve_raigeki_mp2(v))
        self.assertLess(raigeki_worth(v),0)
        self.assertEqual(best(v,(Choice(0,"activate",WIPE),100000),(END,0)),END)
    def test_save_raigeki_single_attacker_unless_lethal(self):
        v=view(opp=(m(SKULL),),life=3000,main_phase_2=True,battle_available=False)
        self.assertTrue(conserve_raigeki_mp2(v))
        v=replace(v,life=2500)
        self.assertFalse(conserve_raigeki_mp2(v))
        self.assertGreater(raigeki_worth(v),0)
    def test_no_emergency_when_blocker_survives(self):
        v=view((m(ELF,attack=False),),(m(ZOMBIE),),life=100,main_phase_2=True,battle_available=False)
        self.assertTrue(conserve_raigeki_mp2(v))
    def test_two_monsters_or_main1_unchanged(self):
        v=view(opp=(m(SKULL),m(ZOMBIE,1)),main_phase_2=True,battle_available=False)
        self.assertFalse(conserve_raigeki_mp2(v))
        self.assertGreater(raigeki_worth(v),0)
        self.assertFalse(conserve_raigeki_mp2(replace(v,opposing=(m(SKULL),),main_phase_2=False)))
    def test_chain_two_pronged_to_opposing_raigeki(self):
        v=view((m(NEO),m(CLAW,1,attack=False,face=False)),(m(ZOMBIE),),life=1800,
            opponent_turn=True,normal_available=False,battle_available=False,chain_code=RAIGEKI,
            chain_sources=((True,8,0,RAIGEKI),),effect_code=RAIGEKI)
        c=Choice(0,"chain",PRONG)
        self.assertEqual(pronged_targets(v),v.opposing)
        self.assertEqual(best(v,(c,-10000),(PASS,0)),c)
        self.assertEqual(best(v,(c,-1000000000),(PASS,0)),PASS)
        self.assertEqual(doomed_pronged_slots(replace(v,chain_is_own=True)),())
        self.assertEqual(doomed_pronged_slots(replace(v,own=(m(NEO,effect_protection=True),m(CLAW,1)))),(1,))
        self.assertEqual(best(replace(v,chain_code=0,chain_sources=()),(c,-10000),(PASS,0)),PASS)

if __name__=="__main__":
    unittest.main()

"""Rule-pilot regressions for Yugi Sets #3/#4."""
import unittest
from collections import Counter
from dataclasses import replace
from random import Random

from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import BUG, EXODIA, MIRROR_FORCE, RULE_PILOTS, best_discards, material_cost, mirror_force_worth
from ai.exodia import bias_exodia_order, PIECE_RANGES
from ai.decks.early_era import score_choices
from ai.predictive import initial, projected_battle, battle_choice_values

NEO=Card(50930991,1700,1000,4)
BEAVER=Card(32452818,1200,1500,4)
FANG=Card(90357090,1200,800,3)
ELF=Card(15025844,800,2000,4)
BUG_CARD=Card(BUG,450,600,2)
SKULL=Card(70781052,2500,1200,6)
DARK=Card(46986414,2500,2100,7)
ARM=Card(70903634,200,300,1)
HEAD=Card(33396948,1000,1000,3)
MIRROR=Card(MIRROR_FORCE,0,0,0)
END=Choice(99,"end_phase")
PASS=Choice(98,"pass_chain")
ACT=Choice(0,"chain",MIRROR)

def m(c,slot=0,attack=True,face=True,**kw):
    return Monster(slot,c,face,attack,**kw)

def view(own=(),opp=(),hand=(),**kwargs):
    types=tuple((c.code,0x21 if c.code in (BUG,HEAD.code) else 0x11)
                for c in (NEO,BEAVER,FANG,ELF,BUG_CARD,SKULL,DARK,ARM,HEAD))+((MIRROR_FORCE,4),)
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),5,8000,8000,2,
                    card_types=types, normal_available=True,battle_available=True),**kwargs)

def choose(v,*choices,profile="yugi_cpu04"):
    return max(score_choices(v,choices,profile,planning=True),key=lambda s:s.score).choice

class SetThreeFour(unittest.TestCase):
    def test_registered_profiles(self):
        self.assertIn("yugi_cpu03",RULE_PILOTS)
        self.assertIn("yugi_cpu04",RULE_PILOTS)

    def test_equal_atk_prefers_def(self):
        v=view(hand=(BEAVER,FANG))
        high=Choice(0,"normal_summon",BEAVER)
        low=Choice(1,"normal_summon",FANG)
        self.assertEqual(choose(v,low,high,END,profile="yugi_cpu03"),high)
        self.assertGreater(material_cost(m(BEAVER),v),material_cost(m(FANG),v))

    def test_duplicate_bug_prefers_attacker(self):
        v=view(own=(m(BUG_CARD,attack=False,face=False),),opp=(m(FANG),),hand=(NEO,BUG_CARD))
        self.assertEqual(choose(v,Choice(0,"set_monster",BUG_CARD),Choice(1,"normal_summon",NEO),END,profile="yugi_cpu03").card,NEO)

    def test_duplicate_bug_can_cover_two_unanswered_threats(self):
        v=view((m(BUG_CARD,attack=False,face=False),),(m(SKULL),m(DARK,1)),(BUG_CARD,NEO))
        self.assertEqual(choose(v,Choice(0,"set_monster",BUG_CARD),Choice(1,"normal_summon",NEO),END,profile="yugi_cpu03").card,BUG_CARD)

    def test_distinct_flip_targets(self):
        v=view(opp=(m(SKULL),m(FANG,1)),effect_code=BUG,reserved_removal_slots=(0,))
        first=Choice(0,"effect_target",SKULL,slot=0,opposing_target=True,target_zone=4)
        second=Choice(1,"effect_target",FANG,slot=1,opposing_target=True,target_zone=4)
        self.assertEqual(choose(v,first,second,profile="yugi_cpu03"),second)
        self.assertEqual(choose(replace(v,own=(m(NEO),)),first,Choice(2,"effect_target",NEO,slot=0,target_zone=4),profile="yugi_cpu03"),first)

    def test_neutral_equal_atk_trade_avoided(self):
        v=view((m(FANG),),(m(BEAVER),))
        self.assertFalse(projected_battle(initial(v),rule_trades=True).moves)
        attack=Choice(0,"attack",FANG,slot=0)
        self.assertLess(battle_choice_values(v,(attack,),rule_trades=True)[0],0)

    def test_trade_to_open_direct_attack(self):
        v=view((m(FANG),m(NEO,1)),(m(BEAVER),),opposing_life=1700)
        result=projected_battle(initial(v),rule_trades=True)
        self.assertLessEqual(result.enemy_life,0)

    def test_mirror_against_stronger_defender(self):
        v=view((m(ELF,attack=False,face=False),),(m(FANG),),opponent_turn=True,
               battle_available=False,incoming_attacker_slot=0,incoming_target_slot=0)
        self.assertEqual(choose(v,ACT,PASS),PASS)

    def test_mirror_against_beneficial_flip(self):
        v=view((m(BUG_CARD,attack=False,face=False),),(m(FANG),),opponent_turn=True,
               battle_available=False,incoming_attacker_slot=0,incoming_target_slot=0)
        self.assertFalse(mirror_force_worth(v))

    def test_mirror_considers_whole_board(self):
        v=view((m(ELF,attack=False,face=False),),(m(FANG),m(SKULL,1),m(DARK,2)),opponent_turn=True,
               battle_available=False,incoming_attacker_slot=0,incoming_target_slot=0)
        self.assertEqual(choose(v,ACT,PASS),ACT)
        v=replace(v,opposing=(m(FANG),m(SKULL,1,effect_protection=True),m(DARK,2,effect_protection=True)))
        self.assertEqual(choose(v,ACT,PASS),PASS)

    def test_mirror_prevents_direct_lethal(self):
        v=view(opp=(m(FANG),),life=900,opponent_turn=True,battle_available=False,incoming_attacker_slot=0)
        self.assertEqual(choose(v,ACT,PASS),ACT)

    def test_mirror_protection_and_redundancy(self):
        v=view(opp=(m(SKULL),m(DARK,1)),opponent_turn=True,battle_available=False,incoming_attacker_slot=0)
        self.assertFalse(mirror_force_worth(replace(v,opposing=tuple(replace(x,effect_protection=True) for x in v.opposing))))
        self.assertFalse(mirror_force_worth(replace(v,chain_sources=((False,8,2,MIRROR_FORCE),))))

    def test_exodia_preserved_ordinary_play(self):
        v=view(hand=(ARM,HEAD,NEO,FANG),exodia_possible=True)
        self.assertEqual(choose(v,Choice(0,"normal_summon",ARM),Choice(1,"set_monster",HEAD),
                                Choice(2,"normal_summon",NEO),END).card,NEO)
        self.assertEqual(set(best_discards(v,range(4),2)),{2,3})
        self.assertEqual(choose(v,Choice(0,"normal_summon",ARM),Choice(1,"set_monster",HEAD),END),END)
        self.assertIn(0,best_discards(replace(v,exodia_possible=False),range(4),2))

    def test_exodia_emergency_blocker(self):
        v=view(opp=(m(SKULL),),hand=(ARM,),life=500,exodia_possible=True,battle_available=False)
        self.assertEqual(choose(v,Choice(0,"set_monster",ARM),END).action,"set_monster")

    def test_bias_exact_multiset_and_ranges(self):
        original=list(sorted(EXODIA))+list(range(100,135))
        for seed in range(100):
            result=bias_exodia_order(original,Random(seed),chance=1)
            self.assertEqual(Counter(result),Counter(original))
            self.assertEqual(sum(c in EXODIA for c in result[:5]),1)
            self.assertEqual([sum(c in EXODIA for c in result[a:b]) for a,b in PIECE_RANGES],[1]*5)
            self.assertEqual(result,bias_exodia_order(original,Random(seed),chance=1))
        self.assertEqual(bias_exodia_order(original,Random(1),chance=0),original)
        self.assertEqual(bias_exodia_order(original[1:],Random(1),chance=1),original[1:])

if __name__=="__main__":
    unittest.main()

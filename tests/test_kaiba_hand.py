import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_hand import *
from ai.early_rules import RULE_PILOTS
from ai.search_policy import search_rank
from ai.floodgates import ROYAL_DECREE, SKILL_DRAIN

H=Card(HAT,1000,700,3)
V=Card(14898066,1900,1200,4)
B=Card(89631139,3000,2500,8)
A=Card(40619825,0,0,0)
G=Card(ROBBIN,0,0,0)
D=Card(DELINQUENT_DUO,0,0,0)
C=Card(CONFISCATION,0,0,0)
F=Card(FORCEFUL_SENTRY,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),5,8000,8000,2,
        card_types=((HAT,0x21),(V.code,0x11),(B.code,0x11),(A.code,0x40002),
                    (ROBBIN,0x20004),(DELINQUENT_DUO,2),(CONFISCATION,2),(FORCEFUL_SENTRY,2))),**kw)

class HandPolicy(unittest.TestCase):
    def test_registered(self):
        self.assertIn("kaiba_hand",RULE_PILOTS)
    def test_disruption_order(self):
        v=view()
        codes=(DELINQUENT_DUO,CONFISCATION,FORCEFUL_SENTRY)
        self.assertGreater(hand_disruption_value(v,DELINQUENT_DUO,codes),hand_disruption_value(v,CONFISCATION,codes))
        self.assertGreater(hand_disruption_value(v,CONFISCATION,codes),hand_disruption_value(v,FORCEFUL_SENTRY,codes))
        one=replace(v,opposing_hand_count=1)
        self.assertLess(hand_disruption_value(one,CONFISCATION,codes),0)
        self.assertGreater(hand_disruption_value(one,FORCEFUL_SENTRY,codes),0)
    def test_lp_guard_and_empty_hand(self):
        v=view(life=1000)
        self.assertLess(hand_disruption_value(v,DELINQUENT_DUO),0)
        self.assertGreater(hand_disruption_value(v,FORCEFUL_SENTRY),0)
        self.assertLess(hand_disruption_value(replace(v,opposing_hand_count=0),FORCEFUL_SENTRY),0)
    def test_target_only_known_summon(self):
        v=view()
        self.assertGreater(hand_target_rank(V,v,(V,B)),hand_target_rank(B,v,(V,B)))
    def test_hat_open_field_and_equip(self):
        self.assertEqual(hat_line(view(battle_available=True),H),(1000,()))
        v=view(hand=(A,),opposing=(Monster(0,V,True,True),),battle_available=True)
        self.assertEqual(hat_line(v,H),(2000,(A.code,)))
        self.assertIsNone(hat_line(replace(v,opposing=(Monster(0,B,True,True),)),H))
    def test_hat_search_no_special_bonus(self):
        v=view(hand=(A,))
        self.assertEqual(search_bonus(v,H),0)
        self.assertEqual(search_bonus(replace(v,opposing_hand_count=0),H),0)
        vanilla=Card(123456,1000,700,3)
        vv=replace(v,card_types=v.card_types+((vanilla.code,0x11),))
        self.assertGreater(search_rank(V,vv,"kaiba_hand",78010363),search_rank(H,vv,"kaiba_hand",78010363))
        self.assertGreater(search_rank(H,vv,"kaiba_hand",78010363),search_rank(vanilla,vv,"kaiba_hand",78010363))
    def test_low_lp_free_discard_preferred(self):
        v=view(life=2000,own=(Monster(0,V,True,True),),own_face_up_backrow=(ROBBIN,),
               opposing_hand_count=1,battle_available=True)
        self.assertLess(hand_disruption_value(v,CONFISCATION),0)
        self.assertGreater(hand_disruption_value(replace(v,life=8000),CONFISCATION),0)
        self.assertGreater(hand_disruption_value(replace(v,own_face_up_backrow=()),CONFISCATION),0)
    def test_robbin_requires_expected_damage(self):
        v=view(own=(Monster(0,V,True,True),),battle_available=True,ready_trap_codes=(ROBBIN,))
        self.assertGreater(robbin_activation(v),0)
        self.assertLess(robbin_activation(replace(v,opposing=(Monster(0,B,True,True),))),0)
        self.assertLess(robbin_activation(replace(v,opposing_backrow=(ROYAL_DECREE,))),0)
    def test_two_robbins_only_as_needed(self):
        v=view(own=(Monster(0,H,True,True),),own_face_up_backrow=(ROBBIN,),battle_available=True)
        self.assertGreater(robbin_activation(v),0)
        self.assertLess(robbin_activation(replace(v,opposing_hand_count=2)),0)
        self.assertEqual(hand_battle_bonus(replace(v,own_face_up_backrow=(ROBBIN,ROBBIN)),Choice(0,"attack",H,slot=0,direct=True)),27)
    def test_do_not_boost_bad_attack(self):
        v=view(own=(Monster(0,H,True,True),),opposing=(Monster(0,B,True,True),),battle_active=True)
        r=[ScoredChoice(Choice(0,"attack",H,slot=0),{"base":-1000})]
        shared_hand_preferences(v,r,"kaiba_hand")
        self.assertEqual(r[0].score,-1000)
    def test_hat_negated(self):
        v=view(opposing_backrow=(SKILL_DRAIN,))
        self.assertIsNone(hat_line(v,H))
    def test_hat_summon_open_battle_not_opening_turn(self):
        v=view(hand=(H,V),normal_available=True,battle_available=True)
        choices=[ScoredChoice(Choice(0,"normal_summon",H),{"base":210}),
                 ScoredChoice(Choice(1,"normal_summon",V),{"base":225})]
        r=list(choices);shared_hand_preferences(v,r,"kaiba_hand")
        self.assertGreater(r[0].score,r[1].score)
        r=list(choices);shared_hand_preferences(replace(v,battle_available=False),r,"kaiba_hand")
        self.assertLess(r[0].score,r[1].score)

if __name__=="__main__":unittest.main()

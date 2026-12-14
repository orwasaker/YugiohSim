import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_original import *
from ai.kaiba_equip import upstart_value
from ai.early_rules import RULE_PILOTS

L=Card(LAMP,900,1400,3)
J=Card(LA_JINN,1800,1000,4)
B=Card(89631139,3000,2500,8)
V=Card(14898066,1900,1200,4)
S=Card(SANGAN,1000,600,3)
C=Card(57728570,0,0,0)
E=Card(98495314,0,0,0)

def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,
        card_types=((LAMP,0x21),(LA_JINN,0x11),(B.code,0x11),(V.code,0x11),(SANGAN,0x21),(C.code,4),(E.code,0x40002)),
        card_attributes=((LAMP,8),(SANGAN,0x20))),**kw)

class OriginalPolicy(unittest.TestCase):
    def test_registered(self):
        self.assertIn("kaiba_gensaku",RULE_PILOTS)
    def test_lamp_preserves_hidden_defense(self):
        v=view(hand=(L,J),normal_available=True)
        r=[ScoredChoice(Choice(0,"normal_summon",L),{"base":200}),
           ScoredChoice(Choice(1,"set_monster",L),{"base":200}),
           ScoredChoice(Choice(2,"normal_summon",J),{"base":220})]
        shared_original_preferences(v,r,"kaiba_gensaku")
        self.assertEqual(max(r,key=lambda x:x.score).choice.index,2)
    def test_lamp_set_more_valuable_against_two(self):
        self.assertGreater(lamp_set_rank(view(opposing=(Monster(0,B,True,True),Monster(1,V,True,True)))),lamp_set_rank(view()))
    def test_face_up_lamp_summons_genie(self):
        v=view(own=(Monster(0,L,True,False),),hand=(J,))
        r=[ScoredChoice(Choice(0,"activate",L,origin_zone=4),{"base":-100}),ScoredChoice(Choice(1,"end_phase"),{"base":0})]
        shared_original_preferences(v,r)
        self.assertGreater(r[0].score,0)
    def test_lamp_redirect_mutual_destruction(self):
        a,b,c=Monster(0,B,True,True),Monster(1,B,True,True),Monster(2,V,True,True)
        v=view(opposing=(a,b,c),incoming_attacker_slot=0,opposing_attacked_slots=(0,))
        self.assertGreater(redirect_rank(v,b),redirect_rank(v,c))
    def test_redirect_prefers_unspent_equal_monster(self):
        a,b,c=Monster(0,B,True,True),Monster(1,V,True,True),Monster(2,V,True,True)
        v=view(opposing=(a,b,c),incoming_attacker_slot=0,opposing_attacked_slots=(0,1))
        self.assertGreater(redirect_rank(v,c),redirect_rank(v,b))
    def test_crush_bonus_only_while_available(self):
        self.assertGreater(search_bonus(view(hand=(C,)),S),search_bonus(view(hand=(C,)),L))
        self.assertEqual(search_bonus(view(),S),0)
    def test_mesmeric_empty_no_use(self):
        self.assertLess(mesmeric_rank(view(own=(Monster(0,B,True,True),))),0)
    def test_mesmeric_visible_defense_threat(self):
        self.assertGreater(mesmeric_rank(view(own=(Monster(0,V,True,True),),opposing=(Monster(0,B,True,False),))),0)
    def test_mesmeric_waits_for_main_phase_two(self):
        v=view(own=(Monster(0,B,True,True),),opposing=(Monster(0,V,True,True),),
               battle_available=True)
        self.assertLess(mesmeric_rank(v),0)
        self.assertGreater(mesmeric_rank(replace(v,battle_available=False,main_phase_2=True)),0)
        self.assertGreater(mesmeric_rank(replace(v,battle_available=False)),0)
    def test_upstart_does_not_spoil_equip_lethal(self):
        v=view(own=(Monster(0,B,True,True),Monster(1,V,True,True)),
               hand=(E,),battle_available=True,opposing_life=5300)
        self.assertLess(upstart_value(v),0)
        self.assertGreater(upstart_value(replace(v,opposing_life=4200)),0)
    def test_upstart_checks_available_normal(self):
        v=view(own=(Monster(0,B,True,True),),hand=(V,E),normal_available=True,battle_available=True,opposing_life=5300)
        self.assertLess(upstart_value(v,(Choice(0,"normal_summon",V),)),0)

if __name__=="__main__":unittest.main()

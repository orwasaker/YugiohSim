"""Set K and the logged two-pronged wall error."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import *
from ai.early_defense import pronged_exchange, card_destruction_value, waboku_worth
from ai.predictive import attack_step
from ai.decks.yugi_set1 import pronged_targets

ELF=Card(15025844,800,2000,4)
MW=Card(56342351,1000,500,3)
ZOMBIE=Card(66672569,1600,0,3)
SKULL=Card(70781052,2500,1200,6)
WALL=Card(WALL_OF_ILLUSION,1000,1850,4)
CD=Card(CARD_DESTRUCTION,0,0,0)
def m(c,slot=0,attack=True,face=True):
    return Monster(slot,c,face,attack)
def view(own=(),opp=(),hand=(),**kw):
    return replace(Observation(tuple(own),tuple(opp),tuple(hand),3,8000,8000,19,
        card_types=tuple((c.code,17) for c in (ELF,MW,ZOMBIE,SKULL))+((WALL.code,33),(CD.code,2)),
        normal_available=True),**kw)
class SetK(unittest.TestCase):
    def test_registered(self):
        self.assertIn("yugi_cpuk",RULE_PILOTS)
    def test_keep_wall_against_harmless_attacker_and_unknown_sets(self):
        v=view((m(ELF,attack=False),m(MW,1,attack=False,face=False)),
               (m(ZOMBIE),m(None,1,attack=False,face=False),m(None,2,attack=False,face=False)),opponent_turn=True)
        self.assertFalse(pronged_exchange(v))
        self.assertFalse(pronged_targets(v))
    def test_doomed_wall_still_expendable(self):
        v=view((m(ELF,attack=False),m(MW,1,attack=False,face=False)),(m(ZOMBIE),),
               opponent_turn=True,chain_code=RAIGEKI,chain_sources=((True,8,0,RAIGEKI),))
        self.assertTrue(pronged_exchange(v))
    def test_wall_bounces_after_destruction(self):
        a=m(SKULL); d=m(WALL,attack=False)
        r=attack_step((a,),(d,),8000,8000,a,d)
        self.assertFalse(r.own)
        self.assertFalse(r.opp)
    def test_wall_bounce_not_prevented_by_waboku(self):
        a=m(SKULL); d=m(WALL,attack=False)
        r=attack_step((a,),(d,),8000,8000,a,d,protect_own=True)
        self.assertFalse(r.own)
    def test_waboku_saves_wall(self):
        v=view((m(WALL,attack=False),),(m(SKULL),),opponent_turn=True,battle_active=True,
               incoming_attacker_slot=0,incoming_target_slot=0)
        self.assertTrue(waboku_worth(v))
        self.assertFalse(waboku_worth(replace(v,own_battle_protected=True)))
    def test_card_destruction_weak_hand_and_deckout(self):
        v=view(hand=(CD,MW,MW),opposing_hand_count=0)
        choice=Choice(0,"activate",CD,origin_zone=2)
        self.assertGreater(card_destruction_value(v,choice),0)
        self.assertLess(card_destruction_value(replace(v,deck_count=1),choice),0)
        self.assertGreater(card_destruction_value(replace(v,opposing_hand_count=3,opposing_deck_count=2),choice),1000)
if __name__=="__main__":
    unittest.main()

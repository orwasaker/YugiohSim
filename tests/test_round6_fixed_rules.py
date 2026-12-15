"""Shared lock valuation and strong-attacker defense regressions."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.early_defense import circle_rank, mirror_force_rank
from ai.kaiba_blueeyes import ring_draw_out, RING
from ai.backrow_removal import critical_sweep_value, target_value, HEAVY_STORM
from ai.monster_value_policy import SHADOW_SPELL
from ai.shared_decisions import apply_shared_preferences

CIRCLE=18807109
WALL=Card(13945283,1000,1850,4)
STONE=Card(13039848,1300,2000,3)
BLUE=Card(89631139,3000,2500,8)
REL=Card(64631466,0,0,1)
USHI=Card(48649353,2150,1950,6)

def view(**kw):
    return replace(Observation((),(),(),5,8000,8000,9),**kw)

class LockTests(unittest.TestCase):
    def test_weak_defenders_only_for_lethal(self):
        for card in (WALL,STONE):
            m=Monster(0,card,True,True)
            v=view(opposing=(m,),opponent_turn=True,battle_active=True,incoming_attacker_slot=0)
            for code in (CIRCLE,SHADOW_SPELL):
                self.assertLess(circle_rank(m,v,code),0)
                self.assertGreater(circle_rank(m,replace(v,life=card.attack),code),0)

    def test_value_of_locked_monster(self):
        for card,code,expected in ((WALL,CIRCLE,False),(STONE,CIRCLE,False),
                                    (BLUE,CIRCLE,True),(REL,CIRCLE,True),
                                    (Card(BLUE.code,2300,2500,8),SHADOW_SPELL,True)):
            m=Monster(0,card,True,True,cannot_attack=True)
            v=view(own=(m,),opposing_backrow=(code,),backrow_slots=((True,0,code,True),),
                   attack_lock_sources=((True,0,0),),battle_available=True)
            self.assertEqual(critical_sweep_value(HEAVY_STORM,v)>0,expected)
            self.assertEqual(target_value(5318639,True,0,code,True,v)>0,expected)

    def test_weak_lock_removal_can_enable_lethal(self):
        v=view(own=(Monster(0,WALL,True,True,cannot_attack=True),),
               opposing_backrow=(CIRCLE,),backrow_slots=((True,0,CIRCLE,True),),
               attack_lock_sources=((True,0,0),),battle_available=True,opposing_life=1000)
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v),0)

    def test_shadow_spell_bonus(self):
        enemy=Monster(0,Card(89631139,3000,2500,8),True,True)
        own=Monster(0,Card(6740720,2500,2300,7),True,True)
        v=view(own=(own,),opposing=(enemy,),battle_available=True)
        self.assertGreater(circle_rank(enemy,v,SHADOW_SPELL),circle_rank(enemy,v,CIRCLE))

class DefenseTests(unittest.TestCase):
    def test_mirror_force_single_6000_attacker(self):
        enemy=Monster(0,replace(BLUE,attack=6000),True,True)
        v=view(own=(Monster(0,USHI,True,True),),opposing=(enemy,),
               opponent_turn=True,battle_active=True,incoming_attacker_slot=0,incoming_target_slot=0)
        for life in (8000,2100):
            self.assertGreater(mirror_force_rank(replace(v,life=life)),0)

    def test_pending_circle_prevents_redundant_ring_draw(self):
        enemy=Monster(0,BLUE,True,True)
        v=view(opposing=(enemy,),life=1900,opposing_life=2100,
               opponent_turn=True,battle_active=True,incoming_attacker_slot=0,
               chain_sources=((False,8,1,CIRCLE),))
        self.assertTrue(ring_draw_out(enemy,v,RING))
        self.assertFalse(ring_draw_out(enemy,replace(v,pending_attack_lock_slots=(0,)),RING))
        self.assertTrue(ring_draw_out(enemy,replace(v,pending_attack_lock_slots=(1,)),RING))

if __name__=="__main__":
    unittest.main()

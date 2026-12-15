"""Regression scenarios for defensive chain coordination."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.chain_defense import coordinate

RING=511000824
TRAP=4206964
MIRROR=44095762
NEGATE=14315573
CIRCLE=18807109
CRUSH=511000822
OX=Card(5053103,1700,1000,4)
WITCH=Card(78010363,1100,1200,4)
BLUE=Card(89631139,3000,2500,8)

def view(**kw):
    return replace(Observation((),(),(),3,8000,8000,19),**kw)

def scores(*codes):
    return [ScoredChoice(Choice(i,"chain",Card(code,0,0,0),origin_zone=8),{"base":900})
            for i,code in enumerate(codes)]+[ScoredChoice(Choice(len(codes),"pass_chain"),{"base":0})]

class ChainDefenseTests(unittest.TestCase):
    def test_preserve_winning_ring(self):
        v=view(own=(),opposing=(Monster(0,WITCH,True,True),),life=2050,opposing_life=1050,
               opponent_turn=True,opposing_normal_summon_slot=0,
               pending_defensive_links=((RING,((True,0),)),))
        result=coordinate(v,scores(TRAP,CIRCLE))
        self.assertLess(result[0][0],0)
        self.assertLess(result[1][0],0)

    def test_mirror_force_makes_negate_redundant(self):
        v=view(opponent_turn=True,battle_active=True,incoming_attacker_slot=0,
               opposing=(Monster(0,OX,True,True),),
               pending_defensive_links=((MIRROR,()),))
        self.assertLess(coordinate(v,scores(NEGATE))[0][0],0)

    def test_protected_other_attacker_keeps_negate_available(self):
        v=view(opponent_turn=True,battle_active=True,incoming_attacker_slot=0,
               opposing=(Monster(0,OX,True,True),Monster(1,BLUE,True,True,effect_protection=True)),
               pending_defensive_links=((MIRROR,()),))
        self.assertNotIn(0,coordinate(v,scores(NEGATE)))

    def test_duplicate_negate(self):
        v=view(opponent_turn=True,battle_active=True,incoming_attacker_slot=0,
               opposing=(Monster(0,OX,True,True),),pending_defensive_links=((NEGATE,()),))
        self.assertLess(coordinate(v,scores(NEGATE))[0][0],0)

    def test_pending_crush_and_trap_hole(self):
        v=view(opponent_turn=True,opposing=(Monster(0,OX,True,True),),
               opposing_normal_summon_slot=0,crush_card_codes=(CRUSH,),
               pending_defensive_links=((CRUSH,()),))
        result=coordinate(v,scores(TRAP,CIRCLE))
        self.assertLess(result[0][0],0)
        self.assertLess(result[1][0],0)

    def test_choose_trap_hole_before_circle(self):
        v=view(opponent_turn=True,opposing=(Monster(0,BLUE,True,True),),
               opposing_normal_summon_slot=0,pending_defensive_links=())
        ranked=scores(CIRCLE,TRAP)
        result=coordinate(v,ranked)
        self.assertGreater(result[1][0],ranked[0].score)

    def test_distinct_removal_allowed(self):
        v=view(opponent_turn=True,opposing=(Monster(0,OX,True,True),Monster(1,BLUE,True,True)),
               opposing_normal_summon_slot=1,pending_defensive_links=((TRAP,((True,0),)),))
        self.assertNotIn(0,coordinate(v,scores(TRAP)))

    def test_challenged_link_not_assumed_resolved(self):
        v=view(opponent_turn=True,battle_active=True,incoming_attacker_slot=0,
               opposing=(Monster(0,OX,True,True),),
               chain_sources=((False,8,0,MIRROR),(True,8,0,3819470)),
               pending_defensive_links=())
        self.assertNotIn(0,coordinate(v,scores(NEGATE)))

if __name__=="__main__":
    unittest.main()

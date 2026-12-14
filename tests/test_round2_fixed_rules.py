"""Round-two explicit rules: opening sets, weak-hand refresh, emergency draw."""
import unittest
from dataclasses import replace

from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_yk import prefer_opening_defensive_sets
from ai.early_defense import card_destruction_value
from ai.kaiba_blueeyes import ring_rank, ring_draw_out, RING
from ai.predictive import initial, transitions
from ai.shared_decisions import apply_shared_preferences

WALL=Card(13945283,1000,1850,4)
STONE=Card(13039848,1300,2000,3)
OX=Card(5053103,1700,1000,4)
LAJINN=Card(97590747,1800,1000,4)
JAR=Card(34124316,900,900,3)
SANGAN=Card(26202165,1000,600,3)
HORSE=Card(68516705,1300,1550,4)
MESMERIC=Card(48642904,0,0,0)
CD=Card(72892473,0,0,0)
KURIBOH=Card(40640057,300,200,1)

def view(**kwargs):
    return replace(Observation((),(),(),5,8000,8000,1,normal_available=True),**kwargs)

def score(i,action,card=None,value=0,**kwargs):
    return ScoredChoice(Choice(i,action,card,**kwargs),{"base":value})


class OpeningTests(unittest.TestCase):
    def test_defender_set_overrides_offensive_plan(self):
        for card in (WALL,STONE):
            v=view(hand=(card,))
            ranked=[score(0,"normal_summon",card,1000000),
                    score(1,"set_monster",card,10),score(2,"end_phase")]
            result=apply_shared_preferences(v,ranked,profile="kaiba_yk_k")
            self.assertEqual(max(result,key=lambda x:x.score).choice.action,"set_monster")

    def test_rule_only_on_first_duel_turn(self):
        ranked=[score(0,"normal_summon",WALL,100),score(1,"set_monster",WALL,1)]
        original=list(ranked)
        prefer_opening_defensive_sets(view(turn=2),ranked)
        self.assertEqual(ranked,original)

    def test_attacker_and_equal_stats_unchanged(self):
        for card in (OX,JAR):
            ranked=[score(0,"normal_summon",card,100),score(1,"set_monster",card,1)]
            original=list(ranked)
            prefer_opening_defensive_sets(view(),ranked)
            self.assertEqual(ranked,original)

    def test_special_summon_positions_respect_native_options(self):
        for action in ("summon_defense","summon_set_defense"):
            ranked=[score(0,"summon_attack",WALL,1000000),score(1,action,WALL,0)]
            prefer_opening_defensive_sets(view(),ranked)
            self.assertEqual(max(ranked,key=lambda x:x.score).choice.action,action)
        ranked=[score(0,"summon_attack",WALL,100)]
        prefer_opening_defensive_sets(view(),ranked)
        self.assertEqual(ranked[0].score,100)

    def test_planner_only_sets_opening_defenders(self):
        v=view(hand=(WALL,OX),card_types=((WALL.code,33),(OX.code,17)))
        root=initial(v)
        keys={key for key,_ in transitions(root,dict(v.card_types))}
        self.assertIn(("set_monster",WALL.code),keys)
        self.assertNotIn(("normal_summon",WALL.code),keys)
        self.assertIn(("normal_summon",OX.code),keys)


class RefreshTests(unittest.TestCase):
    def test_preserve_playable_jar_and_sangan(self):
        hand=(CD,JAR,SANGAN,HORSE,MESMERIC)
        v=view(turn=7,hand=hand,card_types=((CD.code,2),(JAR.code,0x200021),
               (SANGAN.code,33),(HORSE.code,17),(MESMERIC.code,2)),
               opposing=(Monster(0,LAJINN,True,True),))
        choice=Choice(0,"activate",CD,origin_zone=2)
        self.assertLess(card_destruction_value(v,choice),0)
        self.assertLess(card_destruction_value(replace(v,normal_available=False),choice),0)

    def test_refresh_dead_equipment_still_allowed(self):
        axe=Card(40619825,0,0,0)
        mega=Card(22046459,0,0,0)
        v=view(hand=(CD,axe,mega),card_types=((CD.code,2),(axe.code,0x40002),(mega.code,0x40002)))
        self.assertGreater(card_destruction_value(v,Choice(0,"activate",CD,origin_zone=2)),0)


class RingDrawTests(unittest.TestCase):
    def test_lethal_direct_attack_can_force_draw(self):
        attacker=Monster(0,LAJINN,True,True)
        v=view(turn=24,life=1400,opposing_life=250,opposing=(attacker,),
               opponent_turn=True,battle_active=True,incoming_attacker_slot=0)
        self.assertTrue(ring_draw_out(attacker,v,RING))
        self.assertGreater(ring_rank(attacker,v,RING),0)
        self.assertLess(ring_rank(attacker,replace(v,opposing_life=2000),RING),0)
        self.assertLess(ring_rank(attacker,replace(v,hand=(KURIBOH,)),RING),0)
        self.assertLess(ring_rank(attacker,replace(v,battle_active=False),RING),0)
        self.assertLess(ring_rank(attacker,v,83555666),0)

    def test_does_not_draw_if_hit_is_not_lethal(self):
        attacker=Monster(0,LAJINN,True,True)
        v=view(turn=24,life=1400,opposing_life=250,opposing=(attacker,),
               own=(Monster(0,WALL,False,False),),opponent_turn=True,
               battle_active=True,incoming_attacker_slot=0,incoming_target_slot=0)
        self.assertLess(ring_rank(attacker,v,RING),0)


if __name__=="__main__":
    unittest.main()

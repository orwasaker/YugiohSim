"""Regression scenarios from the YK K/KK round-three logs."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.early_defense import card_destruction_value
from ai.kaiba_blueeyes import RING, ring_rank, ring_target_rank
from ai.shared_decisions import apply_shared_preferences

BLUE=Card(89631139,3000,2500,8)
HORSE=Card(68516705,1300,1550,4)
JAR=Card(34124316,900,900,3)
SANGAN=Card(26202165,1000,600,3)
LAJINN=Card(97590747,1800,1000,4)
WALL=Card(13945283,1000,1850,4)
CD=Card(72892473,0,0,0)
MIRROR=Card(44095762,0,0,0)
RING_CARD=Card(RING,0,0,0)

def view(**kw):
    return replace(Observation((),(),(),3,8000,8000,23),**kw)

def score(i,action,card=None,value=0,**kw):
    return ScoredChoice(Choice(i,action,card,**kw),{"base":value})


class RingTests(unittest.TestCase):
    def test_self_chain_does_not_invalidate_draw(self):
        own=Monster(0,HORSE,True,True)
        enemy=Monster(1,BLUE,True,True)
        v=view(own=(own,),opposing=(enemy,),life=550,opposing_life=2200,
               opponent_turn=True,battle_active=True,incoming_attacker_slot=1,
               incoming_target_slot=0,effect_code=RING,
               chain_sources=((False,8,0,RING),))
        self.assertGreater(ring_rank(enemy,v,RING),0)
        ranked=[score(0,"effect_target",BLUE,-10000,slot=1,target_zone=4,opposing_target=True),
                score(1,"effect_target",HORSE,-10000,slot=0,target_zone=4)]
        result=apply_shared_preferences(v,ranked,profile="kaiba_yk_k")
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,0)

    def test_target_lp_outcome_not_old_activation_threshold(self):
        enemy=Monster(1,BLUE,True,True)
        own=Monster(0,HORSE,True,True)
        v=view(life=550,opposing_life=2200,effect_code=RING)
        self.assertGreater(ring_target_rank(enemy,v,RING,True),
                           ring_target_rank(own,v,RING,False))

    def test_win_and_survival_before_draw_and_loss(self):
        v=view(life=1400,opposing_life=1300)
        win=Monster(0,HORSE,True,True)
        draw=Monster(1,BLUE,True,True)
        safe=Monster(2,SANGAN,True,True)
        self.assertGreater(ring_target_rank(win,v,RING,True),
                           ring_target_rank(draw,v,RING,True))
        self.assertGreater(ring_target_rank(safe,v,RING,True),
                           ring_target_rank(draw,v,RING,True))
        self.assertGreater(ring_target_rank(safe,v,RING,True),
                           ring_target_rank(safe,v,RING,False))

    def test_emergency_safe_removal_beats_draw(self):
        attacker=Monster(0,LAJINN,True,True)
        weak=Monster(1,SANGAN,True,True)
        v=view(own=(),opposing=(attacker,weak),life=1700,opposing_life=2500,
               opponent_turn=True,battle_active=True,incoming_attacker_slot=0)
        self.assertLess(ring_rank(attacker,v,RING),0)
        self.assertLess(ring_target_rank(attacker,v,RING,True),0)


class MirrorForceTests(unittest.TestCase):
    def test_one_lethal_direct_attacker(self):
        for card,life in ((HORSE,1300),(SANGAN,500)):
            v=view(opponent_turn=True,battle_active=True,life=life,
                   opposing=(Monster(0,card,True,True),),
                   incoming_attacker_slot=0,card_types=((MIRROR.code,4),))
            ranked=[score(0,"chain",MIRROR,-1,origin_zone=8),score(1,"pass_chain")]
            result=apply_shared_preferences(v,ranked,profile="kaiba_yk_k")
            self.assertEqual(max(result,key=lambda x:x.score).choice.index,0)


class CardDestructionTests(unittest.TestCase):
    def test_preserve_single_useful_reserve_after_normal_summon(self):
        for reserve in (JAR,SANGAN,LAJINN):
            v=view(hand=(CD,reserve,BLUE,HORSE),normal_available=False,
                   own=(Monster(0,WALL,False,False),),
                   opposing=(Monster(0,BLUE,True,True),))
            self.assertLess(card_destruction_value(v,Choice(0,"activate",CD,origin_zone=2)),0)

    def test_deckout_exception_preserved(self):
        v=view(hand=(CD,JAR,BLUE),opposing_hand_count=3,opposing_deck_count=2)
        self.assertGreater(card_destruction_value(v,Choice(0,"activate",CD,origin_zone=2)),0)


if __name__=="__main__":
    unittest.main()

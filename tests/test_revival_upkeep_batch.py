"""Regression cases from the KK versus KKK self-play batch."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import _conserve_low_value_revival, _price_known_bounce_equips
from ai.kaiba_mixed import imperial_order_payment, OLD_IMPERIAL_ORDER

REBORN=83764719
PREMATURE=70828912
GIANT=Card(13039848,1300,2000,3)
HORSE=Card(68516705,1300,1550,4)
VORSE=Card(14898066,1900,1200,4)
WITCH=Card(78010363,1100,1200,4)
WALL=Card(13945283,1000,1850,4)
TYPES=((GIANT.code,17),(HORSE.code,17),(VORSE.code,17),(WITCH.code,33),
       (WALL.code,33),(REBORN,2),(PREMATURE,262146),(OLD_IMPERIAL_ORDER,131076))

def view(**kw):
    return replace(Observation((),(),(),4,7100,3800,3,card_types=TYPES),**kw)

def scored(index,action,card=None,slot=None,score=0):
    return ScoredChoice(Choice(index,action,card,slot=slot),{"base":score})

class BatchRegressionTests(unittest.TestCase):
    def test_reborn_giant_is_not_free_mp2_development(self):
        v=view(own=(Monster(0,HORSE,True,True),Monster(1,VORSE,True,True)),
               hand=(GIANT,),own_grave=(GIANT,),main_phase_2=True)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=20.43),scored(1,"end_phase")]
        _conserve_low_value_revival(v,result)
        self.assertLess(result[0].score,0)

    def test_reborn_weak_attacker_can_complete_lethal(self):
        v=view(own=(Monster(0,VORSE,True,True),),own_grave=(GIANT,),
               battle_available=True,opposing_life=3000)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=1000),scored(1,"battle_phase")]
        _conserve_low_value_revival(v,result)
        self.assertEqual(result[0].score,1000)

    def test_reborn_strong_monster_not_vetoed(self):
        v=view(own=(Monster(0,VORSE,True,True),),own_grave=(VORSE,),main_phase_2=True)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=200),scored(1,"end_phase")]
        _conserve_low_value_revival(v,result)
        self.assertEqual(result[0].score,200)

    def test_premature_wall_trade_prices_equip_loss(self):
        v=view(own=(Monster(0,VORSE,True,True),),opposing=(Monster(0,WALL,True,True),),
               life=2800,opposing_life=6100,battle_active=True,
               equip_links=((False,False,0,PREMATURE),))
        result=[scored(0,"attack",VORSE,slot=0,score=21.87),scored(1,"main_phase_2",score=.1)]
        _price_known_bounce_equips(v,result)
        self.assertLess(result[0].score,result[1].score)

    def test_wall_lethal_remains_preferred(self):
        v=view(own=(Monster(0,VORSE,True,True),),opposing=(Monster(0,WALL,True,True),),
               opposing_life=900,battle_active=True,equip_links=((False,False,0,PREMATURE),))
        result=[scored(0,"attack",VORSE,slot=0,score=2000),scored(1,"main_phase_2",score=.1)]
        _price_known_bounce_equips(v,result)
        self.assertGreater(result[0].score,result[1].score)

    def test_order_counts_available_normal_summon(self):
        v=view(own=(Monster(1,WITCH,True,True),),hand=(VORSE,),normal_available=True,
               life=8000,opposing_hand_count=5,own_backrow=(OLD_IMPERIAL_ORDER,),
               own_face_up_backrow=(OLD_IMPERIAL_ORDER,),active_own_backrow=(OLD_IMPERIAL_ORDER,))
        self.assertTrue(imperial_order_payment(v))
        self.assertFalse(imperial_order_payment(replace(v,life=2400)))
        self.assertFalse(imperial_order_payment(replace(v,hand=(Card(REBORN,0,0,0),VORSE))))

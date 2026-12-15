"""Regression cases from the KK versus KKK self-play batch."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import _conserve_low_value_revival, _price_known_bounce_equips
from ai.kaiba_mixed import imperial_order_payment, OLD_IMPERIAL_ORDER, prefer_profitable_barrel_tribute
from ai.decks.yugi_set1 import wall_revival_trade, wall_revival_rank, revive_rank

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


    def test_wall_rejects_free_level_four_out(self):
        v=view(opposing=(Monster(0,VORSE,True,True),))
        self.assertEqual(wall_revival_trade(WALL,v),0)
        self.assertLess(wall_revival_rank(WALL,v),0)

    def test_wall_equipped_level_four_costs_one(self):
        boosted_horse=replace(HORSE,attack=2000)
        v=view(opposing=(Monster(0,boosted_horse,True,True),),
               equip_links=((True,True,0,40619825),))
        self.assertEqual(wall_revival_trade(WALL,v),1)
        self.assertGreater(wall_revival_rank(WALL,v),0)

    def test_wall_global_boost_does_not_cost_card(self):
        v=view(opposing=(Monster(0,replace(HORSE,attack=2000),True,True),))
        self.assertEqual(wall_revival_trade(WALL,v),0)

    def test_wall_tribute_costs_and_cheapest_out(self):
        skull=Card(70781052,2500,1200,6)
        blue=Card(89631139,3000,2500,8)
        v=view(opposing=(Monster(0,blue,True,True),))
        self.assertEqual(wall_revival_trade(WALL,v),2)
        v=replace(v,opposing=v.opposing+(Monster(1,skull,True,True),))
        self.assertEqual(wall_revival_trade(WALL,v),1)
        v=replace(v,opposing=v.opposing+(Monster(2,VORSE,True,True),))
        self.assertEqual(wall_revival_trade(WALL,v),0)

    def test_wall_counts_known_hand_out(self):
        blue=Card(89631139,3000,2500,8)
        v=view(opposing=(Monster(0,blue,True,True),),known_opposing_hand=(VORSE,))
        self.assertEqual(wall_revival_trade(WALL,v),0)

    def test_wall_borrowed_vorse_returns_to_opponent(self):
        v=view(own=(Monster(0,VORSE,True,True),),stolen_slots=(0,),
               own_grave=(WALL,),main_phase_2=True,life=5100)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=16.66),scored(1,"end_phase")]
        _conserve_low_value_revival(v,result)
        self.assertLess(result[0].score,0)

    def test_wall_profitable_tribute_out_not_vetoed(self):
        blue=Card(89631139,3000,2500,8)
        v=view(opposing=(Monster(0,blue,True,True),),own_grave=(WALL,),main_phase_2=True)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=200),scored(1,"end_phase")]
        _conserve_low_value_revival(v,result)
        self.assertEqual(result[0].score,200)

    def test_order_protects_development_with_locked_attacker(self):
        v=view(own=(Monster(0,VORSE,True,True,cannot_attack=True,cannot_change_position=True),),
               hand=(VORSE,),normal_available=True,life=8000,opposing_hand_count=2,
               own_backrow=(OLD_IMPERIAL_ORDER,),own_face_up_backrow=(OLD_IMPERIAL_ORDER,),
               active_own_backrow=(OLD_IMPERIAL_ORDER,))
        self.assertTrue(imperial_order_payment(v))
        self.assertFalse(imperial_order_payment(replace(v,opposing_hand_count=0)))
        self.assertFalse(imperial_order_payment(replace(v,life=2400)))


    def test_face_up_magician_of_faith_not_worth_premature(self):
        faith=Card(31560081,300,400,1)
        v=view(own=(Monster(0,WITCH,True,True),Monster(1,faith,False,False)),
               opposing=(Monster(0,WITCH,True,True),),own_grave=(faith,),
               battle_available=True,life=8000,opposing_life=5800,
               card_types=TYPES+((faith.code,0x200021),))
        result=[scored(0,"activate",Card(PREMATURE,0,0,0),score=44.51),
                scored(1,"battle_phase",score=-.5),scored(2,"end_phase")]
        _conserve_low_value_revival(v,result)
        self.assertLess(result[0].score,0)

    def test_weak_flip_revival_can_finish_lethal(self):
        faith=Card(31560081,300,400,1)
        bug=Card(54652250,450,600,2)
        sangan=Card(26202165,1000,600,3)
        v=view(own=(Monster(0,faith,True,True),Monster(1,VORSE,True,True),
                    Monster(2,sangan,True,True)),own_grave=(bug,),
               battle_available=True,opposing_life=3400,
               card_types=TYPES+((faith.code,0x200021),(bug.code,0x200021),(sangan.code,33)))
        result=[scored(0,"activate",Card(PREMATURE,0,0,0),score=1000),
                scored(1,"battle_phase",score=30)]
        _conserve_low_value_revival(v,result)
        self.assertEqual(result[0].score,1000)

    def test_barrel_direct_tribute_beats_unneeded_giant_revival(self):
        barrel=Card(81480460,2600,2200,7)
        v=view(own=(Monster(0,WALL,True,True),Monster(1,WITCH,True,True)),
               hand=(barrel,Card(PREMATURE,0,0,0)),own_grave=(GIANT,),
               life=8000,opposing_life=7900,normal_available=True,battle_available=True,
               card_types=TYPES+((barrel.code,33),))
        result=[scored(0,"normal_summon",barrel,score=9.88),
                scored(1,"activate",Card(PREMATURE,0,0,0),score=317.55),
                scored(2,"battle_phase",score=19.83),scored(3,"end_phase")]
        plans={}
        prefer_profitable_barrel_tribute(v,result,plans)
        _conserve_low_value_revival(v,result)
        self.assertLess(result[1].score,0)
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,0)
        self.assertEqual(set(plans[0]["slots"]),{0,1})

    def test_barrel_does_not_replace_already_winning_battle(self):
        barrel=Card(81480460,2600,2200,7)
        v=view(own=(Monster(0,WALL,True,True),Monster(1,WITCH,True,True)),
               hand=(barrel,),opposing_life=1900,normal_available=True,battle_available=True,
               card_types=TYPES+((barrel.code,33),))
        result=[scored(0,"normal_summon",barrel,score=9.88),scored(1,"battle_phase",score=1000)]
        prefer_profitable_barrel_tribute(v,result)
        self.assertEqual(result[0].score,9.88)

    def test_witch_with_live_search_effect_is_not_rejected(self):
        v=view(own=(Monster(0,VORSE,True,True),),opposing=(Monster(0,None,False,False),),
               own_grave=(WITCH,),battle_available=True)
        result=[scored(0,"activate",Card(PREMATURE,0,0,0),score=331.46),
                scored(1,"battle_phase",score=19.89)]
        _conserve_low_value_revival(v,result)
        self.assertEqual(result[0].score,331.46)

    def test_ancient_lamp_has_independent_live_effect(self):
        lamp=Card(54912977,900,1400,3)
        jinn=Card(97590747,1800,1000,4)
        v=view(hand=(jinn,),own_grave=(lamp,),normal_available=False,
               card_types=TYPES+((lamp.code,0x200021),(jinn.code,17)))
        self.assertGreater(revive_rank(lamp,v),0)

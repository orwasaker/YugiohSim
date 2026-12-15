"""Regression cases from the KK versus KKK self-play batch."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import (_conserve_low_value_revival, _price_known_bounce_equips,
    _prefer_actual_premature_target, _complete_public_summon_lethal, _defer_equal_lp_megamorph,
    _complete_public_position_lethal, _prefer_mask_recovery,
    _prefer_uncommitted_removal, _prefer_viable_attacker_to_speculative_set,
    _verified_control_lethal, _validate_immediate_battle_prediction,
    _preserve_defensive_normal_monsters, _prefer_soul_exchange_to_wasteful_placement,
    _conserve_single_target_raigeki, _conserve_boosts_against_live_wall,
    _prefer_ready_removal_before_boost, _enforce_equip_context, _preserve_tribute_resources)
from ai.kaiba_blueeyes import negate_counter_worth, mega_rank
from ai.decks.early_era import preparation_priority
from ai.chain_defense import TRACKED_TARGETS, coordinate
from ai.early_defense import pending_removed, pronged_exchange
from ai.predictive import initial, projected_battle, transitions
from ai.early_defense import card_destruction_value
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


    def test_reject_planned_weak_body_despite_other_effect_target(self):
        skull=Card(70781052,2500,1200,6)
        sangan=Card(26202165,1000,600,3)
        v=view(own=(Monster(0,WITCH,True,True),),hand=(skull,Card(PREMATURE,0,0,0)),
               own_grave=(GIANT,sangan),normal_available=False,battle_available=True,
               life=2900,opposing_life=5400,card_types=TYPES+((sangan.code,33),(skull.code,17)))
        result=[scored(0,"activate",Card(PREMATURE,0,0,0),score=317.55),
                scored(1,"battle_phase",score=10.39),scored(2,"end_phase")]
        _conserve_low_value_revival(v,result,{0:{"role":"revive","code":GIANT.code,"attack":True}})
        self.assertLess(result[0].score,0)

    def test_weak_horse_not_a_defensive_upgrade_to_stronger_board(self):
        v=view(own=(Monster(1,replace(GIANT,attack=2600),True,True),
                    Monster(0,VORSE,True,True)),
               opposing=(Monster(0,WALL,True,False),Monster(1,None,False,False)),
               opposing_grave=(HORSE,),normal_available=False,battle_available=True,
               life=7950,opposing_life=8000)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=330.21),
                scored(1,"battle_phase",score=37)]
        _conserve_low_value_revival(v,result)
        self.assertLess(result[0].score,0)

    def test_premature_target_prefers_real_payoff_to_stale_plan(self):
        v=view(own_grave=(GIANT,VORSE),effect_code=PREMATURE,life=6200)
        result=[scored(0,"grave_target",GIANT,score=1000096),
                scored(1,"grave_target",VORSE,score=10)]
        _prefer_actual_premature_target(v,result)
        self.assertGreater(result[1].score,result[0].score)

    def test_lethal_overrides_ancient_lamp_defensive_policy(self):
        lamp=Card(54912977,900,1400,3)
        jinn=Card(97590747,1800,1000,4)
        hane=Card(7089711,450,500,2)
        v=view(own=(Monster(0,jinn,True,True),Monster(1,hane,True,True),
                    Monster(2,GIANT,True,True)),hand=(lamp,),normal_available=True,
               battle_available=True,life=3900,opposing_life=4400,
               card_types=TYPES+((lamp.code,33),(jinn.code,17),(hane.code,0x200021)))
        result=[scored(0,"normal_summon",lamp,score=-10000),
                scored(1,"battle_phase",score=33.53),scored(2,"end_phase")]
        _complete_public_summon_lethal(v,result)
        self.assertGreater(result[0].score,result[1].score)
        v=replace(v,opposing_life=8000)
        result=[scored(0,"normal_summon",lamp,score=-10000),scored(1,"battle_phase",score=33.53)]
        _complete_public_summon_lethal(v,result)
        self.assertLess(result[0].score,0)

    def test_card_destruction_does_not_discard_live_tribute(self):
        bug=Card(54652250,450,600,2)
        ushi=Card(48649353,2150,1950,6)
        refresh=Card(72892473,0,0,0)
        v=view(own=(Monster(0,bug,True,True),),hand=(ushi,HORSE,refresh),
               normal_available=True,battle_available=True,life=6200,opposing_life=8000,
               card_types=TYPES+((bug.code,0x200021),(ushi.code,17),(refresh.code,2)))
        choice=Choice(0,"activate",refresh,origin_zone=2)
        self.assertLess(card_destruction_value(v,choice),0)
        self.assertGreater(card_destruction_value(replace(v,opposing_deck_count=1),choice),0)

    def test_megamorph_waits_for_real_lp_payment(self):
        mega=Card(22046459,0,0,0)
        barrel=Card(81480460,2600,2200,7)
        v=view(own=(Monster(0,barrel,True,True),),opposing=(Monster(0,None,False,False),),
               life=8000,opposing_life=8000,battle_available=True)
        result=[scored(0,"activate",mega,score=500),scored(1,"activate",Card(PREMATURE,0,0,0),score=20)]
        _defer_equal_lp_megamorph(v,result)
        self.assertLess(result[0].score,result[1].score)

    def test_megamorph_wall_exchange_not_worth_single_equip_loss(self):
        v=view(own=(Monster(0,replace(VORSE,attack=3800),True,True),),
               opposing=(Monster(0,WALL,True,False),),battle_active=True,
               equip_links=((False,False,0,22046459),))
        result=[scored(0,"attack",VORSE,slot=0,score=64.17),scored(1,"main_phase_2")]
        _price_known_bounce_equips(v,result)
        self.assertLess(result[0].score,result[1].score)


    def test_lethal_flip_summon_ancient_lamp(self):
        lamp=Card(54912977,900,1400,3)
        skull=Card(70781052,2500,1200,6)
        v=view(own=(Monster(0,skull,True,True),Monster(1,lamp,False,False)),
               normal_available=False,battle_available=True,life=3700,opposing_life=2850,
               card_types=TYPES+((lamp.code,33),(skull.code,17)))
        result=[scored(0,"reposition",lamp,slot=1,score=-10000),
                scored(1,"battle_phase",score=23.61)]
        _complete_public_position_lethal(v,result)
        self.assertGreater(result[0].score,result[1].score)

    def test_lethal_position_change_does_not_ignore_flip_reset(self):
        jar=Card(34124316,900,900,3)
        skull=Card(70781052,2500,1200,6)
        v=view(own=(Monster(0,skull,True,True),Monster(1,jar,False,False)),
               battle_available=True,opposing_life=2850,
               card_types=TYPES+((jar.code,0x200021),(skull.code,17)))
        result=[scored(0,"reposition",jar,slot=1,score=-10000),
                scored(1,"battle_phase",score=23.61)]
        _complete_public_position_lethal(v,result)
        self.assertLess(result[0].score,0)

    def test_nonlethal_position_change_keeps_normal_policy(self):
        lamp=Card(54912977,900,1400,3)
        v=view(own=(Monster(0,VORSE,True,True),Monster(1,lamp,False,False)),
               battle_available=True,opposing_life=5000)
        result=[scored(0,"reposition",lamp,slot=1,score=-10000),
                scored(1,"battle_phase",score=23.61)]
        _complete_public_position_lethal(v,result)
        self.assertEqual(result[0].score,-10000)

    def test_mask_mirror_force_over_negate_attack(self):
        mirror=Card(44095762,0,0,0)
        negate=Card(14315573,0,0,0)
        v=view(effect_code=28933734,opponent_turn=True,battle_active=True,
               opposing=(Monster(0,VORSE,True,True),Monster(1,HORSE,True,True)))
        result=[scored(0,"grave_target",negate,score=1100),
                scored(1,"grave_target",mirror,score=220)]
        _prefer_mask_recovery(v,result)
        self.assertGreater(result[1].score,result[0].score)

    def test_mask_negate_when_enemy_indestructible_by_effect(self):
        mirror=Card(44095762,0,0,0)
        negate=Card(14315573,0,0,0)
        v=view(effect_code=28933734,opposing=(Monster(0,VORSE,True,True,effect_protection=True),))
        result=[scored(0,"grave_target",negate,score=1100),
                scored(1,"grave_target",mirror,score=220)]
        _prefer_mask_recovery(v,result)
        self.assertGreater(result[0].score,result[1].score)

    def test_mask_ring_contextual_life_and_lethal(self):
        mirror=Card(44095762,0,0,0)
        ring=Card(511000824,0,0,0)
        negate=Card(14315573,0,0,0)
        v=view(effect_code=28933734,life=1550,opposing_life=6500,
               opposing=(Monster(0,VORSE,True,True),))
        def rank(v):
            result=[scored(0,"grave_target",ring,score=220),
                    scored(1,"grave_target",mirror,score=220),
                    scored(2,"grave_target",negate,score=1100)]
            _prefer_mask_recovery(v,result)
            return max(result,key=lambda x:x.score).choice.card.code
        self.assertEqual(rank(v),mirror.code)
        self.assertEqual(rank(replace(v,life=4000,opposing_life=1500)),ring.code)

    def test_mask_single_trap_target_still_retrieved(self):
        negate=Card(14315573,0,0,0)
        v=view(effect_code=28933734)
        result=[scored(0,"grave_target",negate,score=1100)]
        _prefer_mask_recovery(v,result)
        self.assertEqual(result[0].score,1100)


    def test_flip_removal_commitments_are_tracked_for_all_profiles(self):
        bug=54652250
        hane=7089711
        self.assertIn(bug,TRACKED_TARGETS)
        self.assertIn(hane,TRACKED_TARGETS)
        v=view(opposing=(Monster(0,VORSE,True,True),Monster(1,VORSE,True,True)),
               pending_defensive_links=((bug,((True,0),)),))
        self.assertTrue(pending_removed(v,v.opposing[0]))
        self.assertFalse(pending_removed(v,v.opposing[1]))

    def test_no_pronged_or_ring_on_already_covered_single_monster(self):
        bug=Card(54652250,450,600,2)
        skull=Card(70781052,2500,1200,6)
        mask=Card(28933734,900,400,2)
        pronged=Card(83887306,0,0,0)
        ring=Card(511000824,0,0,0)
        v=view(own=(Monster(0,bug,True,True),Monster(1,mask,False,False)),
               opposing=(Monster(0,skull,True,True),),life=3500,opposing_life=7200,
               pending_defensive_links=((bug.code,((True,0),)),(ring.code,((True,0),))),
               card_types=TYPES+((bug.code,0x200021),(mask.code,0x200021),
                   (skull.code,17),(pronged.code,4),(ring.code,4)))
        self.assertFalse(pronged_exchange(v))
        result=[scored(0,"chain",pronged,score=100000),scored(1,"pass_chain")]
        self.assertLess(coordinate(v,result)[0][0],0)

    def test_ring_target_distinguishes_identical_copies(self):
        ring=511000824
        v=view(effect_code=ring,life=8000,opposing_life=7200,
               opposing=(Monster(0,VORSE,True,True),Monster(1,VORSE,True,True)),
               pending_defensive_links=((54652250,((True,0),)),(ring,())))
        result=[ScoredChoice(Choice(i,"effect_target",VORSE,slot=i,
                    target_zone=4,opposing_target=True),{"base":1010.19}) for i in (0,1)]
        _prefer_uncommitted_removal(v,result)
        self.assertGreater(result[1].score,result[0].score)

    def test_winning_ring_keeps_priority_even_on_committed_target(self):
        ring=511000824
        v=view(effect_code=ring,life=8000,opposing_life=1800,
               opposing=(Monster(0,VORSE,True,True),Monster(1,WALL,True,True)),
               pending_defensive_links=((7089711,((True,0),)),(ring,())))
        result=[ScoredChoice(Choice(i,"effect_target",card,slot=i,
                    target_zone=4,opposing_target=True),{"base":score})
                for i,card,score in ((0,VORSE,20010.19),(1,WALL,1010.1))]
        _prefer_uncommitted_removal(v,result)
        self.assertGreater(result[0].score,result[1].score)

    def test_raigeki_doomed_materials_still_available(self):
        skull=Card(70781052,2500,1200,6)
        v=view(own=(Monster(0,WALL,True,True),Monster(1,WITCH,True,True)),
               opposing=(Monster(0,skull,True,True),),opponent_turn=True,
               chain_code=12580477,chain_is_own=False,
               chain_sources=((True,8,0,12580477),),pending_defensive_links=())
        self.assertTrue(pronged_exchange(v))

    def test_vorse_attack_development_beats_speculative_set(self):
        bug=Card(54652250,450,600,2)
        v=view(own=(Monster(0,bug,False,False),),
               opposing=(Monster(0,bug,True,True),Monster(1,None,False,False)),
               hand=(VORSE,Card(REBORN,0,0,0)),normal_available=True,battle_available=True,
               life=8000,opposing_life=7500,turn=6)
        result=[scored(0,"normal_summon",VORSE,score=122.05),
                ScoredChoice(Choice(1,"set_monster",VORSE),
                            {"base":63.68,"prepare_superior_battle":303.73})]
        _prefer_viable_attacker_to_speculative_set(v,result)
        self.assertGreater(result[0].score,result[1].score)

    def test_unexecutable_morph_line_and_verified_snatch_win(self):
        jinn=Card(97590747,1800,1000,4)
        rat=Card(549481,500,2000,4)
        ox=Card(5053103,3400,1000,4)
        snatch=Card(45986603,0,0,0)
        v=view(own=(Monster(0,replace(jinn,attack=900),True,True),
                    Monster(1,jinn,True,True),Monster(2,WITCH,True,True),
                    Monster(4,GIANT,True,True)),
               opposing=(Monster(0,rat,True,False),Monster(1,ox,True,True)),
               hand=(snatch,),life=5300,opposing_life=2200,turn=18,
               battle_available=True,equip_links=((False,False,0,22046459),
                                                   (True,True,1,22046459)),
               original_attacks=((jinn.code,1800),(ox.code,1700)),
               own_backrow=(22046459,),opposing_backrow=(22046459,),
               card_types=TYPES+((jinn.code,17),(rat.code,17),(ox.code,17),
                                 (22046459,262146),(snatch.code,262146)))
        self.assertGreater(projected_battle(initial(v)).enemy_life,0)
        result=[ScoredChoice(Choice(0,"battle_phase"),{"predicted_lethal":1010000}),
                scored(1,"activate",snatch,score=984),scored(2,"end_phase")]
        plans={}
        _validate_immediate_battle_prediction(v,result)
        _verified_control_lethal(v,result,plans)
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,1)
        self.assertEqual(plans[1]["slot"],1)


    def test_preparation_does_not_promote_prevent_rat_or_speculative_set(self):
        rat=Card(549481,500,2000,4)
        v=view(normal_available=True,battle_available=True,hand=(rat,))
        before={"lethal":False,"remaining_lp":8000,"own_lp":8000,
                "gain":0,"battle_value":0}
        after={"lethal":False,"remaining_lp":7500,"own_lp":8000,
               "gain":3.55,"battle_value":2,"battle_attacks":((0,None),)}
        for action in ("normal_summon","set_monster"):
            c=scored(0,action,rat,score=20)
            outcomes={("battle_phase",0):before,(action,rat.code):after}
            self.assertIsNone(preparation_priority(c,outcomes,{},v,-.5))

    def test_soul_exchange_judge_man_before_prevent_rat(self):
        rat=Card(549481,500,2000,4)
        sangan=Card(26202165,1000,600,3)
        judge=Card(30113682,2200,1500,6)
        soul=Card(68005187,0,0,0)
        raigeki=Card(12580477,0,0,0)
        v=view(opposing=(Monster(0,sangan,True,True),),
               hand=(rat,judge,soul,raigeki),life=7000,opposing_life=8000,
               battle_available=True,normal_available=True,
               card_types=TYPES+((rat.code,17),(sangan.code,33),(judge.code,17),
                                 (soul.code,2),(raigeki.code,2)))
        result=[scored(0,"normal_summon",rat,score=363.38),
                scored(1,"set_monster",rat,score=94.85),
                scored(2,"activate",soul,score=23.99),
                scored(3,"activate",raigeki,score=64.01)]
        _preserve_defensive_normal_monsters(v,result)
        _prefer_soul_exchange_to_wasteful_placement(v,result)
        self.assertLess(result[0].score,0)
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,2)

    def test_blackland_fire_dragon_before_prevent_rat_in_attack(self):
        rat=Card(549481,500,2000,4)
        dragon=Card(87564352,1500,800,4)
        v=view(opposing=(Monster(0,None,False,False),),
               hand=(rat,dragon),normal_available=True,battle_available=True,
               life=8000,opposing_life=8000,turn=2,
               card_types=TYPES+((rat.code,17),(dragon.code,17)))
        result=[scored(0,"normal_summon",rat,score=325.89),
                scored(1,"normal_summon",dragon,score=68.92),
                scored(2,"set_monster",rat,score=53.82)]
        _preserve_defensive_normal_monsters(v,result)
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,1)

    def test_prevent_rat_normal_summon_still_allowed_for_verified_lethal(self):
        rat=Card(549481,500,2000,4)
        v=view(own=(Monster(0,VORSE,True,True),),hand=(rat,),
               normal_available=True,battle_available=True,opposing_life=2300,
               card_types=TYPES+((rat.code,17),))
        result=[scored(0,"normal_summon",rat,score=1001000),
                scored(1,"set_monster",rat,score=50)]
        _preserve_defensive_normal_monsters(v,result)
        self.assertEqual(result[0].score,1001000)

    def test_raigeki_not_spent_for_faith_chip_damage_but_lethal_allowed(self):
        faith=Card(31560081,300,400,1)
        raigeki=Card(12580477,0,0,0)
        v=view(own=(Monster(0,faith,True,True),),
               opposing=(Monster(0,None,False,False),),hand=(raigeki,),
               normal_available=True,battle_available=True,life=8000,opposing_life=8000,
               card_types=TYPES+((faith.code,0x200021),(raigeki.code,2)))
        result=[scored(0,"activate",raigeki,score=308.19),scored(1,"end_phase")]
        _conserve_single_target_raigeki(v,result)
        self.assertLess(result[0].score,0)
        result=[scored(0,"activate",raigeki,score=1001000),scored(1,"end_phase")]
        _conserve_single_target_raigeki(replace(v,opposing_life=300),result)
        self.assertEqual(result[0].score,1001000)

    def test_seven_tools_not_paid_for_faith_direct_attack(self):
        faith=Card(31560081,300,400,1)
        v=view(own=(Monster(0,faith,True,True),),life=8000,opposing_life=8000,
               battle_active=True,battle_ready_slots=(),own_attacker_slot=0,
               chain_code=14315573,chain_sources=((True,8,1,14315573),))
        self.assertFalse(negate_counter_worth(v))

    def test_seven_tools_not_paid_to_destroy_witch_for_700_damage(self):
        jinn=Card(97590747,1800,1000,4)
        v=view(own=(Monster(0,jinn,True,True),),
               opposing=(Monster(0,WITCH,True,True),),life=2100,opposing_life=6100,
               battle_active=True,battle_ready_slots=(),own_attacker_slot=0,
               own_attack_target_slot=0,chain_code=14315573)
        self.assertFalse(negate_counter_worth(v))

    def test_seven_tools_can_protect_immediate_lethal(self):
        v=view(own=(Monster(0,VORSE,True,True),),life=4000,opposing_life=1800,
               battle_active=True,battle_ready_slots=(),own_attacker_slot=0,
               chain_code=14315573)
        self.assertTrue(negate_counter_worth(v))

    def test_no_boost_for_already_beatable_live_wall(self):
        mega=Card(22046459,0,0,0)
        axe=Card(40619825,0,0,0)
        v=view(own=(Monster(0,VORSE,True,True),),
               opposing=(Monster(0,WALL,True,True),),hand=(mega,axe),
               life=7000,opposing_life=8000,battle_available=True,
               original_attacks=((VORSE.code,1900),),card_types=TYPES+
                   ((mega.code,262146),(axe.code,262146)))
        result=[scored(0,"activate",mega,score=510),scored(1,"activate",axe,score=650),
                scored(2,"battle_phase",score=21.87)]
        _conserve_boosts_against_live_wall(v,result)
        self.assertLess(result[0].score,0)
        self.assertLess(result[1].score,0)
        v=replace(v,opposing=(Monster(0,WALL,True,False),))
        result=[scored(0,"activate",mega,score=510),scored(1,"battle_phase",score=20)]
        _conserve_boosts_against_live_wall(v,result)
        self.assertLess(result[0].score,0)

    def test_boost_against_wall_allowed_only_for_concrete_lethal(self):
        mega=Card(22046459,0,0,0)
        v=view(own=(Monster(0,VORSE,True,True),),
               opposing=(Monster(0,WALL,True,True),),hand=(mega,),
               life=1500,opposing_life=2500,battle_available=True,
               original_attacks=((VORSE.code,1900),),card_types=TYPES+((mega.code,262146),))
        result=[scored(0,"activate",mega,score=1060),scored(1,"battle_phase",score=20)]
        _conserve_boosts_against_live_wall(v,result)
        self.assertEqual(result[0].score,1060)


    def test_wall_not_normal_summoned_to_destroy_weak_attacker(self):
        rat=Card(549481,500,2000,4)
        v=view(hand=(WALL,),opposing=(Monster(0,rat,True,True),),
               life=8000,opposing_life=8000,normal_available=True,battle_available=True,
               card_types=TYPES+((rat.code,17),))
        result=[scored(0,"normal_summon",WALL,score=240),
                scored(1,"set_monster",WALL,score=50)]
        _preserve_defensive_normal_monsters(v,result)
        self.assertLess(result[0].score,0)
        self.assertNotIn(("normal_summon",WALL.code),
                         [key for key,_ in transitions(initial(v),dict(v.card_types))])

    def test_wall_attack_placement_preserved_for_real_lethal(self):
        v=view(hand=(WALL,),own=(Monster(0,VORSE,True,True),),
               opposing_life=2800,normal_available=True,battle_available=True)
        result=[scored(0,"normal_summon",WALL,score=1001000),
                scored(1,"set_monster",WALL,score=50)]
        _preserve_defensive_normal_monsters(v,result)
        self.assertEqual(result[0].score,1001000)
        self.assertIn(("normal_summon",WALL.code),
                      [key for key,_ in transitions(initial(v),dict(v.card_types))])

    def test_wall_not_flipped_up_for_chip_damage(self):
        v=view(own=(Monster(0,WALL,False,False),),
               life=8000,opposing_life=8000,battle_available=True)
        result=[scored(0,"reposition",WALL,slot=0,score=340),
                scored(1,"end_phase")]
        _preserve_defensive_normal_monsters(v,result)
        self.assertLess(result[0].score,0)
        self.assertNotIn(("reposition",WALL.code),
                         [key for key,_ in transitions(initial(v),dict(v.card_types))])

    def test_predictor_does_not_attack_with_giant_after_wipe_for_chip(self):
        v=view(hand=(GIANT,),life=8000,opposing_life=5700,
               normal_available=True,battle_available=True)
        keys=[key for key,_ in transitions(initial(v),dict(v.card_types))]
        self.assertIn(("set_monster",GIANT.code),keys)
        self.assertNotIn(("normal_summon",GIANT.code),keys)

    def test_save_raigeki_when_giant_can_hold_lone_la_jinn(self):
        jinn=Card(97590747,1800,1000,4)
        raigeki=Card(12580477,0,0,0)
        v=view(hand=(GIANT,raigeki),opposing=(Monster(1,jinn,True,True),),
               life=8000,opposing_life=5700,normal_available=True,battle_available=True,
               card_types=TYPES+((jinn.code,17),(raigeki.code,2)))
        result=[scored(0,"activate",raigeki,score=379.87),
                scored(1,"set_monster",GIANT,score=98.75)]
        _conserve_single_target_raigeki(v,result)
        self.assertLess(result[0].score,0)

    def test_resolve_man_eater_bug_before_redundant_megamorph(self):
        bug=Card(54652250,450,600,2)
        mega=Card(22046459,0,0,0)
        blue=Card(89631139,3000,2500,8)
        v=view(hand=(mega,blue),own=(Monster(1,bug,False,False),
                                     Monster(2,WALL,True,True)),
               opposing=(Monster(0,WALL,True,True),),
               life=7500,opposing_life=5400,normal_available=True,battle_available=True,
               card_types=TYPES+((bug.code,0x200021),(mega.code,262146),(blue.code,17)))
        result=[scored(0,"activate",mega,score=342.26),
                scored(1,"reposition",bug,slot=1,score=55)]
        _prefer_ready_removal_before_boost(v,result)
        self.assertGreater(result[1].score,result[0].score)


    def test_save_raigeki_after_establishing_defense(self):
        jinn=Card(97590747,1800,1000,4)
        rat=Card(549481,500,2000,4)
        raigeki=Card(12580477,0,0,0)
        for defender,enemy in ((WALL,jinn),(rat,VORSE)):
            v=view(own=(Monster(0,defender,False,False),),
                   opposing=(Monster(0,enemy,True,True),),
                   hand=(raigeki,),life=8000,opposing_life=8000,
                   normal_available=False,battle_available=True,
                   card_types=TYPES+((rat.code,17),(jinn.code,17),(raigeki.code,2)))
            result=[scored(0,"activate",raigeki,score=113.47),
                    scored(1,"end_phase")]
            _conserve_single_target_raigeki(v,result)
            self.assertLess(result[0].score,0)

    def test_ready_bug_destroys_lone_unknown_set_before_raigeki(self):
        bug=Card(54652250,450,600,2)
        skull=Card(70781052,2500,1200,6)
        raigeki=Card(12580477,0,0,0)
        v=view(own=(Monster(0,bug,False,False),Monster(2,skull,True,True)),
               opposing=(Monster(0,None,False,False),),
               hand=(raigeki,),life=7000,opposing_life=6000,battle_available=True,
               card_types=TYPES+((bug.code,0x200021),(skull.code,17),(raigeki.code,2)))
        result=[scored(0,"activate",raigeki,score=369.56),
                scored(1,"reposition",bug,slot=0,score=55)]
        _prefer_ready_removal_before_boost(v,result)
        self.assertGreater(result[1].score,result[0].score)

    def test_megamorph_cannot_weaken_defense_position_wall(self):
        mega=Card(22046459,0,0,0)
        v=view(own=(Monster(1,HORSE,True,True),Monster(2,GIANT,False,False)),
               opposing=(Monster(0,WALL,True,False),),
               hand=(mega,),life=3850,opposing_life=600,main_phase_2=True,
               battle_available=False,card_types=TYPES+((mega.code,262146),))
        self.assertLess(mega_rank(v.opposing[0],v,True),0)
        self.assertNotIn(("activate",mega.code),
                         [key for key,child in transitions(initial(v),dict(v.card_types))
                          if any(enemy and slot==0 and code==mega.code for _,enemy,slot,code in child.equips)])
        result=[scored(0,"activate",mega,score=730),scored(1,"end_phase")]
        _enforce_equip_context(v,result)
        self.assertLess(result[0].score,0)

    def test_no_premature_mp2_equip_against_harmless_wall(self):
        mega=Card(22046459,0,0,0)
        axe=Card(40619825,0,0,0)
        dragon=Card(87564352,1500,800,4)
        v=view(own=(Monster(0,dragon,True,True),),
               opposing=(Monster(0,WALL,True,False),),
               hand=(mega,axe),life=6500,opposing_life=8000,
               main_phase_2=True,battle_available=False,
               card_types=TYPES+((dragon.code,17),(mega.code,262146),(axe.code,262146)))
        result=[scored(0,"activate",mega,score=750),scored(1,"activate",axe,score=650),
                scored(2,"end_phase")]
        _enforce_equip_context(v,result)
        self.assertLess(result[0].score,0)
        self.assertLess(result[1].score,0)

    def test_useful_megamorph_not_automatically_demoted_below_defensive_tribute(self):
        mega=Card(22046459,0,0,0)
        dragon=Card(87564352,1500,800,4)
        labyrinth=Card(67284908,0,3000,5)
        v=view(own=(Monster(0,HORSE,True,True),),
               opposing=(Monster(0,dragon,True,True),),
               hand=(mega,labyrinth),life=6500,opposing_life=7650,
               normal_available=True,battle_available=True,
               card_types=TYPES+((dragon.code,17),(mega.code,262146),(labyrinth.code,17)))
        result=[scored(0,"activate",mega,score=786),
                scored(1,"set_monster",labyrinth,score=26.67),
                scored(2,"battle_phase",score=-.5),scored(3,"end_phase")]
        _preserve_tribute_resources(v,result)
        self.assertGreater(result[0].score,result[1].score)
        # A truly higher-valued defensive tribute remains a candidate.
        result=[scored(0,"activate",mega,score=786),
                scored(1,"set_monster",labyrinth,score=900),
                scored(2,"end_phase")]
        _preserve_tribute_resources(v,result)
        self.assertGreater(result[1].score,result[0].score)

    def test_ancient_lamp_not_revived_as_unnecessary_defensive_body(self):
        lamp=Card(54912977,900,1400,3)
        jar=Card(34124316,900,900,3)
        v=view(own=(Monster(0,HORSE,True,True),),
               opposing=(Monster(0,None,False,False),Monster(1,None,False,False)),
               hand=(Card(REBORN,0,0,0),),own_grave=(jar,),opposing_grave=(lamp,),
               life=8000,opposing_life=8000,normal_available=False,battle_available=True,
               card_types=TYPES+((lamp.code,33),(jar.code,0x200021)))
        self.assertLessEqual(revive_rank(lamp,v),0)
        result=[scored(0,"activate",Card(REBORN,0,0,0),score=32.82),
                scored(1,"battle_phase",score=19.89),scored(2,"end_phase")]
        _conserve_low_value_revival(v,result,{0:{"role":"revive","code":lamp.code,"attack":False}})
        self.assertLess(result[0].score,0)

    def test_ancient_lamp_revival_with_la_jinn_is_still_valid(self):
        lamp=Card(54912977,900,1400,3)
        jinn=Card(97590747,1800,1000,4)
        v=view(hand=(jinn,),normal_available=False,battle_available=True,
               card_types=TYPES+((lamp.code,33),(jinn.code,17)))
        self.assertGreater(revive_rank(lamp,v),0)

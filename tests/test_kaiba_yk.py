import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_yk import shared_yk_preferences, empty_field_defense, prefer_facedown_flips, WHITE_HOLE, CALL_OF_GRAVE
from ai.kaiba_mixed import OLD_IMPERIAL_ORDER, imperial_order_prompt_source
from ai.backrow_removal import target_value

HANE=Card(7089711,450,500,2)
GERM=Card(95178994,1000,100,2)
OX=Card(5053103,1700,1000,4)
MEGA=Card(66362965,4400,1200,6)
LAJINN=Card(97590747,1800,1000,4)
CD=Card(72892473,0,0,0)
JAMMER=Card(77414722,0,0,0)

def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,normal_available=True),**kw)

def score(i,action,card=None,value=0,**kw):
    return ScoredChoice(Choice(i,action,card,**kw),{"base":value})

class YKTests(unittest.TestCase):
    def test_specialized_counters_set_and_prefer_to_jammer(self):
        for code in (WHITE_HOLE,CALL_OF_GRAVE):
            trap=Card(code,0,0,0)
            v=view(hand=(trap,),card_types=((code,4),))
            result=[score(0,"set_spell_trap",trap,-25),score(1,"end_phase")]
            shared_yk_preferences(v,result)
            self.assertGreater(result[0].score,result[1].score)
            result=[score(0,"chain",trap,-100,origin_zone=8),score(1,"chain",JAMMER,1000000),score(2,"pass_chain")]
            shared_yk_preferences(replace(v,opponent_turn=True),result)
            self.assertGreater(result[0].score,result[1].score)

    def test_card_destruction_refreshes_dead_tribute_hand(self):
        tributes=(Card(30113682,2200,1500,6),Card(89631139,3000,2500,8),
                  Card(67284908,0,3000,5),Card(48649353,2150,1950,6))
        v=view(hand=(CD,)+tributes,card_types=((CD.code,2),)+tuple((c.code,17) for c in tributes))
        result=[score(0,"activate",CD,-100,origin_zone=2),score(1,"end_phase")]
        shared_yk_preferences(v,result)
        self.assertGreater(result[0].score,result[1].score)
        pot=Card(55144522,0,0,0)
        result=[score(0,"activate",CD,1000000,origin_zone=2),score(1,"end_phase")]
        shared_yk_preferences(replace(v,hand=v.hand+(pot,)),result)
        self.assertLess(result[0].score,0)

    def test_card_destruction_registered_in_generic_scorer(self):
        from ai.decks.early_era import score_choices
        from ai.shared_decisions import apply_shared_preferences
        axe=Card(40619825,0,0,0)
        morph=Card(22046459,0,0,0)
        v=view(hand=(CD,axe,morph),card_types=((CD.code,2),(axe.code,0x40002),(morph.code,0x40002)))
        choices=(Choice(0,"activate",CD,origin_zone=2),Choice(1,"end_phase"))
        ranked=score_choices(v,choices,"kaiba_yk_bokori",planning=False)
        self.assertIn(0,{x.choice.index for x in ranked})
        ranked=apply_shared_preferences(v,ranked,profile="kaiba_yk_bokori")
        self.assertEqual(max(ranked,key=lambda x:x.score).choice.index,0)
        # Floodgate still prevents the optional spell.
        locked=replace(v,own_backrow=(OLD_IMPERIAL_ORDER,),own_face_up_backrow=(OLD_IMPERIAL_ORDER,))
        ranked=score_choices(locked,choices,"kaiba_yk_bokori",planning=False)
        ranked=apply_shared_preferences(locked,ranked,profile="kaiba_yk_bokori")
        self.assertLess(next(x.score for x in ranked if x.choice.index==0),0)

    def test_card_destruction_keeps_live_equip_combination(self):
        from ai.early_defense import card_destruction_value
        axe=Card(40619825,0,0,0)
        morph=Card(22046459,0,0,0)
        v=view(hand=(CD,axe,morph,OX),card_types=((CD.code,2),(axe.code,0x40002),
                  (morph.code,0x40002),(OX.code,17)))
        self.assertLess(card_destruction_value(v,Choice(0,"activate",CD,origin_zone=2)),0)
        v=replace(v,hand=(CD,axe,morph,Card(83764719,0,0,0)),card_types=v.card_types+((83764719,2),))
        self.assertLess(card_destruction_value(v,Choice(0,"activate",CD,origin_zone=2)),0)

    def test_card_destruction_keeps_attackers_after_normal_used(self):
        from ai.early_defense import card_destruction_value
        vorse=Card(14898066,1900,1200,4)
        ryu=Card(24611934,1600,1200,4)
        blue=Card(89631139,3000,2500,8)
        v=view(hand=(CD,LAJINN,LAJINN,ryu,blue),normal_available=False,main_phase_2=True,
               own=(Monster(0,vorse,True,True),Monster(1,vorse,True,True),Monster(2,LAJINN,True,True)))
        choice=Choice(0,"activate",CD,origin_zone=2)
        self.assertLess(card_destruction_value(v,choice),0)
        # Keep the explicit guaranteed opponent deck-out exception.
        self.assertGreater(card_destruction_value(replace(v,opposing_deck_count=1,opposing_hand_count=2),choice),0)

    def test_card_destruction_sets_useful_trap_first(self):
        for code in (14315573,18807109):
            trap=Card(code,0,0,0)
            blue=Card(89631139,3000,2500,8)
            axe=Card(40619825,0,0,0)
            v=view(hand=(CD,trap,blue,axe),card_types=((CD.code,2),(code,4),(axe.code,2)))
            options=[score(0,"activate",CD,50,origin_zone=2),score(1,"set_spell_trap",trap,-25),score(2,"end_phase")]
            shared_yk_preferences(v,options)
            self.assertGreater(options[0].score,0)
            self.assertGreater(options[1].score,options[0].score)
            # Once the useful trap has been set, allow the refresh.
            v=replace(v,hand=(CD,blue,axe),own_backrow=(code,))
            options=[score(0,"activate",CD,50,origin_zone=2),score(2,"end_phase")]
            shared_yk_preferences(v,options)
            self.assertGreater(options[0].score,options[1].score)

    def test_jammer_allows_enemy_card_destruction_to_refresh_brick(self):
        from ai.kaiba_blueeyes import counter_worth
        blue=Card(89631139,3000,2500,8)
        skull=Card(70781052,2500,1200,6)
        v=view(hand=(blue,),opponent_turn=True,normal_available=False,
               opposing=(Monster(0,skull,True,True),),opposing_hand_count=2,
               chain_code=CD.code,card_types=((CD.code,2),(blue.code,17),(JAMMER.code,4)))
        self.assertFalse(counter_worth(JAMMER.code,v))
        # A dangerous deck-out or a valuable defensive card still warrants a counter.
        self.assertTrue(counter_worth(JAMMER.code,replace(v,deck_count=1)))
        self.assertTrue(counter_worth(JAMMER.code,replace(v,hand=(OX,))))
        self.assertTrue(counter_worth(JAMMER.code,replace(v,opposing_hand_count=4)))
        self.assertFalse(counter_worth(JAMMER.code,replace(v,opposing_deck_count=1)))

    def test_card_destruction_preserves_live_soul_exchange(self):
        from ai.early_defense import card_destruction_value
        soul=Card(68005187,0,0,0)
        judge=Card(30113682,2200,1500,6)
        v=view(hand=(CD,soul,judge),own=(Monster(0,LAJINN,True,True),),
               opposing=(Monster(0,OX,True,True),),
               card_types=((CD.code,2),(soul.code,2),(judge.code,17)))
        choice=Choice(0,"activate",CD,origin_zone=2)
        self.assertLess(card_destruction_value(v,choice),0)
        self.assertLess(card_destruction_value(replace(v,normal_available=False),choice),0)
        # Without a target or our own bodies, this is still a dead hand.
        self.assertGreater(card_destruction_value(replace(v,own=(),opposing=()),choice),0)

    def test_hane_hane_last_resort_not_preferred_to_normal_development(self):
        v=view(hand=(HANE,),opposing_hand_count=3)
        result=[score(0,"set_monster",HANE,-55),score(1,"end_phase")]
        empty_field_defense(v,result)
        self.assertGreater(result[0].score,result[1].score)
        result=[score(0,"set_monster",HANE,-55),score(1,"end_phase"),score(2,"normal_summon",OX,100)]
        empty_field_defense(v,result)
        self.assertLess(result[0].score,result[2].score)

    def test_hane_hane_empty_enemy_hand_still_sets(self):
        v=view(hand=(HANE,),opposing_hand_count=0)
        result=[score(0,"normal_summon",HANE,-82),score(1,"set_monster",HANE,-84),score(2,"end_phase")]
        empty_field_defense(v,result)
        prefer_facedown_flips(v,result)
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,1)

    def test_fixed_flip_position_overrides_prediction(self):
        for card in (Card(34124316,900,900,3),Card(54652250,450,600,2),HANE,Card(12345,2000,100,4)):
            v=view(card_types=((card.code,0x200021),))
            result=[score(0,"summon_attack",card,1000000),score(1,"summon_defense",card,1),
                    score(2,"summon_set_defense",card,-100)]
            prefer_facedown_flips(v,result)
            self.assertEqual(max(result,key=lambda x:x.score).choice.index,2)
            result=[score(0,"summon_attack",card,10),score(1,"summon_defense",card,0)]
            prefer_facedown_flips(v,result)
            self.assertEqual(max(result,key=lambda x:x.score).choice.index,0)
            result=[score(0,"normal_summon",card,1000000),score(1,"set_monster",card,10),
                    score(2,"end_phase")]
            prefer_facedown_flips(v,result)
            self.assertEqual(max(result,key=lambda x:x.score).choice.index,1)

    def test_ancient_lamp_not_affected_by_fixed_flip_rule(self):
        lamp=Card(54912977,900,1400,3)
        v=view(card_types=((lamp.code,0x21),))
        result=[score(0,"summon_attack",lamp,10),score(1,"summon_set_defense",lamp,0)]
        prefer_facedown_flips(v,result)
        self.assertEqual(max(result,key=lambda x:x.score).choice.index,0)

    def test_emergency_empty_field_defense(self):
        v=view(life=3700,opposing=(Monster(0,MEGA,True,True),Monster(1,LAJINN,True,True)),hand=(GERM,))
        result=[score(0,"set_monster",GERM,-55),score(1,"end_phase")]
        empty_field_defense(v,result)
        self.assertGreater(result[0].score,result[1].score)

    def test_own_megamorph_now_boosts_enemy(self):
        v=view(life=3700,opposing_life=5200,
               opposing=(Monster(0,MEGA,True,True),Monster(1,LAJINN,True,True)),
               own_backrow=(22046459,),own_face_up_backrow=(22046459,),
               original_attacks=((MEGA.code,2200),),equip_links=((False,True,0,22046459),))
        self.assertGreaterEqual(target_value(5318639,False,0,22046459,True,v),100)
        self.assertLess(target_value(5318639,False,0,22046459,True,replace(v,life=6000)),0)

    def test_old_order_native_description(self):
        v=view(own_face_up_backrow=(OLD_IMPERIAL_ORDER,))
        self.assertEqual(imperial_order_prompt_source(OLD_IMPERIAL_ORDER<<20,"standby",v),OLD_IMPERIAL_ORDER)
        self.assertEqual(imperial_order_prompt_source(61740673<<4,"standby",v),OLD_IMPERIAL_ORDER)
        self.assertEqual(imperial_order_prompt_source(0,"standby",v,"kaiba_yk_counter"),OLD_IMPERIAL_ORDER)
        self.assertEqual(imperial_order_prompt_source(0,"main",v,"kaiba_yk_counter"),0)
        self.assertEqual(imperial_order_prompt_source(7089711<<20,"standby",v,"kaiba_yk_counter",(7089711,)),0)
        self.assertEqual(imperial_order_prompt_source(0,"standby",replace(v,opponent_turn=True),"kaiba_yk_counter"),0)

if __name__=="__main__":
    unittest.main()

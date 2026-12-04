import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_mixed import apply_mixed_monster_preferences, barrel_target_rank, MEGACYBER

BARREL=81480460
B=Card(BARREL,2600,2200,7)
M=Card(MEGACYBER,2200,1200,6)
RAT=Card(549481,500,2000,4)
OX=Card(5053103,1700,1000,4)
BLUE=Card(89631139,3000,2500,8)
JAR=Card(34124316,900,900,3)

def v(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,battle_available=True,normal_available=True),**kw)

def c(i,action,card=None,score=0,**kw):
    return ScoredChoice(Choice(i,action,card,**kw),{"base":score})

class MixedMonsterTests(unittest.TestCase):
    def test_barrel_before_predicted_lethal(self):
        view=v(own=(Monster(0,B,True,True),),opposing=(Monster(0,OX,True,True),))
        options=[c(0,"activate",B,100000,origin_zone=4,origin_slot=0),
                 c(1,"battle_phase",score=1010000)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[0].score,options[1].score)

    def test_barrel_does_not_override_disabled_or_no_safe_target(self):
        view=v(own=(Monster(0,B,True,True,disabled=True),),opposing=(Monster(0,OX,True,True),))
        a=c(0,"activate",B,-10000,origin_zone=4,origin_slot=0)
        options=[a,c(1,"battle_phase",score=200)]
        apply_mixed_monster_preferences(view,options)
        self.assertEqual(options[0].score,-10000)
        options=[a,c(1,"end_phase")]
        view=replace(view,own=(Monster(0,B,True,True),),life=500,
                     equip_links=((True,True,0,65169794),))
        apply_mixed_monster_preferences(view,options)
        self.assertEqual(options[0].score,-10000)

    def test_barrel_prioritizes_unbeatable_monster(self):
        view=v(own=(Monster(0,B,True,True),),opposing=(Monster(0,OX,True,True),Monster(1,BLUE,True,True)),
               effect_code=BARREL)
        options=[c(0,"effect_target",OX,1000000,slot=0,target_zone=4,opposing_target=True),
                 c(1,"effect_target",BLUE,0,slot=1,target_zone=4,opposing_target=True)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[1].score,options[0].score)

    def test_megacyber_before_normal_and_control_spell(self):
        view=v(own=(Monster(0,RAT,False,False),),
               opposing=(Monster(0,OX,True,True),Monster(1,OX,True,True),Monster(2,OX,True,True)))
        options=[c(0,"special_summon",M,65),c(1,"normal_summon",M,1000000),
                 c(2,"activate",Card(4031928,0,0,0),1100000)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[0].score,options[2].score)
        self.assertLess(options[1].score,0)

    def test_simultaneous_barrel_and_megacyber(self):
        view=v(own=(Monster(0,B,True,True),),
               opposing=(Monster(0,OX,True,True),Monster(1,OX,True,True),Monster(2,OX,True,True)))
        options=[c(0,"special_summon",M,65),c(1,"activate",B,100000,origin_zone=4,origin_slot=0),
                 c(2,"battle_phase",score=1000000)]
        apply_mixed_monster_preferences(view,options)
        self.assertGreater(options[0].score,options[1].score)
        self.assertGreater(options[1].score,options[2].score)

    def test_megacyber_retained_before_imminent_cyber_jar_reset(self):
        view=v(own=(Monster(0,JAR,False,False),),
               opposing=(Monster(0,OX,True,True),Monster(1,OX,True,True),Monster(2,OX,True,True)))
        options=[c(0,"special_summon",M,65),c(1,"reposition",JAR,300,slot=0)]
        apply_mixed_monster_preferences(view,options)
        self.assertLess(options[0].score,options[1].score)

    def test_order_pay_only_for_advantage_and_safe_lp(self):
        from ai.kaiba_mixed import OLD_IMPERIAL_ORDER, imperial_order_payment, apply_imperial_order_payment
        io=OLD_IMPERIAL_ORDER
        view=v(own=(Monster(0,B,True,True),Monster(1,OX,True,True)),
               opposing=(Monster(0,RAT,True,False),),own_face_up_backrow=(io,),
               own_backrow=(io,),opposing_hand_count=4,effect_code=io,life=6050)
        self.assertTrue(imperial_order_payment(view))
        self.assertFalse(imperial_order_payment(replace(view,life=2400)))
        self.assertFalse(imperial_order_payment(replace(view,own=())))
        self.assertFalse(imperial_order_payment(replace(view,hand=(Card(83764719,0,0,0),),
                                card_types=((83764719,2),))))
        self.assertFalse(imperial_order_payment(replace(view,own_face_up_backrow=(io,51452091))))
        options=[c(0,"yes",score=-5),c(1,"no",score=0)]
        apply_imperial_order_payment(view,options)
        self.assertGreater(options[0].score,options[1].score)

    def test_equip_preserves_body_against_wall(self):
        from ai.kaiba_mixed import prefer_equip_over_tribute
        axe=Card(40619825,0,0,0)
        vorse=Card(14898066,1900,1200,4)
        view=v(own=(Monster(0,vorse,True,True),),opposing=(Monster(0,RAT,True,False),),
               hand=(M,axe),card_types=((M.code,0x21),(axe.code,0x40002),(vorse.code,0x11)))
        options=[c(0,"normal_summon",M,1000000),c(1,"activate",axe,65,origin_zone=2),
                 c(2,"battle_phase",score=0)]
        intents={}
        prefer_equip_over_tribute(view,options,intents)
        self.assertGreater(options[1].score,options[0].score)
        self.assertEqual(intents[1]["slot"],0)

    def test_equip_not_preferred_if_tribute_is_stronger_lethal(self):
        from ai.kaiba_mixed import prefer_equip_over_tribute
        axe=Card(40619825,0,0,0)
        vorse=Card(14898066,1900,1200,4)
        enemy=Monster(0,Card(1,2400,1000),True,True)
        # Axe on Vorse would deal 500; Axe on a stronger tribute would
        # deal 800 and win immediately.
        view=v(own=(Monster(0,vorse,True,True),),opposing=(enemy,),opposing_life=700,
               hand=(M,axe),card_types=((M.code,0x21),(axe.code,0x40002),(vorse.code,0x11)))
        options=[c(0,"normal_summon",M,1000000),c(1,"activate",axe,65,origin_zone=2),
                 c(2,"battle_phase",score=0)]
        prefer_equip_over_tribute(view,options)
        self.assertLess(options[1].score,options[0].score)

    def test_jammer_does_not_discard_last_card_against_hand_disruption(self):
        from ai.kaiba_blueeyes import counter_worth, JAMMER
        for code in (17375316,42829885,44763025):
            view=v(hand=(JAR,),chain_code=code,card_types=((code,2),))
            self.assertFalse(counter_worth(JAMMER,view))
            self.assertTrue(counter_worth(JAMMER,replace(view,hand=(JAR,OX))))
        view=v(hand=(JAR,),chain_code=12580477,card_types=((12580477,2),))
        self.assertTrue(counter_worth(JAMMER,view))

    def test_ready_lethal_ignores_unrelated_unknown_set(self):
        from ai.kaiba_mixed import public_battle_win, conserve_optional_lp
        view=v(own=(Monster(0,M,True,True),),opposing=(Monster(0,JAR,True,True),Monster(1,None,False,False)),
               opposing_life=1050,life=1800)
        self.assertTrue(public_battle_win(view))
        options=[c(0,"activate",Card(70828912,0,0,0),1000000),c(1,"battle_phase",score=100)]
        conserve_optional_lp(view,options)
        self.assertGreater(options[1].score,options[0].score)
        self.assertFalse(public_battle_win(replace(view,opposing_backrow=(None,))))
        self.assertFalse(public_battle_win(replace(view,attack_declarations_blocked=True)))

    def test_paid_hand_disruption_preserves_low_lp(self):
        from ai.kaiba_mixed import conserve_optional_lp
        spell=Card(17375316,0,0,0)
        view=v(life=2100,opposing_hand_count=3)
        options=[c(0,"activate",spell,1100),c(1,"end_phase",score=0)]
        conserve_optional_lp(view,options)
        self.assertLess(options[0].score,0)
        options=[c(0,"activate",spell,1100),c(1,"end_phase",score=0)]
        conserve_optional_lp(replace(view,known_opposing_hand=(Card(12580477,0,0,0),)),options)
        self.assertGreater(options[0].score,0)

    def test_paid_revival_still_allowed_when_needed(self):
        from ai.kaiba_mixed import conserve_optional_lp
        view=v(own=(Monster(0,M,True,True),),opposing=(Monster(0,BLUE,True,True),),
               life=1100,opposing_life=1050)
        options=[c(0,"activate",Card(70828912,0,0,0),900),c(1,"battle_phase",score=0)]
        conserve_optional_lp(view,options)
        self.assertEqual(options[0].score,900)

    def test_known_kuriboh_keeps_paid_win_preparation(self):
        from ai.kaiba_mixed import conserve_optional_lp
        from ai.early_rules import KURIBOH
        view=v(own=(Monster(0,M,True,True),),opposing_life=1050,life=3000,
               known_opposing_hand=(Card(KURIBOH,300,200,1),),opposing_hand_count=1)
        options=[c(0,"activate",Card(17375316,0,0,0),1100),c(1,"battle_phase",score=100)]
        conserve_optional_lp(view,options)
        self.assertEqual(options[0].score,1100)

if __name__=="__main__":
    unittest.main()

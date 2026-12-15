"""WC 2004 policy regressions: native choice legality stays authoritative."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.lp_support import (lp_support_value, HEALER, WISHES, JAVELIN, GIFT,
                           FUSION_SAGE, POLY, KISEITAI)
from ai.predictive import (initial, equip_transition, refresh_dynamic_equips,
                           dynamic_battle_context, attack_step, transitions,
                           UNITED_WE_STAND, MAGE_POWER, FUSIONS)

NORMAL=Card(10000001,1000,1000,4)
TYPES=tuple((code,4) for code in (HEALER,WISHES,JAVELIN,GIFT))+(
    (FUSION_SAGE,2),(POLY,2),(NORMAL.code,17),(KISEITAI,33),
    (UNITED_WE_STAND,262146),(MAGE_POWER,262146))

def view(**kw):
    return replace(Observation((),(),(),4,8000,8000,2,card_types=TYPES),**kw)

def choice(code,action="activate"):
    return Choice(0,action,Card(code,0,0,0))

class WC2004Policies(unittest.TestCase):
    def test_set_all_recovery_traps(self):
        for code in (HEALER,WISHES,JAVELIN,GIFT):
            self.assertGreater(lp_support_value(choice(code,"set_spell_trap"),view()),0)

    def test_always_use_healer_and_wishes_when_legal(self):
        for code in (HEALER,WISHES):
            self.assertGreater(lp_support_value(choice(code,"chain"),view(opponent_turn=True)),0)

    def test_javelin_exact_1500_threshold_and_lethal_exception(self):
        for attack,life,expected in ((1499,8000,False),(1500,8000,True),(900,900,True)):
            enemy=Monster(0,replace(NORMAL,attack=attack),True,True)
            v=view(opposing=(enemy,),life=life,opponent_turn=True,battle_active=True,
                   incoming_attacker_slot=0,pending_battle_damage=attack)
            self.assertEqual(lp_support_value(choice(JAVELIN,"chain"),v)>0,expected)

    def test_gift_counts_both_fields_including_set_monsters(self):
        enemy=Monster(0,NORMAL,True,True)
        a=Monster(0,NORMAL,False,False)
        b=Monster(1,NORMAL,True,True)
        self.assertLess(lp_support_value(choice(GIFT,"chain"),view(own=(a,),opposing=(enemy,))),0)
        self.assertGreater(lp_support_value(choice(GIFT,"chain"),view(own=(a,b),opposing=(enemy,))),0)

    def test_fusion_sage_uses_own_remaining_deck_composition(self):
        self.assertLess(lp_support_value(choice(FUSION_SAGE),view(own_deck_counts=())),0)
        self.assertGreater(lp_support_value(choice(FUSION_SAGE),view(own_deck_counts=((POLY,1),))),0)

    def test_united_we_stand_counts_only_face_up_monsters(self):
        a,b,c=(Monster(0,NORMAL,True,True),Monster(1,NORMAL,True,True),
               Monster(2,NORMAL,False,False))
        s=initial(view(own=(a,b,c)))
        child=equip_transition(s,UNITED_WE_STAND,a)
        self.assertEqual(child.own[0].card.attack,2600)
        self.assertEqual(child.own[0].card.defense,2600)
        after=refresh_dynamic_equips(child,replace(child,own=(child.own[0],c)))
        self.assertEqual(after.own[0].card.attack,1800)

    def test_mage_power_counts_own_backrow_and_itself(self):
        a=Monster(0,NORMAL,True,True)
        s=initial(view(own=(a,),own_backrow=(HEALER,WISHES),opposing_backrow=(GIFT,)))
        child=equip_transition(s,MAGE_POWER,a)
        self.assertEqual(child.own[0].card.attack,2500)
        self.assertEqual(child.own[0].card.defense,2500)
        after=refresh_dynamic_equips(child,replace(child,back=child.back+(GIFT,)))
        self.assertEqual(after.own[0].card.attack,3000)
        ready=initial(view(own=(a,),own_backrow=(HEALER,MAGE_POWER)))
        self.assertEqual(equip_transition(ready,MAGE_POWER,a,already_in_back=True).own[0].card.attack,2000)

    def test_united_we_stand_updates_after_battle_casualty(self):
        a,b=Monster(0,NORMAL,True,True),Monster(1,NORMAL,True,True)
        t=Monster(0,replace(NORMAL,attack=1100),True,True)
        s=equip_transition(initial(view(own=(a,b),opposing=(t,))),UNITED_WE_STAND,a)
        result=attack_step(s.own,s.opp,s.life,s.enemy_life,b,t,dynamic=dynamic_battle_context(s))
        self.assertEqual(len(result.own),1)
        self.assertEqual(result.own[0].card.attack,1800)

    def test_st_joan_recipe(self):
        self.assertEqual(FUSIONS[21175632],(84080939,57579381))

    def test_kiseitai_planner_reserves_facedown_effect(self):
        card=Card(KISEITAI,300,800,2)
        v=view(hand=(card,),normal_available=True,battle_available=True)
        actions=[key for key,_ in transitions(initial(v),dict(v.card_types))]
        self.assertIn(("set_monster",KISEITAI),actions)
        self.assertNotIn(("normal_summon",KISEITAI),actions)

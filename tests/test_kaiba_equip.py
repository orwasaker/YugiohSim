import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_equip import *
from ai.predictive import attack_step
from ai.floodgates import IMPERIAL_ORDER, ANTI_SPELL, SKILL_DRAIN

M=Card(MAHA,1550,1400,4)
V=Card(VORSE,1900,1200,4)
B=Card(89631139,3000,2500,8)
J=Card(JAR,900,900,3)
A=Card(AXE,0,0,0)
S=Card(98495314,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,2,
        card_types=((MAHA,0x21),(VORSE,0x11),(B.code,0x11),(JAR,0x200021),(AXE,0x40002),(S.code,0x40002))),**kw)

class EquipPolicy(unittest.TestCase):
    def test_witch_equip_or_vorse(self):
        v=view(hand=(A,))
        self.assertGreater(witch_rank(v,M),witch_rank(v,V))
        self.assertGreater(witch_rank(view(),V),witch_rank(view(),M))
    def test_witch_cyber_jar_when_combo_cannot_win(self):
        v=view(hand=(S,),opposing=(Monster(0,B,True,True),))
        self.assertGreater(witch_rank(v,J),witch_rank(v,M))
        self.assertGreater(witch_rank(replace(v,hand=(A,)),M),witch_rank(replace(v,hand=(A,)),J))
    def test_two_swords_and_minimal_combo(self):
        v=view(hand=(S,S))
        self.assertEqual(best_combo(v,M,3000)[0],3550)
        self.assertEqual(best_combo(v,M,2000)[1],(S.code,))
    def test_negated_and_delayed(self):
        for gate in (IMPERIAL_ORDER,ANTI_SPELL):
            v=view(hand=(A,),opposing_backrow=(gate,))
            self.assertEqual(usable_equips(v),())
            self.assertGreater(witch_rank(v,V),witch_rank(v,M))
        self.assertEqual(best_combo(view(hand=(A,),opposing_backrow=(SKILL_DRAIN,)),M)[0],2550)
    def test_metal_offense_only(self):
        a=Monster(0,Card(VORSE,2200,1500,4),True,True)
        d=Monster(0,B,True,True)
        step=attack_step((a,),(d,),8000,8000,a,d,metal_slots=(0,))
        self.assertEqual(step.enemy_life,7300)
        self.assertEqual(step.own,(a,))
        defense=attack_step((d,),(a,),8000,8000,d,a)
        self.assertEqual(defense.enemy_life,7200)
    def test_black_pendant_burn_after_battle(self):
        a=Monster(0,B,True,True)
        d=Monster(0,V,True,True)
        step=attack_step((a,),(d,),8000,8000,a,d,pendants=((True,True,0),))
        self.assertEqual(step.life,7500)
        self.assertEqual(step.enemy_life,6900)
    def test_megamorph_preserves_other_equips(self):
        v=view(life=4000,opposing_life=8000,original_attacks=((MAHA,1550),),
               own=(Monster(0,Card(MAHA,3050,1400,4),True,True),))
        state=initial(v)
        changed=equip_transition(state,MEGA,v.own[0])
        self.assertEqual(changed.own[0].card.attack,5100)
    def test_direct_lethal_needs_two_equips(self):
        weak=Card(66602787,600,1500,3)
        v=view(hand=(S,S),own=(Monster(0,weak,True,True),),
               battle_available=True,opposing_life=1500)
        self.assertGreater(combo_preferences(v,v.own[0],S.code),1000)
    def test_opening_maha_is_equipped(self):
        v=view(hand=(S,),own=(Monster(0,M,True,True),))
        self.assertGreater(combo_preferences(v,v.own[0],S.code),0)
    def test_normal_vorse_with_stimpack(self):
        stim=Card(83225447,0,0,0)
        threat=Card(28279543,2000,1500,5)
        v=view(hand=(V,stim),opposing=(Monster(0,threat,True,True),),
               life=1550,normal_available=True,battle_available=True)
        result=[ScoredChoice(Choice(0,"normal_summon",V),{"base":52}),
                ScoredChoice(Choice(1,"set_monster",V),{"base":107})]
        equip_development(v,result)
        self.assertGreater(result[0].score,result[1].score)
    def test_opening_maha_without_equips_prefers_alternative(self):
        v=view(hand=(M,V),normal_available=True)
        result=[ScoredChoice(Choice(0,"normal_summon",M),{"base":230}),
                ScoredChoice(Choice(1,"normal_summon",V),{"base":220})]
        equip_development(v,result,"kaiba_equip")
        self.assertLess(result[0].score,result[1].score)
    def test_borrowed_facedown_material_before_battle(self):
        from ai.decks.yugi_set1 import summon_policy
        sword=Card(50005633,2000,1600,6)
        bug=Card(54652250,450,600,2)
        v=view(own=(Monster(0,M,True,True),Monster(1,bug,False,False)),
               hand=(sword,),stolen_slots=(1,),normal_available=True,battle_available=True)
        choices=(Choice(0,"normal_summon",sword),Choice(1,"battle_phase"))
        intents={}
        self.assertGreater(summon_policy(choices[0],v,choices,{}, {1:124},intents),124)
        self.assertEqual(intents[0]["slots"],(1,))

    def test_borrowed_stronger_attacker_used_before_tribute(self):
        from ai.decks.yugi_set1 import summon_policy
        sword=Card(50005633,2000,1600,6)
        v=view(own=(Monster(0,M,True,True),Monster(1,B,True,True)),
               hand=(sword,),stolen_slots=(1,),normal_available=True,battle_available=True)
        choices=(Choice(0,"normal_summon",sword),Choice(1,"battle_phase"))
        self.assertLess(summon_policy(choices[0],v,choices,{}, {1:124},{}),0)

    def test_combo_activation(self):
        v=view(hand=(S,S),own=(Monster(0,M,True,True),),opposing=(Monster(0,B,True,True),))
        self.assertGreater(combo_preferences(v,v.own[0],S.code),0)

if __name__=="__main__":unittest.main()

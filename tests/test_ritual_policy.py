import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.predictive import initial, transitions, action_intent, intent_matches
from ai.ritual_policy import (RELINQUISHED, RITUAL, SENJU, SONIC_BIRD, GERM,
    apply_ritual_preferences, prefer_attack, search_completion_bonus, view_material_cost)
from ai.kaiba_destiny import BOARD, MESSAGES, FAKE_TRAP, shared_destiny_preferences
from ai.early_rules import material_cost

R=Card(RELINQUISHED,0,0,1)
SPELL=Card(RITUAL,0,0,0)
WEAK=Card(66602787,600,1500,3)
G=Card(GERM,1000,100,2)
BIRD=Card(SONIC_BIRD,1400,1000)
S=Card(SENJU,1400,1000)
BIG=Monster(1,Card(89631139,3000,2500,8),True,True)
SMALL=Monster(0,Card(123,1500,1700),True,True)
HIDDEN=Monster(2,None,False,False)

def view(**kw):
    return replace(Observation((),(HIDDEN,),(R,SPELL,WEAK,G),0,8000,8000,4,
        card_types=((RELINQUISHED,0xa1),(RITUAL,0x82),(WEAK.code,0x11),(GERM,0x21)),
        own_deck_counts=((GERM,1),(RELINQUISHED,1),(RITUAL,1))),**kw)

class RitualPolicy(unittest.TestCase):
    def test_lp_threshold_and_face_up_targets(self):
        self.assertFalse(prefer_attack(2499,(HIDDEN,)))
        self.assertTrue(prefer_attack(2500,(HIDDEN,)))
        self.assertTrue(prefer_attack(100,(BIG,HIDDEN)))
        self.assertFalse(prefer_attack(100,(replace(BIG,effect_target_restricted=True),HIDDEN)))
    def test_planner_defense_is_face_up_and_intent_matches(self):
        v=view(life=2000)
        root=initial(v)
        child=next(x for k,x in transitions(root,dict(v.card_types)) if k==("activate",RITUAL))
        self.assertTrue(child.own[0].face_up)
        self.assertFalse(child.own[0].in_attack)
        intent=action_intent(root,child,("activate",RITUAL))
        self.assertTrue(intent_matches(Choice(0,"summon_defense",R),intent))
        self.assertFalse(intent_matches(Choice(1,"summon_attack",R),intent))
    def test_native_position_overrides_stale_intent(self):
        v=view(life=2000,effect_code=RITUAL)
        choices=[ScoredChoice(Choice(0,"summon_attack",R),{"continue_predicted_plan":1000000}),
                 ScoredChoice(Choice(1,"summon_defense",R),{"base":0})]
        self.assertEqual(max(apply_ritual_preferences(v,choices),key=lambda x:x.score).choice.action,"summon_defense")
    def test_plan_and_native_prefer_strongest_public_absorption(self):
        v=view(own=(Monster(0,R,True,True),),opposing=(SMALL,BIG,HIDDEN),effect_code=RELINQUISHED)
        children=[x for k,x in transitions(initial(v),dict(v.card_types)) if k==("activate",RELINQUISHED)]
        self.assertTrue(children)
        self.assertTrue(all(x.last_absorb==(0,1) for x in children))
        choices=[ScoredChoice(Choice(i,"effect_target",m.card,slot=m.slot,opposing_target=True,target_zone=4),
                              {"continue_predicted_plan":1000000 if i==0 else 0})
                 for i,m in enumerate(v.opposing)]
        self.assertEqual(max(apply_ritual_preferences(v,choices),key=lambda x:x.score).choice.slot,1)
    def test_search_only_missing_pair(self):
        v=view(hand=(S,BIRD,SPELL,WEAK))
        self.assertGreater(search_completion_bonus(SENJU,v),search_completion_bonus(SONIC_BIRD,v))
        w=replace(v,hand=(S,BIRD,R,WEAK))
        self.assertGreater(search_completion_bonus(SONIC_BIRD,w),search_completion_bonus(SENJU,w))
        self.assertEqual(search_completion_bonus(SENJU,replace(v,own_deck_counts=())),0)
    def test_protect_live_germ_and_equipped_ritual(self):
        v=view()
        self.assertGreater(view_material_cost(v,G,2,3),view_material_cost(v,WEAK,2,2))
        plain=Monster(0,R,True,True)
        equipped=replace(plain,absorbed_card=BIG.card.code,card=replace(R,attack=3000,defense=2500))
        self.assertGreater(material_cost(equipped,v),material_cost(plain,v))
    def test_no_fake_trap_when_destiny_combo_available(self):
        fake=Card(FAKE_TRAP,0,0,0)
        v=view(hand=(fake,),own_deck_counts=((BOARD,1),*((c,1) for c in MESSAGES)))
        items=[ScoredChoice(Choice(0,"set_spell_trap",fake),{"base":75})]
        shared_destiny_preferences(v,items,profile="kaiba_j")
        self.assertLess(items[0].score,0)
        items=[ScoredChoice(Choice(0,"set_spell_trap",fake),{"base":75})]
        shared_destiny_preferences(replace(v,own_deck_counts=()),items,profile="kaiba_j")
        self.assertGreater(items[0].score,0)

class RelinquishedCombat(unittest.TestCase):
    def situation(self,**kw):
        dark=Monster(1,Card(46986414,2500,2100,7),True,True)
        source=Monster(0,replace(R,attack=1500,defense=1700),True,True,absorbed_card=123)
        return replace(view(own=(source,),opposing=(dark,),life=4000,battle_available=True,
                            normal_available=True,own_backrow=(123,),equip_links=((False,False,0,123),)),**kw)
    def test_crash_and_mp2_followup(self):
        from ai.ritual_policy import relinquished_crashes, apply_relinquished_combat
        v=self.situation()
        self.assertEqual(relinquished_crashes(v)[0][1:],(0,1))
        choices=[ScoredChoice(Choice(0,"battle_phase"),{"base":-10}),
                 ScoredChoice(Choice(1,"end_phase"),{"base":0})]
        self.assertEqual(max(apply_relinquished_combat(v,choices),key=lambda x:x.score).choice.action,"battle_phase")
        v=replace(v,battle_available=False,battle_active=True,battle_ready_slots=(0,))
        choices=[ScoredChoice(Choice(0,"attack",v.own[0].card,slot=0),{"base":-20}),
                 ScoredChoice(Choice(1,"main_phase_2"),{"base":0})]
        self.assertEqual(max(apply_relinquished_combat(v,choices),key=lambda x:x.score).choice.action,"attack")
        after=replace(v,battle_active=False,main_phase_2=True,life=3000,
                      own=(replace(v.own[0],card=R,absorbed_card=-1),),own_backrow=(),equip_links=())
        choices=[ScoredChoice(Choice(0,"activate",R,origin_slot=0,origin_zone=4),{"base":-20}),
                 ScoredChoice(Choice(1,"end_phase"),{"base":0})]
        self.assertEqual(max(apply_relinquished_combat(after,choices),key=lambda x:x.score).choice.action,"activate")
    def test_crash_rejects_lethal_defense_used_and_locked(self):
        from ai.ritual_policy import relinquished_crashes
        v=self.situation()
        self.assertFalse(relinquished_crashes(replace(v,life=1000)))
        self.assertTrue(relinquished_crashes(replace(v,life=1001)))
        self.assertFalse(relinquished_crashes(replace(v,opposing=(replace(v.opposing[0],in_attack=False),))))
        self.assertFalse(relinquished_crashes(replace(v,relinquished_used_slots=(0,))))
        self.assertFalse(relinquished_crashes(replace(v,attack_declarations_blocked=True)))
    def test_no_crash_if_normal_attacker_can_clear(self):
        from ai.ritual_policy import relinquished_crashes
        v=self.situation()
        rel=replace(v.own[0],card=R,absorbed_card=123)
        sonic=Monster(1,Card(SONIC_BIRD,1400,1000),True,True)
        baby=Monster(2,Card(88819587,1200,700),True,True)
        enemy=Monster(0,baby.card,True,True)
        v=replace(v,own=(rel,sonic,baby),opposing=(enemy,),life=5000,opposing_life=8000)
        self.assertFalse(relinquished_crashes(v))
        # The reflection is still a win if the opposing LP are low enough.
        self.assertTrue(relinquished_crashes(replace(v,opposing_life=1000)))
        self.assertTrue(relinquished_crashes(replace(v,battle_available=False,battle_active=True,battle_ready_slots=(0,))))
    def test_absorption_attack_strictly_dominates_defense(self):
        from ai.ritual_policy import absorption_rank
        a=Monster(0,Card(1,1400,1000),True,True)
        b=Monster(1,Card(2,1300,3000),True,False)
        self.assertGreater(absorption_rank(a),absorption_rank(b))
    def test_tribute_only_when_unaffordable_and_stronger(self):
        from ai.ritual_policy import relinquished_tribute_allowed, apply_relinquished_combat
        v=self.situation()
        source=v.own[0]
        invitation=Card(52675689,1500,1800,5)
        blue=Card(89631139,3000,2500,8)
        gadget=Card(86281779,1800,2000,6)
        self.assertFalse(relinquished_tribute_allowed(source,blue,v.opposing,4000))
        self.assertTrue(relinquished_tribute_allowed(source,blue,v.opposing,1000))
        for boss in (invitation,gadget):
            self.assertFalse(relinquished_tribute_allowed(source,boss,v.opposing,1000))
        self.assertFalse(relinquished_tribute_allowed(source,blue,(),1000))
        choices=[ScoredChoice(Choice(0,"normal_summon",gadget),{"continue_predicted_plan":1000000}),
                 ScoredChoice(Choice(1,"end_phase"),{"base":0})]
        self.assertLess(apply_relinquished_combat(v,choices)[0].score,0)

if __name__=="__main__":
    unittest.main()

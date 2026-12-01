"""Regression scenarios for the public-information forward planner."""
import unittest
from dataclasses import replace

from ai.observation import Card, Choice, Monster, Observation
from ai.predictive import plan, initial, equip_transition, battle_rollout, ready_slots, battle_choice_values
from ai.decks.early_era import score_choices

MEGAMORPH = Card(22046459, 0, 0, 0)
WALL = Card(58528964, 500, 2000)
ENEMY = Card(75953262, 1700, 1600)
ATTACKER = Card(123, 1400, 900)
WEAK = Card(124, 600, 800)
PROFILE = "kaiba_blueeyes"

def board(card, slot=0, attack=True):
    return Monster(slot, card, True, attack)

def position(own, hand=(MEGAMORPH,), normal=False):
    return Observation(
        own, (board(ENEMY),), hand, 3, 8000, 6000, 4,
        normal_available=normal, battle_available=True,
        card_types=((MEGAMORPH.code, 0x40002), (WALL.code, 0x11),
                    (ENEMY.code, 0x11), (ATTACKER.code, 0x11), (WEAK.code, 0x11)),
        original_attacks=((ENEMY.code, 1700),),
    )

ACTIVATE = Choice(0, "activate", MEGAMORPH)
END = Choice(1, "end_phase")
KEY = ("activate", MEGAMORPH.code)

class PredictiveTests(unittest.TestCase):
    def test_save_equip_when_already_safe(self):
        view = position((board(WALL, attack=False),))
        self.assertLess(plan(view, (ACTIVATE, END), PROFILE)[KEY], 0)
        self.assertEqual(max(score_choices(view, (ACTIVATE, END), PROFILE, planning=True),
                             key=lambda item: item.score).choice, END)

    def test_use_equip_when_it_enables_profitable_battle(self):
        view = position((board(WALL, attack=False), board(ATTACKER, 1)))
        self.assertGreater(plan(view, (ACTIVATE, END), PROFILE)[KEY], 0)
        self.assertEqual(max(score_choices(view, (ACTIVATE, END), PROFILE, planning=True),
                             key=lambda item: item.score).choice, ACTIVATE)

    def test_unrelated_summon_does_not_justify_equip(self):
        view = position((board(WALL, attack=False),), (MEGAMORPH, WEAK), True)
        choices = (ACTIVATE, END, Choice(2, "normal_summon", WEAK), Choice(3, "set_monster", WEAK))
        self.assertLess(plan(view, choices, PROFILE)[KEY], 0)

    def test_equip_can_enable_followup_summon(self):
        view = position((board(WALL, attack=False),), (MEGAMORPH, ATTACKER), True)
        choices = (ACTIVATE, END, Choice(2, "normal_summon", ATTACKER), Choice(3, "set_monster", ATTACKER))
        self.assertGreater(plan(view, choices, PROFILE)[KEY], 0)

    def test_megamorph_uses_original_attack(self):
        view = position((board(WALL, attack=False),))
        modified = replace(view.opposing[0], card=replace(ENEMY, attack=1900))
        state = initial(replace(view, opposing=(modified,)))
        result = equip_transition(state, MEGAMORPH.code, modified, True)
        self.assertEqual(result.opp[0].card.attack, 1050)

    def test_hidden_identity_is_not_needed(self):
        view = replace(position((board(WALL, attack=False),)),
                       opposing=(Monster(0, None, False, False),))
        self.assertLess(plan(view, (ACTIVATE, END), PROFILE)[KEY], 0)

class BattlePlanningTests(unittest.TestCase):
    def setUp(self):
        self.boss=Card(89631139,3000,2500,8)
        self.thunder=Card(31786629,1600,1500,5)
        self.poly=Card(24094653,0,0,0)
        self.fusion=Card(54752875,2800,2100,7)
        self.small=Card(24611934,1600,1200,4)
        self.view=Observation((board(self.boss),),(board(self.boss),),
            (self.thunder,self.thunder,self.poly,self.small),3,4000,4200,16,
            normal_available=True,battle_available=True,extra_cards=(self.fusion,),
            card_types=((self.boss.code,17),(self.thunder.code,33),(self.poly.code,2),
                        (self.fusion.code,65),(self.small.code,17)))

    def test_equal_trade_opens_lethal(self):
        own=(board(self.boss),board(self.fusion,1),board(self.small,2))
        result=battle_rollout(own,self.view.opposing,4000,4200,ready_slots(own))
        self.assertLessEqual(result.enemy_life,0)
        self.assertEqual(result.moves[0],(0,0))
        self.assertNotIn(own[0],result.own)

    def test_no_pointless_equal_trade(self):
        result=battle_rollout(self.view.own,self.view.opposing,4000,4200,(0,))
        self.assertEqual(result.moves,())

    def test_fusion_and_normal_summon_plan(self):
        choices=(Choice(0,"activate",self.poly),Choice(1,"normal_summon",self.small),
                 Choice(2,"battle_phase"),END)
        predicted=plan(self.view,choices,"kaiba_fusion")
        self.assertGreater(predicted[("activate",self.poly.code)],0)
        self.assertGreater(predicted[("normal_summon",self.small.code)],0)

    def test_battle_actions_follow_lethal(self):
        own=(board(self.boss),board(self.fusion,1),board(self.small,2))
        view=replace(self.view,own=own,battle_ready_slots=(0,1,2))
        choices=tuple(Choice(i,"attack",m.card,slot=m.slot) for i,m in enumerate(own))
        scores=battle_choice_values(view,choices)
        self.assertGreater(scores[0],max(scores[1],scores[2]))
        ranked=score_choices(view,choices+(END,),"kaiba_fusion")
        self.assertEqual(max(ranked,key=lambda x:x.score).choice,choices[0])

    def test_spent_attacker_cannot_attack_again(self):
        own=(board(self.fusion,1),board(self.small,2))
        view=replace(self.view,own=own,opposing=(),battle_ready_slots=(2,))
        choice=Choice(0,"attack",self.small,slot=2,direct=True)
        scores=battle_choice_values(view,(choice,END))
        self.assertLess(scores[0],500)

    def test_protected_equal_target_is_not_removed(self):
        target=replace(board(self.boss),protected_against=(0,),capabilities_known=True)
        result=battle_rollout((board(self.boss),board(self.fusion,1)),(target,),4000,4200,(0,1))
        self.assertEqual(result.moves,())

    def test_empty_field_defensive_fallback(self):
        view=replace(self.view,own=(),life=400,hand=(self.small,),
                     opposing=(board(self.boss),board(self.boss,1)))
        choice=Choice(0,"set_monster",self.small)
        ranked=score_choices(view,(choice,END),"kaiba_fusion",planning=True)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice,choice)


class PlanHierarchyTests(unittest.TestCase):
    def test_skill_drain_considers_future_monsters_in_hand(self):
        from ai.floodgates import SKILL_DRAIN,SPELL_CANCELLER,floodgate_activation_value,hand_monster_effect_delta
        drain=Card(SKILL_DRAIN,0,0,0)
        canceller=Card(SPELL_CANCELLER,1800,1600,5)
        lamp=Card(54912977,900,1400,3)
        bug=Card(54652250,450,600,2)
        v=replace(position((board(Card(14898066,1900,1200)),),hand=(canceller,canceller,bug,WALL),normal=True),
                  life=3600,opposing_life=4500,opposing=(board(lamp),),
                  own_backrow=(SKILL_DRAIN,14315573,58921041),battle_available=False,
                  card_types=((SKILL_DRAIN,0x20004),(SPELL_CANCELLER,33),(lamp.code,33),(bug.code,0x200021),(WALL.code,17)))
        self.assertGreater(hand_monster_effect_delta(v),30)
        self.assertLess(floodgate_activation_value(SKILL_DRAIN,v),floodgate_activation_value(SKILL_DRAIN,replace(v,hand=())))
        chain=Choice(0,"chain",drain,origin_zone=8,origin_slot=0)
        passing=Choice(1,"pass_chain")
        self.assertEqual(max(score_choices(v,(chain,passing),PROFILE),key=lambda x:x.score).choice,passing)

    def test_future_monster_options_do_not_penalize_normal_or_offfield_effects(self):
        from ai.floodgates import future_monster_options,SPELL_CANCELLER
        germ=Card(95178994,1000,100,2)
        canceller=Card(SPELL_CANCELLER,1800,1600,5)
        types={WALL.code:17,germ.code:33,canceller.code:33}
        self.assertEqual(future_monster_options((WALL,germ),types,2,True),0)
        one=future_monster_options((canceller,),types,2,True)
        two=future_monster_options((canceller,canceller),types,2,True)
        self.assertGreater(two,one)
        self.assertLess(two,2*one)
        self.assertLess(future_monster_options((canceller,),types,0,False),one)

    def test_costly_floodgates_have_nontrivial_activation_margin(self):
        from ai.floodgates import SKILL_DRAIN,IMPERIAL_ORDER,ANTI_SPELL,FLOODGATE_COMMIT_MARGIN
        self.assertGreaterEqual(FLOODGATE_COMMIT_MARGIN[SKILL_DRAIN],10)
        self.assertGreater(FLOODGATE_COMMIT_MARGIN[IMPERIAL_ORDER],0)
        self.assertNotIn(ANTI_SPELL,FLOODGATE_COMMIT_MARGIN)


    def test_removing_skill_drain_restores_spell_canceller(self):
        from ai.floodgates import SKILL_DRAIN,SPELL_CANCELLER,gate_removal_projection,gate_removal_value
        from ai.predictive import transitions,state_restrictions
        mst=Card(5318639,0,0,0)
        raigeki=Card(12580477,0,0,0)
        canceller=replace(board(Card(SPELL_CANCELLER,1800,1600,5)),disabled=True)
        v=replace(position((canceller,),hand=(mst,raigeki)),own_backrow=(SKILL_DRAIN,),
                  own_face_up_backrow=(SKILL_DRAIN,),opposing_backrow=(),
                  card_types=((mst.code,0x10002),(raigeki.code,2),(SPELL_CANCELLER,33),(SKILL_DRAIN,0x20004)))
        self.assertTrue(gate_removal_projection(v,SKILL_DRAIN,False).spell_prohibited)
        self.assertLess(gate_removal_value(SKILL_DRAIN,v,mst.code,False),0)
        activation=Choice(0,"activate",mst,origin_zone=2)
        ranked=score_choices(v,(activation,END),PROFILE,planning=True)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice,END)
        root=initial(v)
        child=next(c for key,c in transitions(root,dict(v.card_types)) if key==("activate",mst.code))
        self.assertTrue(state_restrictions(child).spell_prohibited)
        self.assertFalse(any(key==("activate",raigeki.code) for key,_ in transitions(child,dict(v.card_types))))

    def test_removing_decree_restores_order(self):
        from ai.floodgates import ROYAL_DECREE,IMPERIAL_ORDER,gate_removal_projection,gate_removal_value
        mst=Card(5318639,0,0,0)
        reborn=Card(83764718,0,0,0)
        v=replace(position((),hand=(mst,reborn)),own_backrow=(ROYAL_DECREE,44095762),
                  own_face_up_backrow=(ROYAL_DECREE,),opposing_backrow=(IMPERIAL_ORDER,),
                  card_types=((mst.code,0x10002),(reborn.code,2),(ROYAL_DECREE,0x20004),(IMPERIAL_ORDER,0x20004),(44095762,4)))
        self.assertTrue(gate_removal_projection(v,ROYAL_DECREE,False).spell_negated)
        self.assertLess(gate_removal_value(ROYAL_DECREE,v,mst.code,False),0)

    def test_snatch_steal_over_marginal_own_decree_removal(self):
        from ai.floodgates import ROYAL_DECREE
        decree=Card(ROYAL_DECREE,0,0,0)
        snatch=Card(45986603,0,0,0)
        v=replace(position((),hand=()),effect_code=5318639,own_backrow=(ROYAL_DECREE,44095762),
                  own_face_up_backrow=(ROYAL_DECREE,),opposing_backrow=(snatch.code,None,None),
                  card_types=((ROYAL_DECREE,0x20004),(44095762,4),(snatch.code,0x40002)),
                  equip_links=((True,True,0,snatch.code),))
        a=Choice(0,"effect_target",decree,slot=0,target_zone=8)
        b=Choice(1,"effect_target",snatch,slot=0,target_zone=8,opposing_target=True)
        self.assertEqual(max(score_choices(v,(a,b),PROFILE),key=lambda x:x.score).choice,b)

    def test_storm_relocks_spells_after_skill_drain(self):
        from ai.floodgates import SKILL_DRAIN,SPELL_CANCELLER,sweep_relocks_spells
        from ai.predictive import transitions,state_restrictions
        storm=Card(19613556,0,0,0)
        raigeki=Card(12580477,0,0,0)
        canceller=replace(board(Card(SPELL_CANCELLER,1800,1600,5)),disabled=True)
        v=replace(position((canceller,),hand=(storm,raigeki)),own_backrow=(SKILL_DRAIN,),
                  own_face_up_backrow=(SKILL_DRAIN,),opposing_backrow=(None,None,None),
                  card_types=((storm.code,2),(raigeki.code,2),(SPELL_CANCELLER,33),(SKILL_DRAIN,0x20004)))
        self.assertTrue(sweep_relocks_spells(storm.code,v))
        child=next(c for key,c in transitions(initial(v),dict(v.card_types)) if key==("activate",storm.code))
        self.assertTrue(state_restrictions(child).spell_prohibited)
        self.assertFalse(any(key==("activate",raigeki.code) for key,_ in transitions(child,dict(v.card_types))))

    def test_duplicate_skill_drain_does_not_restore_canceller(self):
        from ai.floodgates import SKILL_DRAIN,SPELL_CANCELLER,gate_removal_projection
        canceller=replace(board(Card(SPELL_CANCELLER,1800,1600,5)),disabled=True)
        v=replace(position((canceller,),hand=()),own_backrow=(SKILL_DRAIN,),
                  own_face_up_backrow=(SKILL_DRAIN,),opposing_backrow=(SKILL_DRAIN,))
        after=gate_removal_projection(v,SKILL_DRAIN,False)
        self.assertTrue(after.monster_negated)
        self.assertFalse(after.spell_prohibited)


    def test_destroying_one_shot_spell_does_not_negate(self):
        from ai.backrow_removal import removal_activation_value
        dust=Card(60082869,0,0,0)
        mst=Card(5318639,0,0,0)
        pot=Card(55144522,0,0,0)
        v=replace(position((),hand=()),opposing=(),opposing_backrow=(pot.code,),
                  own_backrow=(dust.code,),card_types=((dust.code,4),(mst.code,0x10002),(pot.code,2)),
                  chain_code=pot.code,chain_origin_zone=8,chain_is_own=False,
                  backrow_slots=((False,0,dust.code,False),(True,0,pot.code,True)),
                  chain_sources=((True,8,0,pot.code),))
        passing=Choice(1,"pass_chain")
        chain=Choice(0,"chain",dust,origin_zone=8,origin_slot=0)
        self.assertLess(removal_activation_value(chain,v),0)
        self.assertEqual(max(score_choices(v,(chain,passing),PROFILE),key=lambda x:x.score).choice,passing)
        # Another copy, still set, is a real target.
        v=replace(v,opposing_backrow=(pot.code,None),
                  backrow_slots=v.backrow_slots+((True,1,None,False),))
        self.assertGreater(removal_activation_value(chain,v),0)
        a=Choice(0,"effect_target",pot,slot=0,opposing_target=True,target_zone=8)
        b=Choice(1,"effect_target",None,slot=1,opposing_target=True,target_zone=8)
        self.assertEqual(max(score_choices(replace(v,effect_code=dust.code),(a,b),PROFILE),key=lambda x:x.score).choice,b)

    def test_continuous_and_equip_chain_targets_remain_useful(self):
        from ai.backrow_removal import removal_activation_value
        mst=Card(5318639,0,0,0)
        for code,typ in ((45986603,0x40002),(61740673,0x20004),(72302403,2),(12345,0x80002)):
            v=replace(position((),hand=(mst,)),opposing_backrow=(code,),
                      card_types=((mst.code,0x10002),(code,typ)),
                      chain_sources=((True,8,0,code),),backrow_slots=((True,0,code,True),))
            self.assertGreater(removal_activation_value(Choice(0,"chain",mst,origin_zone=2),v),0)

    def test_mass_wipe_ignores_spent_chain_cards(self):
        from ai.mass_removal import mass_removal_priority
        v=replace(position((),hand=()),opposing_backrow=(55144522,5318639),
                  chain_sources=((True,8,0,55144522),(True,8,1,5318639)),
                  backrow_slots=((True,0,55144522,True),(True,1,5318639,True)),
                  card_types=((55144522,2),(5318639,0x10002)))
        storm=Choice(0,"activate",Card(19613556,0,0,0))
        self.assertIsNone(mass_removal_priority(storm,v))

    def test_skill_drain_preserves_spell_canceller_against_senju(self):
        from ai.floodgates import SKILL_DRAIN,SPELL_CANCELLER,floodgate_activation_value
        canceller=Card(SPELL_CANCELLER,1800,1600,5)
        senju=Card(23401839,1400,1000)
        drain=Card(SKILL_DRAIN,0,0,0)
        v=replace(position((board(canceller),board(ATTACKER,1)),hand=()),life=8000,opposing_life=1200,
                  opposing=(board(senju),),own_backrow=(SKILL_DRAIN,),chain_code=senju.code,chain_origin_zone=4,
                  card_types=((canceller.code,33),(senju.code,33),(drain.code,0x20004)))
        self.assertLess(floodgate_activation_value(SKILL_DRAIN,v),0)
        chain=Choice(0,"chain",drain,origin_zone=8,origin_slot=0)
        passing=Choice(1,"pass_chain")
        self.assertEqual(max(score_choices(v,(chain,passing),PROFILE),key=lambda x:x.score).choice,passing)

    def test_skill_drain_can_stop_relinquished(self):
        from ai.floodgates import SKILL_DRAIN,floodgate_activation_value
        ritual=Card(64631466,0,0,1)
        v=replace(position((board(ATTACKER),),hand=()),opposing=(board(ritual),),
                  own_backrow=(SKILL_DRAIN,),chain_code=ritual.code,chain_origin_zone=4,
                  card_types=((ritual.code,0xa1),(SKILL_DRAIN,0x20004),(ATTACKER.code,17)))
        self.assertGreater(floodgate_activation_value(SKILL_DRAIN,v),0)

    def test_decree_does_not_disable_own_mirror_force_for_unrelated_search(self):
        from ai.floodgates import ROYAL_DECREE,floodgate_activation_value
        witch=Card(78010363,1100,1200)
        v=replace(position((),hand=()),opposing=(board(witch),),own_backrow=(ROYAL_DECREE,44095762),
                  opposing_backrow=(58921041,None,None),chain_code=witch.code,chain_origin_zone=16,
                  card_types=((ROYAL_DECREE,0x20004),(44095762,4),(58921041,0x20004),(witch.code,33)))
        self.assertLess(floodgate_activation_value(ROYAL_DECREE,v),0)


    def test_compositional_ratings_and_duo_context(self):
        from ai.card_strength import base_strength, hand_removal_score, strength_components
        duo=Card(44763025,0,0,0)
        others=(Card(45986603,0,0,0),Card(70828912,0,0,0),Card(19613556,0,0,0))
        self.assertEqual(hand_removal_score(duo,(duo,),{},0),0)
        self.assertEqual(hand_removal_score(duo,(duo,),{},1),35)
        for card in others:
            self.assertGreater(base_strength(card,{}),hand_removal_score(duo,(duo,card),{},5))
        fiend=Card(66362965,2200,1200,6)
        normal=Card(12345678,2200,1200,6)
        self.assertGreater(base_strength(fiend,{}),base_strength(normal,{}))
        self.assertIn("summon_self",strength_components(fiend,{}))
        self.assertGreater(base_strength(Card(51452091,0,0,0),{}),24)

    def test_imperial_order_veto_even_lethal_and_mass_priority(self):
        from ai.floodgates import IMPERIAL_ORDER
        from ai.predictive import transitions
        raigeki=Card(12580477,0,0,0)
        view=replace(position((board(Card(99,3000,2000)),),hand=(raigeki,)),
                     opposing=(board(ENEMY),board(WEAK,1)),opposing_life=2000,
                     opposing_backrow=(IMPERIAL_ORDER,),card_types=((raigeki.code,2),))
        clear=Choice(0,"activate",raigeki,origin_zone=2)
        options=(clear,END,Choice(2,"battle_phase"))
        self.assertFalse(any(key==("activate",raigeki.code) for key,_ in transitions(initial(view),dict(view.card_types))))
        ranked=score_choices(view,options,PROFILE,planning=True)
        self.assertNotEqual(max(ranked,key=lambda x:x.score).choice,clear)
        self.assertIn("spell_effect_negated",next(x.contributions for x in ranked if x.choice==clear))
        own_order=replace(view,opposing_backrow=(),own_face_up_backrow=(IMPERIAL_ORDER,),own_backrow=(IMPERIAL_ORDER,))
        self.assertNotEqual(max(score_choices(own_order,options,PROFILE,planning=True),key=lambda x:x.score).choice,clear)

    def test_decree_negates_order_and_anti_spell(self):
        from ai.floodgates import IMPERIAL_ORDER, ROYAL_DECREE, ANTI_SPELL, from_view, card_activation_state
        pot=Card(55144522,0,0,0)
        view=replace(position((),hand=(pot,)),opposing_backrow=(IMPERIAL_ORDER,ANTI_SPELL,ROYAL_DECREE),
                     card_types=((pot.code,2),))
        limits=from_view(view)
        self.assertTrue(limits.trap_negated)
        self.assertFalse(limits.spell_negated)
        self.assertFalse(limits.spell_delayed)
        self.assertIsNone(card_activation_state(Choice(0,"activate",pot,origin_zone=2),view))
        suppressed=replace(view,opposing_backrow=(IMPERIAL_ORDER,ROYAL_DECREE),disabled_floodgates=(ROYAL_DECREE,))
        self.assertTrue(from_view(suppressed).spell_negated)

    def test_jinzo_and_spell_canceller_prohibitions(self):
        from ai.floodgates import JINZO,SPELL_CANCELLER,card_activation_state
        trap=Card(44095762,0,0,0)
        spell=Card(12580477,0,0,0)
        view=replace(position((),hand=(spell,)),opposing=(board(Card(JINZO,2400,1500,6)),board(Card(SPELL_CANCELLER,1800,1600,5),1)),
                     card_types=((spell.code,2),(trap.code,4)))
        self.assertEqual(card_activation_state(Choice(0,"activate",spell,origin_zone=2),view),"spell_activation_prohibited")
        self.assertEqual(card_activation_state(Choice(1,"chain",trap,origin_zone=8),view),"trap_activation_prohibited")
        self.assertIsNone(card_activation_state(Choice(1,"chain",trap,origin_zone=16),view))

    def test_anti_spell_sets_then_activates_on_later_turn(self):
        from ai.floodgates import ANTI_SPELL,card_activation_state
        from ai.predictive import transitions
        pot=Card(55144522,0,0,0)
        view=replace(position((),hand=(pot,)),opposing=(),opposing_backrow=(ANTI_SPELL,),
                     card_types=((pot.code,2),),battle_available=False)
        setting=Choice(0,"set_spell_trap",pot,origin_zone=2)
        activation=Choice(2,"activate",pot,origin_zone=2)
        self.assertEqual(card_activation_state(activation,view),"spell_activation_delayed")
        self.assertEqual(max(score_choices(view,(setting,activation,END),PROFILE,planning=True),key=lambda x:x.score).choice,setting)
        child=next(state for key,state in transitions(initial(view),dict(view.card_types)) if key==("set_spell_trap",pot.code))
        self.assertFalse(any(key==("activate",pot.code) for key,_ in transitions(child,dict(view.card_types))))
        later=replace(view,hand=(),own_backrow=(pot.code,),set_spell_codes=(pot.code,),ready_set_spells=(pot,),turn=view.turn+2)
        old_set=Choice(0,"activate",pot,origin_zone=8,origin_slot=0)
        self.assertIsNone(card_activation_state(old_set,later))
        child=next(state for key,state in transitions(initial(later),dict(later.card_types)) if key==("activate",pot.code))
        self.assertEqual(child.hand,())
        self.assertEqual(child.back,())
        self.assertEqual(child.unknown_draws,2)
        self.assertEqual(child.grave.count(pot),1)
        full=replace(view,own_backrow=(1,2,3,4))
        self.assertEqual(max(score_choices(full,(setting,END),PROFILE,planning=True),key=lambda x:x.score).choice,END)

    def test_summoned_jinzo_does_not_override_active_skill_drain(self):
        from ai.floodgates import JINZO,SKILL_DRAIN
        from ai.predictive import summon,state_restrictions
        jinzo=Card(JINZO,2400,1500,6)
        root=initial(replace(position((),hand=()),opposing_backrow=(SKILL_DRAIN,),
                             card_types=((JINZO,33),)))
        state=summon(root,jinzo)
        self.assertTrue(state.own[0].disabled)
        self.assertFalse(state_restrictions(state).trap_prohibited)

    def test_anti_spell_does_not_block_faceup_effect_or_pending_gate(self):
        from ai.floodgates import ANTI_SPELL,card_activation_state,from_view
        spell=Card(16762927,0,0,0)
        v=replace(position((),hand=()),opposing_backrow=(ANTI_SPELL,),card_types=((spell.code,2),))
        self.assertIsNone(card_activation_state(Choice(0,"activate",spell,origin_zone=8,origin_slot=0,origin_face_up=True),v))
        self.assertFalse(from_view(replace(v,active_opposing_backrow=())).spell_delayed)

    def test_relinquished_no_absorption_target(self):
        from ai.predictive import transitions
        ritual=Card(64631466,0,0,1)
        spell=Card(41426869,0,0,0)
        v=replace(position((),hand=(ritual,spell,WEAK)),opposing=(),
                  card_types=((ritual.code,161),(spell.code,130),(WEAK.code,17)))
        activation=Choice(0,"activate",spell)
        for opp in ((),(replace(board(ENEMY),effect_target_restricted=True),)):
            view=replace(v,opposing=opp)
            self.assertFalse(any(key==("activate",spell.code) for key,_ in transitions(initial(view),dict(view.card_types))))
            self.assertEqual(max(score_choices(view,(activation,END),PROFILE,planning=True),key=lambda x:x.score).choice,END)

    def test_block_attack_conserve_and_enable_battle(self):
        block=Card(25880422,0,0,0)
        view=replace(position((board(WALL,attack=False),),hand=(block,)),battle_available=False,main_phase_2=True,
                     opposing=(board(Card(101,1300,1550)),),card_types=((block.code,2),))
        choice=Choice(0,"activate",block)
        self.assertEqual(max(score_choices(view,(choice,END),PROFILE,planning=True),key=lambda x:x.score).choice,END)
        good=replace(view,own=(board(Card(102,1700,1200)),),opposing=(board(Card(103,2500,1000,6)),),
                     main_phase_2=False,battle_available=True)
        self.assertEqual(max(score_choices(good,(choice,END),PROFILE,planning=True),key=lambda x:x.score).choice,choice)


    def test_relinquished_ritual_and_absorption(self):
        from ai.predictive import transitions, projected_battle, intent_matches
        ritual=Card(64631466,0,0,1)
        spell=Card(41426869,0,0,0)
        boss=Card(89631139,3000,2500,8)
        v=replace(position((),hand=(ritual,spell,WEAK)),opposing=(board(boss),),
                  life=2000,opposing_life=6000,card_types=((ritual.code,161),(spell.code,130),(WEAK.code,17),(boss.code,17)))
        root=initial(v)
        child=next(child for key,child in transitions(root,dict(v.card_types)) if key==("activate",spell.code))
        self.assertEqual(len(child.hand),0)
        absorbed=next(child for key,child in transitions(child,dict(v.card_types)) if key==("activate",ritual.code))
        self.assertFalse(absorbed.opp)
        self.assertEqual(absorbed.own[0].card.attack,3000)
        self.assertEqual(absorbed.own[0].absorbed_card,boss.code)
        self.assertEqual(projected_battle(absorbed).enemy_life,3000)
        from ai.predictive import action_intent
        intent=action_intent(root,child,("activate",spell.code))
        self.assertTrue(intent_matches(Choice(0,"discard",WEAK,slot=1,target_zone=2),intent))
        activate=Choice(0,"activate",spell)
        scores=score_choices(v,(activate,END),"kaiba_jj",planning=True)
        self.assertEqual(max(scores,key=lambda x:x.score).choice,activate)

    def test_ritual_spends_exactly_one_spell_and_two_ritual_monsters(self):
        from ai.predictive import transitions
        ritual=Card(64631466,0,0,1)
        spell=Card(41426869,0,0,0)
        boss=Card(89631139,3000,2500,8)
        v=replace(position((),hand=(ritual,spell,ritual,spell)),opposing=(board(boss),),
                  card_types=((ritual.code,161),(spell.code,130),(boss.code,17)))
        root=initial(v)
        children=[child for key,child in transitions(root,dict(v.card_types))
                  if key==("activate",spell.code)]
        self.assertTrue(children)
        for child in children:
            self.assertEqual(child.hand,(spell,))
            self.assertEqual(child.grave.count(spell),1)
            self.assertEqual(child.grave.count(ritual),1)
            self.assertEqual(child.own[0].card,ritual)

    def test_relinquished_nonlethal_rescue_from_batch_duel_96(self):
        # Batch 20261201-060813_a2a7f9, duel 96, turn 13, sequence 29.
        ritual=Card(64631466,0,0,1)
        spell=Card(41426869,0,0,0)
        share=Card(56830749,0,0,0)
        mesmeric=Card(48642904,0,0,0)
        boss=Card(89631139,3000,2500,8)
        versago=Card(50259460,1100,900,3)
        v=Observation((),(board(boss,1),board(versago,0)),
                      (ritual,ritual,share,mesmeric,spell),4,800,7600,13,
                      normal_available=True,battle_available=True,deck_count=25,
                      opposing_deck_count=31,own_backrow=(3027001,),
                      card_types=((ritual.code,161),(spell.code,130),(share.code,2),
                                  (mesmeric.code,2),(boss.code,17),(versago.code,33)))
        activate=Choice(0,"activate",spell)
        bp=Choice(2,"battle_phase")
        choices=(activate,bp,END)
        diagnostics={}
        gains=plan(v,choices,"kaiba_jj",diagnostics=diagnostics)
        key=("activate",spell.code)
        self.assertGreater(gains[key],0)
        self.assertIsNotNone(diagnostics[key]["spend_gain"])
        self.assertFalse(gains.outcomes[key]["lethal"])
        self.assertEqual(gains.outcomes[key]["remaining_lp"],5700)
        self.assertEqual(gains.outcomes[key]["own_lp"],800)
        self.assertEqual(max(score_choices(v,choices,"kaiba_jj",planning=True),key=lambda x:x.score).choice,activate)

    def test_relinquished_battle_replacement_and_reflection(self):
        from ai.predictive import attack_step
        ritual=Monster(0,Card(64631466,1500,1000,1),True,True,absorbed_card=WEAK.code)
        boss=board(Card(89631139,3000,2500,8))
        result=attack_step((boss,),(ritual,),8000,8000,boss,ritual)
        self.assertEqual((result.life,result.enemy_life),(6500,6500))
        self.assertEqual(len(result.opp),1)
        self.assertEqual(result.opp[0].absorbed_card,-1)
        self.assertEqual(result.opp[0].card.attack,0)

    def test_relinquished_absorbs_set_for_zero_stats(self):
        from ai.predictive import absorb_monster
        ritual=board(Card(64631466,0,0,1))
        hidden=Monster(0,None,False,False)
        s=initial(replace(position((ritual,)),opposing=(hidden,)))
        result=absorb_monster(s,ritual,hidden)
        self.assertEqual(result.own[0].absorbed_card,0)
        self.assertEqual(result.own[0].card.attack,0)
        self.assertFalse(result.opp)


    def test_hand_removal_strength_and_ritual_redundancy(self):
        from ai.card_strength import hand_removal_score, ritual_search_bonus
        witch=Card(78010363,1100,1200)
        block=Card(25880422,0,0,0)
        ritual=Card(64631466,0,0,1)
        spell=Card(41426869,0,0,0)
        pot=Card(55144522,0,0,0)
        hand=(witch,block,ritual)
        self.assertGreater(hand_removal_score(witch,hand,{}),hand_removal_score(block,hand,{}))
        self.assertLess(hand_removal_score(ritual,hand,{}),hand_removal_score(witch,hand,{}))
        hand=(ritual,spell)
        self.assertEqual(hand_removal_score(ritual,hand,{}),hand_removal_score(spell,hand,{}))
        self.assertGreater(hand_removal_score(ritual,hand+(spell,),{}),hand_removal_score(spell,hand+(spell,),{}))
        self.assertEqual(hand_removal_score(pot,(pot,pot),{}),100)
        self.assertGreater(ritual_search_bonus(ritual,(spell,)),ritual_search_bonus(spell,(spell,)))

    def test_snatch_continuation_accepts_equip_prompt(self):
        from ai.predictive import intent_matches
        self.assertTrue(intent_matches(Choice(0,"equip_target",ENEMY,slot=1,opposing_target=True,target_zone=4),
                        {"role":"control","slot":1,"opposing":True}))

    def test_preparation_does_not_saturate(self):
        from ai.decks.early_era import preparation_priority
        from ai.decks.beatdown import ScoredChoice
        c1=Choice(0,"normal_summon",ATTACKER)
        c2=Choice(1,"normal_summon",WEAK)
        root={"lethal":False,"remaining_lp":8000,"own_lp":8000,"gain":0}
        a={**root,"gain":12,"battle_attacks":((0,None),),"remaining_lp":6000}
        b={**a,"gain":16,"remaining_lp":5000}
        outcomes={("battle_phase",0):root,("normal_summon",ATTACKER.code):a,("normal_summon",WEAK.code):b}
        v=position(())
        self.assertGreater(preparation_priority(ScoredChoice(c2,{"develop":10}),outcomes,{},v,60),
                           preparation_priority(ScoredChoice(c1,{"develop":10}),outcomes,{},v,60))


    def test_prepare_judge_man_before_battle(self):
        ox=Card(5053103,3400,1000,4)
        dragon=Card(87564352,1500,800,4)
        rat=Card(549481,500,2000,4)
        judge=Card(30113682,2200,1500,6)
        v=replace(position((board(ox),Monster(1,dragon,False,False)),hand=(judge,),normal=True),
                  opposing=(board(rat,attack=False),),life=5550,opposing_life=6450,
                  card_types=tuple((c.code,17) for c in (ox,dragon,rat,judge)))
        summon=Choice(0,"normal_summon",judge)
        bp=Choice(2,"battle_phase")
        flip=Choice(3,"reposition",dragon,slot=1)
        ranked=score_choices(v,(summon,bp,flip,END),PROFILE,planning=True)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice,summon)

    def test_control_tribute_setup_before_battle(self):
        neo=Card(50930991,1700,1000,4)
        skull=Card(70781052,2500,1200,6)
        mammoth=Card(40374923,1200,800,3)
        control=Card(4031928,0,0,0)
        v=replace(position((board(neo),),hand=(skull,control),normal=True),
                  opposing=(board(mammoth),),life=4700,opposing_life=7800,
                  card_types=((neo.code,17),(skull.code,17),(mammoth.code,17),(control.code,2)))
        steal=Choice(0,"activate",control)
        options=(steal,END,Choice(2,"normal_summon",skull),Choice(3,"battle_phase"))
        self.assertEqual(max(score_choices(v,options,"yugi_cpu01",planning=True),key=lambda x:x.score).choice,steal)

    def test_duo_conserves_lp_and_single_unknown_card(self):
        from ai.predictive import disruption_allowed, disruption_transition
        duo=Card(44763025,0,0,0)
        v=replace(position((),hand=(duo,)),life=2100,opposing_hand_count=1,
                  opposing=(board(Card(89631139,3000,2500,8)),))
        self.assertFalse(disruption_allowed(initial(v),duo.code))
        self.assertFalse(disruption_allowed(initial(replace(v,life=8000)),duo.code))
        safe=initial(replace(v,life=8000,opposing=(),opposing_hand_count=2))
        child=disruption_transition(safe,duo)
        self.assertEqual((child.life,child.enemy_hand),(7000,0))
        self.assertGreater(child.disruption_value,0)

    def test_free_hand_disruption_at_low_lp(self):
        from ai.predictive import disruption_allowed
        v=replace(position((),hand=()),life=500,opposing_hand_count=1)
        self.assertTrue(disruption_allowed(initial(v),42829885))

    def test_save_raigeki_against_single_wall_in_main2(self):
        raigeki=Card(12580477,0,0,0)
        v=replace(position((board(ATTACKER),),hand=(raigeki,)),battle_available=False,
                  main_phase_2=True,opposing=(board(WALL,attack=False),))
        clear=Choice(0,"activate",raigeki)
        self.assertEqual(max(score_choices(v,(clear,END),PROFILE,planning=True),key=lambda x:x.score).choice,END)
        # Multiple targets retain the established wipe priority.
        v=replace(v,opposing=(board(WALL,attack=False),board(WEAK,1,attack=False)))
        self.assertEqual(max(score_choices(v,(clear,END),PROFILE,planning=True),key=lambda x:x.score).choice,clear)


    def test_swords_blocks_new_attackers_until_removed(self):
        from ai.predictive import projected_battle, transitions
        swords=72302403
        duster=Card(18144506,0,0,0)
        v=replace(position((board(Card(1,3000,2500)),),hand=(duster,)),opposing=(),
                  opposing_life=2000,opposing_backrow=(swords,),card_types=((duster.code,2),))
        state=initial(v)
        self.assertFalse(projected_battle(state).moves)
        clear=next(child for key,child in transitions(state,dict(v.card_types)) if key==("activate",duster.code))
        self.assertLessEqual(projected_battle(clear).enemy_life,0)

    def test_lingering_traps_survive_backrow_removal(self):
        from ai.predictive import projected_battle
        v=replace(position((board(Card(1,3000,2500)),),hand=()),opposing=(),
                  opposing_life=2000,opposing_backrow=())
        for restricted in (replace(v,attack_declarations_blocked=True),
                           replace(v,opposing_battle_protected=True)):
            self.assertFalse(projected_battle(initial(restricted)).moves)
            bp=Choice(2,"battle_phase")
            self.assertEqual(max(score_choices(restricted,(bp,END),PROFILE,planning=True),
                                 key=lambda x:x.score).choice,END)

    def test_fusion_continuation_matches_exact_group(self):
        from ai.predictive import action_intent, transitions, intent_matches, fusion_material_priority
        thunder=Card(31786629,1600,1500,5)
        fusion=Card(54752875,2800,2100,7)
        poly=Card(24094653,0,0,0)
        v=replace(position((),hand=(thunder,thunder,poly)),opposing=(),
                  extra_cards=(fusion,),card_types=((thunder.code,17),(fusion.code,65),(poly.code,2)))
        root=initial(v)
        child=next(child for key,child in transitions(root,dict(v.card_types)) if key==("activate",poly.code))
        intent=action_intent(root,child,("activate",poly.code))
        self.assertTrue(intent_matches(Choice(0,"fusion_target",fusion),intent))
        self.assertTrue(fusion_material_priority(intent,Choice(1,"select_toggle",thunder,slot=1,target_zone=2),[],0))
        # Spell activation and other legal hand movements may shift slots.
        self.assertTrue(fusion_material_priority(intent,Choice(1,"select_toggle",thunder,slot=4,target_zone=2),[],0))
        from ai.predictive import fusion_group_indices
        self.assertEqual(fusion_group_indices(intent,((0,2,2),(0,2,3),(0,2,4)),(thunder.code,123,thunder.code),0,(2,2)),(0,2))
        self.assertFalse(fusion_material_priority(intent,Choice(2,"finish_selection"),[],0))
        self.assertTrue(fusion_material_priority(intent,Choice(2,"finish_selection"),[((0,2,0),thunder.code),((0,2,1),thunder.code)],0))


    def test_attack_cost_budgets_every_attack(self):
        from ai.predictive import projected_battle
        own=(board(Card(1,2200,1000)),board(Card(2,2200,1000),1))
        v=replace(position(own,hand=()),opposing=(),opposing_life=4000,
                  deck_count=3,opposing_backrow=(16762927,16762927))
        result=projected_battle(initial(v))
        self.assertGreater(result.enemy_life,0)
        self.assertLessEqual(result.milled,3)
        self.assertLessEqual(len(result.moves),1)
        self.assertFalse(projected_battle(initial(replace(v,deck_count=0))).moves)

    def test_final_deck_card_can_be_spent_for_real_lethal(self):
        from ai.predictive import projected_battle
        v=replace(position((board(Card(1,2200,1000)),),hand=()),opposing=(),
                  opposing_life=2100,deck_count=1,opposing_backrow=(16762927,))
        self.assertLessEqual(projected_battle(initial(v)).enemy_life,0)
        self.assertFalse(projected_battle(initial(replace(v,opposing_life=4000))).moves)

    def test_steal_before_beneficial_equip(self):
        from ai.predictive import transitions
        equip=Card(40619825,0,0,0)
        control=Card(4031928,0,0,0)
        v=replace(position((),hand=(equip,control)),opposing=(board(ENEMY),),
                  card_types=((equip.code,0x40002),(control.code,2),(ENEMY.code,17)))
        root=initial(v)
        children=list(transitions(root,dict(v.card_types)))
        self.assertFalse(any(key==("activate",equip.code) for key,_ in children))
        stolen=next(child for key,child in children if key==("activate",control.code))
        self.assertTrue(any(key==("activate",equip.code) for key,_ in transitions(stolen,dict(v.card_types))))

    def test_metalmorph_never_boosts_enemy_when_own_field_empty(self):
        trap=Card(68540058,0,0,0)
        v=replace(position((),hand=()),opponent_turn=True,battle_active=True,
                  battle_available=False,incoming_attacker_slot=0)
        options=(Choice(0,"chain",trap),Choice(1,"pass_chain"))
        self.assertEqual(max(score_choices(v,options,PROFILE),key=lambda x:x.score).choice,options[1])

    def test_recovery_prioritizes_duster_over_unusable_control(self):
        from ai.decks.early_era import recovery_value
        duster=Card(18144506,0,0,0)
        control=Card(4031928,0,0,0)
        v=replace(position((board(ATTACKER),),hand=()),opposing=(),deck_count=1,
                  opposing_backrow=(16762927,16762927),card_types=((duster.code,2),(control.code,2)))
        self.assertGreater(recovery_value(duster,v,PROFILE),recovery_value(control,v,PROFILE))

    def test_jar_considers_hands_and_deck(self):
        from ai.decks.early_era import morphing_jar_value
        v=replace(position((),hand=(WEAK,)),opposing_hand_count=5,deck_count=10)
        self.assertGreater(morphing_jar_value(v,PROFILE),0)
        self.assertLess(morphing_jar_value(replace(v,deck_count=4),PROFILE),0)

    def test_small_prediction_budget_returns_without_crashing(self):
        from ai.predictive import PredictionBudget
        v=position((board(ATTACKER),))
        diagnostics={}
        result=plan(v,(ACTIVATE,END),PROFILE,diagnostics=diagnostics,
                    budget=PredictionBudget(evaluations=0,battles=0,seconds=1))
        self.assertLess(result[KEY],0)
        self.assertTrue(diagnostics[KEY]["budget_exhausted"])


    def test_cyber_jar_is_not_a_free_lethal_attacker(self):
        jar=Card(34124316,900,900,3)
        vorse=Card(14898066,1900,1200)
        dragon=Card(87564352,1500,800)
        view=replace(position((board(vorse),Monster(1,jar,False,False),board(dragon,2)),hand=()),
                     opposing=(),life=2400,opposing_life=4000,
                     card_types=((jar.code,0x200021),(vorse.code,17),(dragon.code,17)))
        flip=Choice(0,"reposition",jar,slot=1)
        battle=Choice(2,"battle_phase")
        details={}
        ranked=score_choices(view,(flip,battle,END),PROFILE,planning=True,diagnostics=details)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice,battle)
        self.assertFalse(details.get(("reposition",jar.code),{}).get("outcome",{}).get("lethal",False))

    def test_known_reset_stops_predicted_followup_attacks(self):
        jar=Card(34124316,900,900,3)
        own=(board(Card(1,1900,1000)),board(Card(2,3000,2500),1))
        result=battle_rollout(own,(Monster(0,jar,False,False),),8000,2000,(0,1))
        self.assertGreater(result.enemy_life,0)

    def test_revival_prefers_useful_body_over_faceup_cyber_jar(self):
        jar=Card(34124316,900,900,3)
        judge=Card(30113682,2200,1500,6)
        reborn=Card(83764719,0,0,0)
        view=replace(position((board(ATTACKER),),hand=(reborn,)),opposing=(),battle_available=False,
                     own_grave=(jar,judge),card_types=((jar.code,0x200021),(judge.code,17),(reborn.code,2)))
        result=plan(view,(Choice(0,"activate",reborn),END),PROFILE)
        self.assertEqual(result.outcomes[("activate",reborn.code)]["intent"]["code"],judge.code)


    def test_duel_88_summon_before_megamorph(self):
        # Recorded public position at duel 88, turn 16, decision 58.
        rat=Card(549481,500,2000,4)
        tomato=Card(83011278,1400,1100,4)
        boss=Card(89631139,3000,2500,8)
        morph=Card(22046459,0,0,0)
        poly=Card(24094653,0,0,0)
        enemies=(Card(14898066,1900,1200,4),Card(68516705,1300,1550,4),
                 Card(26202165,1000,600,3),Card(54912977,900,1400,3))
        view=Observation((board(rat,attack=False),board(tomato,1)),
            tuple(board(c,i) for i,c in enumerate(enemies)),(boss,poly,morph,poly),4,1600,3200,16,
            normal_available=True,battle_available=True,position_locks=(1,),
            own_backrow=(70828912,),equip_links=((False,False,1,70828912),),
            card_types=((boss.code,17),(morph.code,0x40002),(poly.code,2),(rat.code,17),(tomato.code,33)),
            original_attacks=((boss.code,3000),(tomato.code,1400),(rat.code,500)))
        choices=(Choice(0,"normal_summon",boss),Choice(2,"reposition",rat,slot=0),
                 Choice(3,"set_monster",boss),Choice(4,"activate",morph),Choice(5,"battle_phase"),END)
        details={};intents={}
        ranked=score_choices(view,choices,"kaiba_blueeyes",planning=True,diagnostics=details,plan_intents=intents)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice,choices[0])
        self.assertTrue(details[("normal_summon",boss.code)]["outcome"]["lethal"])
        self.assertFalse(details[("activate",morph.code)]["outcome"]["lethal"])
        self.assertEqual(set(intents[0]["slots"]),{0,1})

    def test_tribute_destroys_attached_equipment_only(self):
        from ai.predictive import remove_field
        view=replace(position((board(ATTACKER),board(WEAK,1))),
                     own_backrow=(22046459,22046459,70828912),
                     equip_links=((False,False,0,22046459),(False,False,1,22046459),(False,False,0,70828912)))
        child=remove_field(initial(view),(0,))
        self.assertEqual(child.back,(22046459,))
        self.assertEqual(child.equips,((False,False,1,22046459),))

    def test_megamorph_recalculates_between_attacks(self):
        boss=Card(89631139,6000,2500,8)
        small=Card(123,1500,1000,4)
        view=replace(position((board(boss),board(small,1))),opposing=(),life=3000,opposing_life=7000,
                     equip_links=((False,False,0,22046459),),original_attacks=((boss.code,3000),))
        from ai.predictive import projected_battle
        result=projected_battle(initial(view))
        self.assertLessEqual(result.enemy_life,0)
        # A boosted attacker who has already attacked is not allowed to attack again.
        self.assertEqual(len(result.moves),2)

    def test_megamorph_uses_equip_controllers_life_points(self):
        from ai.predictive import change_life
        enemy=Card(89631139,1500,2500,8)
        view=replace(position(()),opposing=(board(enemy),),life=8000,opposing_life=6000,
                     equip_links=((False,True,0,22046459),),original_attacks=((enemy.code,3000),))
        child=change_life(initial(view),life=5000)
        self.assertEqual(child.opp[0].card.attack,6000)

    def test_megamorph_on_second_attacker_changes_after_first_hit(self):
        from ai.predictive import attack_step,morph_targets
        boss=Card(89631139,6000,2500,8)
        small=Card(123,1500,1000,4)
        own=(board(boss),board(small,1))
        view=replace(position(own),opposing=(),life=5500,opposing_life=6500,
                     equip_links=((False,False,0,22046459),),original_attacks=((boss.code,3000),))
        result=attack_step(own,(),5500,6500,own[1],None,morph_targets(initial(view)))
        self.assertEqual(result.enemy_life,5000)
        self.assertEqual(result.own[0].card.attack,1500)

    def test_negative_resource_plan_cannot_be_forced_by_tactical_bonus(self):
        reborn=Card(83764718,0,0,0)
        view=replace(position((board(ATTACKER),),hand=(reborn,),normal=False),own_grave=(WEAK,),
                     card_types=((reborn.code,2),(WEAK.code,17)))
        activation=Choice(0,"activate",reborn)
        self.assertEqual(max(score_choices(view,(activation,END),"kaiba_fusion",planning=True),
                             key=lambda x:x.score).choice,END)


class PolicyTests(unittest.TestCase):
    def test_search_for_reset_when_outmatched(self):
        jar=Card(34124316,900,900)
        rat=Card(58528964,500,2000)
        boss=Card(89631139,3000,2500,8)
        view=replace(position(()),opposing=(board(boss),board(ENEMY,1)),life=2050)
        options=(Choice(0,"search_card",jar),Choice(1,"search_card",rat))
        self.assertEqual(self.winner(view,options),options[0])

    def test_do_not_spend_reborn_on_weak_body_without_payoff(self):
        reborn=Card(83764718,0,0,0)
        view=replace(position((board(ENEMY),),hand=(reborn,)),own_grave=(WEAK,),
                     card_types=((WEAK.code,17),(reborn.code,2)))
        activate=Choice(0,"activate",reborn)
        self.assertEqual(self.winner(view,(activate,END)),END)

    def test_tribute_set_wall_using_external_tribute(self):
        gadget=Card(44868397,1800,2000,6)
        threat=Card(123,1800,1500)
        view=replace(position((),hand=(gadget,),normal=True),opposing=(board(threat),board(threat,1)),
                     extra_tribute_slots=(0,),battle_available=False)
        summon=Choice(0,"normal_summon",gadget)
        set_card=Choice(2,"set_monster",gadget)
        self.assertEqual(self.winner(view,(summon,set_card,END)),set_card)

    def test_equipped_control_used_as_tribute(self):
        view=replace(position((board(ENEMY),board(WEAK,1))),equipped_control_slots=(0,))
        tribute=(Choice(0,"tribute",ENEMY,slot=0),Choice(1,"tribute",WEAK,slot=1))
        self.assertEqual(self.winner(view,tribute),tribute[0])

    def test_fusion_bonus_requires_available_recipe(self):
        from ai.decks.early_era import fusion_opportunity
        thunder=Card(31786629,1600,1500,5)
        poly=Card(24094653,0,0,0)
        fusion=Card(54752875,2800,2100,7)
        view=replace(position((),hand=(thunder,poly)),extra_cards=(fusion,))
        self.assertEqual(fusion_opportunity(thunder,view),0)
        self.assertEqual(fusion_opportunity(thunder,view,acquiring=True),25)
        self.assertEqual(fusion_opportunity(thunder,replace(view,hand=(thunder,)),acquiring=True),0)

    def test_soul_exchange_prediction_consumes_normal_and_battle(self):
        from ai.predictive import transitions
        spell=Card(68005187,0,0,0)
        boss=Card(123456,1800,2000,6)
        view=replace(position((),hand=(spell,boss),normal=True),
                     card_types=((spell.code,2),(boss.code,17)))
        children=[child for key,child in transitions(initial(view),dict(view.card_types)) if key==("activate",spell.code)]
        self.assertEqual(len(children),2)
        for child in children:
            self.assertFalse(child.normal)
            self.assertFalse(child.battle)
            self.assertEqual(child.opp,())
            self.assertEqual(child.own[0].card,boss)

    def test_main_phase_two_is_preferred(self):
        self.assertEqual(self.winner(position(()),(Choice(0,"main_phase_2"),END)),Choice(0,"main_phase_2"))

    def winner(self,view,choices):
        return max(score_choices(view,choices,"kaiba_fusion",planning=False),key=lambda x:x.score).choice

    def test_heavy_storm_precedes_draw_and_summon(self):
        storm=Card(19613556,0,0,0)
        pot=Card(55144522,0,0,0)
        view=replace(position(()),opposing_backrow=(None,None))
        choices=(Choice(0,"activate",storm),Choice(1,"activate",pot),END)
        self.assertEqual(self.winner(view,choices),choices[0])
        self.assertEqual(self.winner(replace(view,opposing_backrow=(None,)),choices),choices[1])

    def test_mass_removal_priorities_and_lightning_storm_mode(self):
        pot=Choice(9,"activate",Card(55144522,0,0,0))
        view=replace(position(()),opposing_backrow=(None,None))
        for code in (19613556,18144506,18144507,14532163,1224927):
            choice=Choice(0,"activate",Card(code,0,0,0))
            self.assertEqual(self.winner(view,(choice,pot,END)),choice)
        two_monsters=replace(view,opposing=(board(ENEMY),board(ENEMY,1)),opposing_backrow=())
        for code in (12580477,53129443,53582587,44095762,69162969,14532163):
            choice=Choice(0,"activate",Card(code,0,0,0))
            self.assertEqual(self.winner(two_monsters,(choice,pot,END)),choice)
        hole=Choice(0,"activate",Card(53129443,0,0,0))
        stronger_own=replace(two_monsters,own=(board(ENEMY),board(ENEMY,1),board(ENEMY,2)))
        self.assertEqual(self.winner(stronger_own,(hole,pot,END)),pot)
        monster_mode=Choice(0,"select_option",source_code=14532163<<20)
        backrow_mode=Choice(1,"select_option",source_code=(14532163<<20)|1)
        self.assertEqual(self.winner(view,(monster_mode,backrow_mode)),backrow_mode)
        self.assertEqual(self.winner(two_monsters,(monster_mode,backrow_mode)),monster_mode)

    def test_probe_unknown_at_1100_but_not_1000(self):
        hidden=Monster(0,None,False,False)
        for atk in (1000,1100,1600):
            card=Card(101,atk,800)
            view=replace(position((board(card),)),opposing=(hidden,))
            attack=Choice(0,"attack",card,slot=0)
            phase=Choice(0,"battle_phase")
            self.assertEqual(self.winner(view,(attack,END)),attack if atk>1000 else END)
            self.assertEqual(self.winner(view,(phase,END)),phase if atk>1000 else END)

    def test_known_set_uses_real_defense(self):
        hidden=Monster(0,Card(102,500,2000),False,False)
        view=replace(position((board(ATTACKER),)),opposing=(hidden,))
        attack=Choice(0,"attack",ATTACKER,slot=0)
        self.assertEqual(self.winner(view,(attack,END)),END)

    def test_change_of_heart_deliberate_lethal_with_unknown_blocker(self):
        spell=Card(4031928,0,0,0)
        own=Card(103,2800,2100)
        view=replace(position((board(own),),hand=(spell,)),opposing=(Monster(0,None,False,False),),
                     opposing_life=2300,card_types=((spell.code,2),))
        activate=Choice(0,"activate",spell)
        scores=score_choices(view,(activate,END),"kaiba_fusion",planning=True)
        chosen=max(scores,key=lambda item:item.score)
        self.assertEqual(chosen.choice,activate)
        self.assertIn("control_clears_path_to_lethal",chosen.contributions)
        self.assertGreater(plan(view,(activate,END),"kaiba_fusion")[("activate",spell.code)],0)

    def test_flip_safe_borrowed_monster_before_lethal_battle(self):
        own=Card(103,2800,2100)
        borrowed=Card(104,1300,1200)
        view=replace(position((board(own),Monster(1,borrowed,False,False))),opposing=(),
                     opposing_life=2300,stolen_slots=(1,))
        flip=Choice(0,"reposition",borrowed,slot=1)
        phase=Choice(2,"battle_phase")
        self.assertEqual(self.winner(view,(flip,phase,END)),flip)
        for code in (34124316,79106360):
            jar=replace(borrowed,code=code)
            jar_view=replace(view,own=(board(own),Monster(1,jar,False,False)))
            self.assertEqual(self.winner(jar_view,(replace(flip,card=jar),phase,END)),phase)

    def test_mesmeric_requires_strong_own_and_weak_attack_position_enemy(self):
        spell=Card(48642904,0,0,0)
        activate=Choice(0,"activate",spell)
        for own,enemy,expected in (
            ((),(board(ENEMY),),END),
            ((board(Card(103,2200,1500)),),(board(ENEMY),),END),
            ((board(Card(103,2300,1500)),),(board(ENEMY,attack=False),),END),
            ((board(Card(103,2300,1500)),),(board(ENEMY),),activate),
        ):
            view=replace(position(own),opposing=enemy)
            self.assertEqual(self.winner(view,(activate,END)),expected)


if __name__ == "__main__":
    unittest.main()

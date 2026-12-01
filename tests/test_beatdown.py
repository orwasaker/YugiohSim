from dataclasses import replace
from struct import pack
import unittest

from ai.decks.beatdown import HANE_HANE, MAN_EATER_BUG, score_choices
from ai.observation import Card, Choice, Monster, Observation
from engine.beatdown_match import FLIP_SUMMONING, NormalMonsterState, POS_CHANGE, scoped_choices
from engine.smoke_duel import Action, TRIBUTE, SORT_CHAIN, decode_prompt, action_response


class BeatdownTests(unittest.TestCase):
    def test_select_opponent_hand_is_not_own_discard(self):
        view=Observation((),(),(),2,7000,8000,3)
        body=pack("<BBIII",0,0,1,1,2)
        body+=pack("<IBBII",18144506,1,2,0,0)
        body+=pack("<IBBII",89631139,1,2,1,0)
        player,actions=decode_prompt(15,body)
        choices=scoped_choices(view,player,actions,selection_hint=504)
        self.assertEqual([c.action for c in choices],["opponent_hand_target"]*2)
        self.assertTrue(all(c.opposing_target and c.card is None for c in choices))
        self.assertEqual(actions[1].response,pack("<III",0,1,1))

    def test_opponent_hand_confirmation_is_viewer_scoped(self):
        card=Card(18144506,0,0,0)
        state=NormalMonsterState({card.code:card})
        state.hands[1].append(card)
        state.record(31,pack("<BIIBBI",0,1,card.code,1,2,0))
        self.assertEqual(state.known_hand[0],{0:card.code})
        self.assertEqual(state.known_hand[1],{})
        state.record(33,pack("<BII",1,1,card.code))
        self.assertEqual(state.known_hand[0],{})


    def test_native_sort_chain_from_failed_batch(self):
        body=bytes.fromhex("00020000002fc8ff000108000000000000002fc8ff00010800000001000000")
        player,actions=decode_prompt(SORT_CHAIN,body)
        self.assertEqual(player,0)
        self.assertEqual(actions[0].candidate_codes,(16762927,16762927))
        self.assertEqual(actions[0].targets,((1,8,0),(1,8,1)))
        self.assertEqual(action_response(actions[0]),b"\x00\x01")

    def test_main_phase_two_before_end(self):
        view=Observation((),(),(),0,8000,8000,3)
        main2=Choice(0,"main_phase_2")
        end=Choice(1,"end_phase")
        self.assertEqual(max(score_choices(view,(main2,end)),key=lambda x:x.score).choice,main2)

    def test_confirmed_set_identity_is_viewer_scoped_and_expires_on_shuffle(self):
        card=Card(10,500,2000)
        state=NormalMonsterState({10:card})
        state.change_monster(0,2,10,8)
        self.assertIsNone(state.observe(1).opposing[0].card)
        state.record(31,pack("<BIIBBI",1,1,10,0,4,2))
        self.assertEqual(state.observe(1).opposing[0].card,card)
        state.record(36,b"")
        self.assertIsNone(state.observe(1).opposing[0].card)

    def test_previously_face_up_monster_stays_known_after_being_set(self):
        card=Card(10,500,2000)
        state=NormalMonsterState({10:card})
        state.change_monster(0,2,10,1)
        state.record(POS_CHANGE,pack("<IBBBBB",10,0,4,2,1,8))
        self.assertEqual(state.observe(1).opposing[0].card,card)

    def test_two_tribute_prompt_keeps_the_engine_indices_and_ranks_pairs(self):
        cards = (Card(10, 1850, 800), Card(20, 1200, 400), Card(30, 1100, 700))
        body = pack("<BBIII", 0, 1, 2, 2, 3)
        body += b"".join(pack("<IBBIB", card.code, 0, 4, slot, 1) for slot, card in enumerate(cards))
        player, actions = decode_prompt(TRIBUTE, body)
        self.assertEqual(player, 0)
        self.assertEqual(len(actions), 3)
        view = Observation(tuple(Monster(slot, card, True, True) for slot, card in enumerate(cards)),
                           (), (), 0, 8000, 8000, 3)
        choices = scoped_choices(view, 0, actions, pending_tribute=True)
        selected = max(score_choices(view, choices), key=lambda item: item.score).choice
        self.assertEqual(selected.slots, (1, 2))
        self.assertEqual(actions[selected.index].response, pack("<IIII", 0, 2, 1, 2))

    def test_probes_face_down_at_1200_attack_and_prioritizes_stronger_attackers(self):
        low = Card(1, 1200, 700)
        high = Card(2, 1600, 1200)
        wall = Card(3, 1300, 2000)
        too_weak = Card(4, 1199, 1000)
        hidden = Monster(0, None, False, False)
        own = tuple(Monster(i, card, True, True) for i, card in enumerate((low, high, wall, too_weak)))
        view = Observation(own, (hidden,), (), 5, 3001, 8000, 3)
        choices = tuple(Choice(i, "attack", monster.card, i) for i, monster in enumerate(own))
        end = Choice(4, "end_phase")
        scores = score_choices(view, (*choices, end))
        self.assertEqual([item.choice.index for item in sorted(scores, key=lambda item: item.score, reverse=True)][:3],
                         [1, 0, 4])
        low_life = replace(view, life=3000)
        self.assertEqual(max(score_choices(low_life, (*choices, end)), key=lambda item: item.score).choice, end)
        target_view = replace(view, attacking=own[0],
                              opposing=(hidden, Monster(1, too_weak, True, True)))
        targets = (Choice(0, "attack_target", slot=0), Choice(1, "attack_target", slot=1))
        self.assertEqual(max(score_choices(target_view, targets), key=lambda item: item.score).choice, targets[1])
        summon_view = replace(view, own=(), hand=(low, wall))
        summon = Choice(0, "normal_summon", low)
        self.assertEqual(max(score_choices(summon_view, (summon, Choice(1, "set_monster", wall))),
                             key=lambda item: item.score).choice, summon)

    def test_flip_summon_event_reveals_attack_position_to_both_players(self):
        monster = Card(10, 1800, 800)
        state = NormalMonsterState({10: monster})
        state.change_monster(1, 3, 10, 8)
        self.assertIsNone(state.observe(0).opposing[0].card)

        state.record(FLIP_SUMMONING, pack("<IBBII", 10, 1, 4, 3, 1))
        expected = Monster(3, monster, True, True)
        self.assertEqual(state.observe(0).opposing, (expected,))
        self.assertEqual(state.observe(1).own, (expected,))

    def test_flip_monsters_are_set_and_only_flipped_with_an_opponent_monster(self):
        hane = Card(HANE_HANE, 450, 500, 2)
        bug = Card(MAN_EATER_BUG, 450, 600, 2)
        attacker = Card(10, 1800, 1000)
        view = Observation((), (), (hane, bug, attacker), 3, 8000, 8000, 3)
        end = Choice(0, "end_phase")
        set_hane = Choice(1, "set_monster", hane)
        set_bug = Choice(2, "set_monster", bug)
        summon = Choice(3, "normal_summon", attacker)
        summon_bug = Choice(4, "normal_summon", bug)
        choose = lambda obs, *choices: max(score_choices(obs, choices), key=lambda item: item.score).choice
        self.assertEqual(choose(view, end, set_hane, set_bug, summon, summon_bug), summon)
        self.assertEqual(choose(view, end, set_hane, set_bug, summon_bug), set_bug)
        self.assertEqual(choose(view, end, set_hane), end)
        enemy = Monster(0, Card(20, 2500, 1000), True, True)
        defending = replace(view, opposing=(enemy,))
        self.assertEqual(choose(defending, end, set_hane, summon), set_hane)
        facedown = replace(view, own=(Monster(0, bug, False, False),))
        flip = Choice(5, "reposition", bug, 0)
        self.assertEqual(choose(facedown, end, flip), end)
        self.assertEqual(choose(replace(facedown, opposing=(enemy,)), end, flip), flip)

    def test_flip_target_prioritizes_opponent_then_lowest_own_attack(self):
        own = (Monster(0, Card(1, 400, 200), True, True), Monster(1, Card(2, 1800, 900), True, True))
        enemies = (Monster(0, None, False, False), Monster(1, Card(3, 2500, 2000), True, True))
        view = Observation(own, enemies, (), 4, 8000, 8000, 3, attacking=own[1])
        raw = [Action("select_card", b"", target=(seat, 4, slot)) for seat in range(2) for slot in range(2)]
        choices = scoped_choices(view, 0, raw, selection_hint=502)
        self.assertTrue(all(choice.action == "effect_target" for choice in choices))
        self.assertEqual(max(score_choices(view, choices), key=lambda item: item.score).choice.index, 3)
        self.assertEqual(max(score_choices(view, choices[:2]), key=lambda item: item.score).choice.index, 0)
        self.assertEqual(max(score_choices(view, choices[:3]), key=lambda item: item.score).choice.index, 2)

    def test_hidden_foe_identities_do_not_change_choices_or_scores(self):
        attacker = Card(1, 1850, 800)
        state = NormalMonsterState({
            1: attacker, 2: Card(2, 800, 2000), 3: Card(3, 1400, 1200),
        })
        state.change_monster(0, 0, 1, 1)
        state.attacker = (0, 0)

        def observed_with_hidden_card(code):
            state.hands[1][:] = [state.cards[code]]
            state.change_monster(1, 0, code, 8)
            view = state.observe(0)
            # Even if the core includes a hidden code in the choice, mask it.
            choices = scoped_choices(view, 0, [Action("select_card", b"", code, (1, 4, 0))])
            return view, score_choices(view, choices)

        first = observed_with_hidden_card(2)
        second = observed_with_hidden_card(3)
        self.assertEqual(first, second)
        self.assertIsNone(first[0].opposing[0].card)
        self.assertEqual(first[0].opposing_hand_count, 1)
        state.record(POS_CHANGE, pack("<IBBBBB", 3, 1, 4, 0, 8, 4))
        self.assertEqual(state.observe(0).opposing[0].card, state.cards[3])

    def test_wall_and_direct_lethal(self):
        wall = Card(1, 800, 2000)
        attacker = Card(2, 1850, 800)
        attackers = (Monster(0, attacker, True, True),)
        view = Observation((), attackers, (wall,), 3, 8000, 8000, 2)
        options = (Choice(0, "normal_summon", wall), Choice(1, "set_monster", wall))
        self.assertEqual(max(score_choices(view, options), key=lambda choice: choice.score).choice.index, 1)
        view = replace(view, own=attackers, opposing=(), opposing_life=1800)
        options = (Choice(0, "end_phase"), Choice(1, "attack", attacker, 0, True))
        selected = max(score_choices(view, options), key=lambda choice: choice.score)
        self.assertEqual(selected.choice.index, 1)
        self.assertGreater(selected.contributions["lethal"], 0)
        options = (Choice(0, "normal_summon", wall), Choice(1, "battle_phase"))
        selected = max(score_choices(view, options), key=lambda choice: choice.score)
        self.assertEqual(selected.choice.index, 1)

    def test_open_field_prefers_attackers_over_a_defensive_set(self):
        wall = Card(1, 800, 2000)
        defensive_set = Choice(1, "set_monster", wall)
        for attacker in (Card(2, 1700, 1600), Card(3, 1300, 500)):
            with self.subTest(attacker=attacker):
                view = Observation((), (), (attacker, wall), 2, 8000, 8000, 3)
                summon = Choice(0, "normal_summon", attacker)
                self.assertEqual(max(score_choices(view, (summon, defensive_set)),
                                     key=lambda item: item.score).choice, summon)
                self.assertEqual(max(score_choices(view, (Choice(0, "normal_summon", wall), defensive_set)),
                                     key=lambda item: item.score).choice, defensive_set)

    def test_reposition_accounts_for_visible_threat(self):
        wall = Card(1, 800, 2000)
        enemy = Monster(0, Card(2, 1800, 1000), True, True)
        view = Observation((Monster(0, wall, True, True),), (enemy,), (), 0, 8000, 8000, 3)
        options = (Choice(0, "end_phase"), Choice(1, "reposition", wall, 0))
        self.assertEqual(max(score_choices(view, options), key=lambda choice: choice.score).choice.index, 1)

    def test_defends_without_out_and_takes_weak_attacker_only_with_healthy_lp(self):
        weak = Card(1, 1600, 950)
        stronger = Monster(0, Card(2, 2200, 900), True, True)
        easy_target = Monster(1, Card(3, 900, 600), True, True)
        own = (Monster(0, weak, True, True),)
        view = Observation(own, (stronger,), (weak,), 3, 8000, 8000, 4)
        reposition = Choice(0, "reposition", weak, 0)
        end = Choice(1, "end_phase")
        summon = Choice(2, "normal_summon", weak)
        set_monster = Choice(3, "set_monster", weak)

        def best(position, *choices):
            return max(score_choices(position, choices), key=lambda item: item.score).choice

        self.assertEqual(best(view, reposition, end), reposition)
        self.assertEqual(best(view, summon, set_monster), set_monster)
        weak_target_view = replace(view, opposing=(stronger, easy_target))
        self.assertEqual(best(weak_target_view, reposition, end), end)
        self.assertEqual(best(weak_target_view, summon, set_monster), summon)
        self.assertEqual(best(replace(weak_target_view, life=3000), summon, set_monster), set_monster)
        tribute = Choice(4, "normal_summon", Card(4, 2500, 1200, 6))
        options = score_choices(view, (reposition, tribute, end))
        self.assertLess(next(item.score for item in options if item.choice == reposition), 0)
        self.assertEqual(best(view, reposition, tribute, end), tribute)
        beatable = Monster(0, Card(5, 1700, 900), True, True)
        field_out = Choice(5, "normal_summon", Card(6, 1800, 900))
        wall = Choice(6, "set_monster", Card(7, 800, 2000))
        self.assertEqual(best(replace(view, opposing=(beatable,)), field_out, wall), field_out)

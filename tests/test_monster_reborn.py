"""Fixed Monster Reborn target choice, independent of speculative plans."""
import unittest
from dataclasses import replace

from ai.observation import Card, Choice, Monster, Observation
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import _prefer_strongest_reborn, apply_shared_preferences
from ai.predictive import initial, transitions, plan, MONSTER_REBORN

HORSE=Card(68516705,1300,1550,4)
BLUE=Card(89631139,3000,2500,8)
USHI=Card(48649353,2150,1950,6)
OX=Card(5053103,1700,1000,4)
SANGAN=Card(26202165,1000,600,3)
JAR=Card(34124316,900,900,3)
LAMP=Card(54912977,900,1400,3)


def scenario(code=83764718):
    reborn=Card(code,0,0,0)
    return Observation(
        (Monster(0,JAR,True,True),Monster(1,LAMP,True,True)),
        (Monster(0,OX,True,True),Monster(1,SANGAN,True,True),
         Monster(2,None,False,False)),
        (reborn,),3,1500,4400,19,
        own_grave=(HORSE,USHI),opposing_grave=(BLUE,),
        battle_available=False,main_phase_2=True,
        card_types=tuple((c.code,17) for c in (HORSE,BLUE,USHI,OX,SANGAN,JAR,LAMP))
                   +((code,2),))


def target(index,card,score,opposing=False):
    return ScoredChoice(Choice(index,"grave_target",card,opposing_target=opposing,
                              target_zone=16),{"base":score})


class MonsterRebornTests(unittest.TestCase):
    def test_strongest_across_both_graves_overrides_continuation(self):
        for code in MONSTER_REBORN:
            view=replace(scenario(code),effect_code=code)
            ranked=[target(0,HORSE,999011),target(1,USHI,104.42),
                    target(2,BLUE,120,True)]
            result=apply_shared_preferences(view,ranked,profile="kaiba_yk_k")
            self.assertEqual(max(result,key=lambda x:x.score).choice.card,BLUE)
            self.assertEqual(len(result),3)

    def test_native_legal_targets_only_and_no_cancellation(self):
        view=replace(scenario(),effect_code=83764718)
        ranked=[target(0,HORSE,-20),target(1,USHI,-50),
                ScoredChoice(Choice(2,"cancel_selection"),{"base":0})]
        _prefer_strongest_reborn(view,ranked)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice.card,USHI)

    def test_equal_attack_uses_existing_tactics(self):
        view=replace(scenario(),effect_code=83764718)
        other=Card(10000001,BLUE.attack,1800,8)
        ranked=[target(0,BLUE,10),target(1,other,30,True)]
        _prefer_strongest_reborn(view,ranked)
        self.assertEqual(max(ranked,key=lambda x:x.score).choice.card,other)

    def test_premature_burial_not_affected(self):
        view=replace(scenario(),effect_code=70828912)
        ranked=[target(0,HORSE,100),target(1,USHI,10)]
        before=list(ranked)
        _prefer_strongest_reborn(view,ranked)
        self.assertEqual(ranked,before)

    def test_prediction_only_models_strongest_revival_in_both_positions(self):
        for code in MONSTER_REBORN:
            view=scenario(code)
            root=initial(view)
            children=[state for key,state in transitions(root,dict(view.card_types))
                      if key==("activate",code)]
            self.assertTrue(children)
            revived=[m for child in children for m in child.own if m.slot==2]
            self.assertTrue(revived)
            self.assertEqual({m.card for m in revived},{BLUE})
            self.assertEqual({m.in_attack for m in revived},{True,False})

    def test_plan_cannot_commit_to_horseman(self):
        view=scenario()
        choices=(Choice(0,"activate",view.hand[0]),Choice(1,"end_phase"))
        result=plan(view,choices,"kaiba_yk_k")
        self.assertEqual(result.outcomes[("activate",83764718)]["intent"]["code"],BLUE.code)


if __name__=="__main__":
    unittest.main()

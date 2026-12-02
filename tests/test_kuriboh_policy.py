"""Fixed-threshold Kuriboh policy, all playable profiles."""
import unittest
from dataclasses import replace
from ai.observation import Card, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.early_defense import kuriboh_worth
from ai.shared_decisions import apply_shared_preferences

K=Card(40640057,300,200,1)
def view(damage=1000,**kw):
    return replace(Observation((),(),(K,),5,8000,8000,2,
                   opponent_turn=True,battle_active=True,pending_battle_damage=damage),**kw)

class KuribohPolicy(unittest.TestCase):
    def test_exact_threshold(self):
        for damage in (0,500,999):
            self.assertFalse(kuriboh_worth(view(damage)))
        for damage in (1000,1001,1500,3000):
            self.assertTrue(kuriboh_worth(view(damage)))
        self.assertFalse(kuriboh_worth(view(500,life=500)))
    def test_no_duplicate_or_existing_protection(self):
        self.assertFalse(kuriboh_worth(view(3000,own_battle_protected=True)))
        self.assertFalse(kuriboh_worth(view(3000,chain_sources=((False,2,0,K.code),))))
    def test_never_normal_summon_or_set(self):
        choices=(Choice(0,"normal_summon",K),Choice(1,"set_monster",K),Choice(2,"end_phase"))
        ranked=apply_shared_preferences(view(opponent_turn=False,battle_active=False),[ScoredChoice(c,{"base":s}) for c,s in zip(choices,(12000,500,0))])
        self.assertEqual(max(ranked,key=lambda i:i.score).choice.action,"end_phase")
if __name__=="__main__":
    unittest.main()

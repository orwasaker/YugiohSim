"""Battle-position sequencing regression from duel 03eca8cd."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.shared_decisions import apply_shared_preferences

WARRIOR=Card(92731455,500,1000,3)
DRAGON=Card(55444629,1200,1000,4)
BUG=Card(54652250,450,600,2)
ELF=Card(15025844,800,2000,4)
SKULL=Card(70781052,2500,1200,6)
ZOMBIE=Card(66672569,1600,0,3)
BP=Choice(1,"battle_phase")
END=Choice(2,"end_phase")
def m(c,slot=0,attack=True,face=True,**kw):
    return Monster(slot,c,face,attack,**kw)
def view(own=(),opp=(),**kw):
    types=tuple((c.code,0x200021 if c.code==BUG.code else 0x11)
                for c in (WARRIOR,DRAGON,BUG,ELF,SKULL,ZOMBIE))
    return replace(Observation(tuple(own),tuple(opp),(),4,7200,8000,6,
                   card_types=types,battle_available=True),**kw)
def pick(v,*pairs):
    ranked=apply_shared_preferences(v,[ScoredChoice(c,{"original":s}) for c,s in pairs])
    return max(ranked,key=lambda item:item.score).choice
def reposition(c,slot=1):
    return Choice(0,"reposition",c,slot=slot)

class AttackPositionSequencing(unittest.TestCase):
    def test_logged_extra_500_damage_before_bp(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)),position_locks=(0,))
        flip=reposition(WARRIOR)
        self.assertEqual(pick(v,(flip,101.67),(BP,121.33),(END,0)),flip)

    def test_mp2_does_not_expose_warrior(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)),
               main_phase_2=True,battle_available=False)
        self.assertEqual(pick(v,(reposition(WARRIOR),101.67),(END,0)),END)

    def test_face_up_defender_can_add_an_attack(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False)))
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,120),(END,0)).action,"reposition")

    def test_safe_counterattack_needed_not_empty_exposure(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)),(m(ELF,attack=False),))
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,120),(END,0)),BP)

    def test_blocked_battle_does_not_promote(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)),attack_declarations_blocked=True)
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,-1000),(END,1)),END)

    def test_no_preparation_for_locked_or_already_lethal(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)),position_locks=(1,))
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,120),(END,0)),BP)
        v=replace(v,position_locks=(),opposing_life=1200)
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,120),(END,0)),BP)

    def test_weak_attacker_at_low_life_is_not_promoted_except_lethal(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)),life=2500)
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,120),(END,0)),BP)
        self.assertEqual(pick(replace(v,opposing_life=1700),(reposition(WARRIOR),0),(BP,120),(END,0)).action,"reposition")

    def test_mp2_live_flip_and_defensive_change_not_vetoed(self):
        v=view((m(BUG,1,attack=False,face=False),),(m(ZOMBIE),),
               main_phase_2=True,battle_available=False)
        self.assertEqual(pick(v,(reposition(BUG),550),(END,0)).action,"reposition")
        v=replace(v,own=(m(ELF,1),))
        self.assertEqual(pick(v,(reposition(ELF),50),(END,0)).action,"reposition")

    def test_mp2_attack_stance_can_protect_a_monster(self):
        v=view((m(SKULL,1,attack=False),),(m(ZOMBIE),),
               main_phase_2=True,battle_available=False)
        self.assertEqual(pick(v,(reposition(SKULL),10),(END,0)).action,"reposition")

    def test_other_high_priority_action_is_preserved(self):
        v=view((m(DRAGON),m(WARRIOR,1,attack=False,face=False)))
        draw=Choice(3,"activate",Card(55144522,0,0,0))
        self.assertEqual(pick(v,(reposition(WARRIOR),0),(BP,120),(END,0),(draw,1200)),draw)

if __name__=="__main__":
    unittest.main()

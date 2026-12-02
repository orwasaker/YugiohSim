"""Classic Field Spell flag and defense under immediate attack restrictions."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.attack_lock_policy import defense_preferences
from ai.early_rules import simple_field_worthwhile, SWORDS
from engine.core import duel_flags, ONE_FACEUP_FIELD, MR5_FLAGS, FIRST_TURN_DRAW

TY=Card(100,1200,1400,4)
OGRE=Card(101,1400,1800,4)
MST=Card(5318639,0,0,0)
TRAP=Card(60082869,0,0,0)
YAMI=Card(59197169,0,0,0)
SOGEN=86318356
def view(**kw):
    return replace(Observation((Monster(0,OGRE,True,True),),(),(TY,),3,8000,8000,6,
        opposing_backrow=(SWORDS,),card_types=((TY.code,17),(OGRE.code,17),(MST.code,2),(TRAP.code,4)),
        battle_available=True,normal_available=True),**kw)
def ranked(*pairs):
    return [ScoredChoice(c,{"base":s}) for c,s in pairs]
class AttackLockPolicy(unittest.TestCase):
    def test_native_flag_only(self):
        self.assertEqual(duel_flags(False),MR5_FLAGS|FIRST_TURN_DRAW)
        self.assertEqual(duel_flags(True)^duel_flags(False),ONE_FACEUP_FIELD)
    def test_classic_field_replacement_but_not_modern(self):
        v=view(own=(),opposing_backrow=(SOGEN,))
        self.assertTrue(simple_field_worthwhile(59197169,v))
        self.assertFalse(simple_field_worthwhile(59197169,replace(v,classic_field_spells=False)))
    def test_swords_set_and_reposition(self):
        choices=ranked((Choice(0,"normal_summon",TY),210),(Choice(1,"set_monster",TY),90),
            (Choice(2,"reposition",OGRE,slot=0),-5))
        scores=defense_preferences(view(),choices)
        self.assertGreater(scores[1][0],scores[0][0])
        self.assertGreater(scores[2][0],0)
    def test_no_flip_to_attack_under_swords(self):
        v=view(own=(Monster(0,OGRE,True,False),))
        self.assertLess(defense_preferences(v,ranked((Choice(0,"reposition",OGRE,slot=0),100)))[0][0],0)
    def test_immediate_mst_out(self):
        choices=ranked((Choice(0,"normal_summon",TY),210),(Choice(1,"set_monster",TY),90),
            (Choice(2,"activate",MST,origin_zone=2),50))
        self.assertFalse(defense_preferences(view(),choices))
    def test_setting_dust_is_not_an_out(self):
        choices=ranked((Choice(0,"normal_summon",TY),210),(Choice(1,"set_monster",TY),90),
            (Choice(2,"set_spell_trap",TRAP),50))
        self.assertTrue(defense_preferences(view(),choices))
        self.assertFalse(defense_preferences(view(ready_trap_codes=(TRAP.code,)),choices))
    def test_no_out_to_turn_long_roar(self):
        choices=ranked((Choice(0,"normal_summon",TY),210),(Choice(1,"set_monster",TY),90),
            (Choice(2,"activate",MST,origin_zone=2),50))
        self.assertTrue(defense_preferences(view(attack_declarations_blocked=True),choices))
if __name__=="__main__":
    unittest.main()

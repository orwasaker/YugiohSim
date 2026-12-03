import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import best_discards, RULE_PILOTS
from ai.kaiba_deck_destruction import *
from ai.decks.beatdown import ScoredChoice

RAIGEKI=Card(12580477,0,0,0)
BEAVER=Card(32452818,1200,1500,4)
ELF=Card(69140098,1900,900,4)
JAR=Card(MORPH,700,600,2)
WORM=Card(NEEDLE,750,600,2)
C=Card(SERVANT,0,0,0)
def view(**kw):
    v=Observation((),(),(),5,8000,8000,4,card_types=((RAIGEKI.code,2),(BEAVER.code,17),(ELF.code,17),(MORPH,0x200021),(NEEDLE,0x200021),(SERVANT,0x20002)))
    return replace(v,**kw)
def ranked(*pairs):
    return [ScoredChoice(c,{"base":n}) for c,n in pairs]

class MillPolicy(unittest.TestCase):
    def test_registered(self):
        self.assertIn("kaiba_deck",RULE_PILOTS)
    def test_protect_raigeki_even_last_normal(self):
        v=view(hand=(RAIGEKI,BEAVER))
        self.assertEqual(best_discards(v,(0,1),1),(1,))
        self.assertEqual(best_discards(replace(v,hand=(RAIGEKI,ELF)),(0,1),1),(1,))
    def test_lethal_exception(self):
        v=view(hand=(RAIGEKI,ELF),normal_available=True,battle_available=True,opposing_life=1800)
        self.assertEqual(best_discards(v,(0,1),1),(0,))
    def test_worm_priority_at_ten(self):
        choices=ranked((Choice(0,"set_monster",WORM),75))
        mill_preferences(view(opposing_deck_count=10),choices)
        self.assertEqual(choices[0].score,1000)
    def test_morph_saves_fifth_zone(self):
        choices=ranked((Choice(0,"set_spell_trap",RAIGEKI),-10000))
        v=view(own=(Monster(0,JAR,False,False),),own_backrow=(1,2,3,4))
        mill_preferences(v,choices)
        reserve_spell_zone(v,choices)
        self.assertGreater(choices[0].score,0)
    def test_reserve_zone(self):
        choices=ranked((Choice(0,"activate",C,origin_zone=2),1140),(Choice(1,"set_spell_trap",RAIGEKI),75))
        reserve_spell_zone(view(own_backrow=(1,2,3,4)),choices)
        self.assertTrue(all(c.score<0 for c in choices))
    def test_crossout_unknown_and_weak(self):
        v=view()
        self.assertGreater(crossout_target(Monster(0,None,False,False),v),0)
        self.assertLess(crossout_target(Monster(0,BEAVER,False,False),v),0)
    def test_morph_deckout(self):
        self.assertTrue(morph_on(view(opposing_deck_count=4,deck_count=10)))
        self.assertFalse(morph_on(view(opposing_deck_count=10,deck_count=4)))
    def test_exodia_piece_not_discarded(self):
        from ai.early_rules import EXODIA
        piece=Card(next(iter(EXODIA)),200,300,1)
        v=view(hand=(RAIGEKI,BEAVER,piece),exodia_possible=True)
        self.assertEqual(best_discards(v,(0,1,2),1),(1,))
        self.assertEqual(best_discards(v,(0,1,2),2),(0,1))

    def test_historical_crush_substitution(self):
        from types import SimpleNamespace
        from engine.beatdown_match import historical_main
        old=SimpleNamespace(code=999000001,type=4,name="Crush Card Virus (Pre-Errata)",
            description="During the next 3 turns.",script_name="historical.lua")
        modern=SimpleNamespace(code=57728570,type=4,name="Crush Card Virus",description="Modern",script_name="modern.lua")
        resources=SimpleNamespace(cards={old.code:old,modern.code:modern},script_bytes=lambda name:b"script")
        self.assertEqual(historical_main([modern.code,BEAVER.code],resources),[old.code,BEAVER.code])

if __name__=="__main__":unittest.main()

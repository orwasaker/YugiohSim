"""Round-four safeguards for Circle removal and Card Destruction."""
import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.backrow_removal import HEAVY_STORM, critical_sweep_value
from ai.early_defense import card_destruction_value
from ai.shared_decisions import apply_shared_preferences

STORM=Card(HEAVY_STORM,0,0,0)
CIRCLE=18807109
HORSE=Card(68516705,1300,1550,4)
VORSE=Card(14898066,1900,1200,4)
LAMP=Card(54912977,900,1400,3)
SEIYARYU=Card(6740720,2500,2300,7)
CD=Card(72892473,0,0,0)
MESMERIC=Card(48642904,0,0,0)
TRAPS=(44095762,14315573,511000822)

def view(**kw):
    base=Observation((),(),(),3,8000,8000,7,
        card_types=((HEAVY_STORM,2),(CIRCLE,0x20004),(HORSE.code,17),
                    (VORSE.code,17),(LAMP.code,33),(SEIYARYU.code,17),
                    (CD.code,2),(MESMERIC.code,2),*((k,4) for k in TRAPS)))
    return replace(base,**kw)

def storm_view(**kw):
    base=view(own=(Monster(0,HORSE,True,True,cannot_attack=True),
                   Monster(1,VORSE,True,True)),
              own_backrow=TRAPS,opposing_backrow=(CIRCLE,),hand=(STORM,),
              backrow_slots=tuple((False,i,k,False) for i,k in enumerate(TRAPS))
                            +((True,0,CIRCLE,True),),
              attack_lock_sources=((True,0,0),),main_phase_2=True)
    return replace(base,**kw)

def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})

class CircleTests(unittest.TestCase):
    def test_mp2_circle_does_not_cost_three_traps(self):
        v=storm_view()
        c=Choice(0,"activate",STORM,origin_zone=2)
        self.assertLess(critical_sweep_value(HEAVY_STORM,v,c),0)
        ranked=apply_shared_preferences(v,[scored(0,"activate",STORM,2000000,origin_zone=2),
                                          scored(1,"end_phase")],"kaiba_yk_k")
        self.assertLess(ranked[0].score,ranked[1].score)

    def test_clear_direct_lethal_exception(self):
        v=storm_view(main_phase_2=False,battle_available=True,opposing_life=3000)
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v,Choice(0,"activate",STORM,origin_zone=2)),0)
        self.assertLess(critical_sweep_value(HEAVY_STORM,replace(v,opposing_life=3500),
                                           Choice(0,"activate",STORM,origin_zone=2)),0)
        self.assertLess(critical_sweep_value(HEAVY_STORM,replace(v,opposing_life=1500),
                                           Choice(0,"activate",STORM,origin_zone=2)),0)

    def test_no_friendly_losses_still_requires_valuable_unlock(self):
        v=storm_view(own_backrow=(),backrow_slots=((True,0,CIRCLE,True),),
                     battle_available=True,main_phase_2=False)
        choice=Choice(0,"activate",STORM,origin_zone=2)
        self.assertLess(critical_sweep_value(HEAVY_STORM,v,choice),0)
        blue=Card(89631139,3000,2500,8)
        v=replace(v,own=(Monster(0,blue,True,True,cannot_attack=True),))
        self.assertGreater(critical_sweep_value(HEAVY_STORM,v,choice),0)

    def test_circle_with_other_backrow_does_not_force_bad_trade(self):
        v=storm_view(opposing_backrow=(CIRCLE,None),
                     backrow_slots=storm_view().backrow_slots+((True,1,None,False),))
        self.assertLess(critical_sweep_value(HEAVY_STORM,v,Choice(0,"activate",STORM,origin_zone=2)),0)

class RefreshTests(unittest.TestCase):
    def test_weak_defender_not_discarded_on_empty_field(self):
        v=view(life=650,normal_available=True,hand=(CD,LAMP,SEIYARYU,MESMERIC))
        choice=Choice(0,"activate",CD,origin_zone=2)
        self.assertLess(card_destruction_value(v,choice),0)
        ranked=apply_shared_preferences(v,[scored(0,"activate",CD,200,origin_zone=2),
                                          scored(1,"set_monster",LAMP,-10),
                                          scored(2,"end_phase")],"kaiba_yk_kk")
        self.assertEqual(max(ranked,key=lambda x:x.score).choice.action,"set_monster")

    def test_bricked_hand_and_deckout_exception(self):
        v=view(normal_available=True,hand=(CD,SEIYARYU,MESMERIC))
        c=Choice(0,"activate",CD,origin_zone=2)
        self.assertGreater(card_destruction_value(v,c),0)
        v=replace(v,hand=v.hand+(LAMP,),opposing_deck_count=1,opposing_hand_count=3)
        self.assertGreater(card_destruction_value(v,c),0)

if __name__=="__main__":
    unittest.main()

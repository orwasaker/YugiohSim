import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import tribute_groups, invitation_material
from ai.kaiba_blueeyes import counter_worth, SEVEN, JAMMER, INVITATION
from ai.kaiba_hand import guaranteed_discard_capacity, hand_disruption_value, ROBBIN, DELINQUENT_DUO
from ai.backrow_removal import critical_sweep_value, HEAVY_STORM
from ai.early_fusion import borrowed_fusion_wait

OX=Card(5053103,1700,1000,4)
SANGAN=Card(26202165,1500,600,3)
INV=Card(INVITATION,1500,1800,5)
RAT=Card(549481,500,2000,4)
WING=Card(87796900,1200,1000,4)
J=Card(30113682,2200,1500,5)
LA=Card(97590747,1800,1000,4)
MH=Card(68516705,2600,1550,4)
DISK=Card(76446915,1350,1000,4)
F=Card(94905343,2000,1700,6)
S=Card(HEAVY_STORM,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,6,
        card_types=tuple((c.code,0x21) for c in (OX,SANGAN,INV,RAT,WING,J,LA,MH,DISK))+
        ((S.code,2),(65169794,0x40002),(ROBBIN,0x20004),(JAMMER,4),(SEVEN,4))),**kw)

class FollowupReview(unittest.TestCase):
    def test_sweep_not_needed_for_available_normal(self):
        v=view(hand=(OX,S),normal_available=True,battle_available=True,own_backrow=(57728570,),
               opposing=(Monster(0,SANGAN,True,True),),opposing_backrow=(65169794,),
               equip_links=((True,True,0,65169794),))
        self.assertLess(critical_sweep_value(HEAVY_STORM,v),0)
    def test_cheap_wall(self):
        v=view(own=(Monster(0,WING,True,True),),opposing=(Monster(0,OX,True,True),),
               hand=(INV,RAT),normal_available=True)
        self.assertFalse(tribute_groups(INV,v,defensive=True))
    def test_invitation_lock_below_2000(self):
        m=Monster(0,WING,True,True)
        v=view(own=(m,),opposing=(Monster(0,OX,True,True),),hand=(INV,),normal_available=True)
        self.assertFalse(invitation_material(v,m))
        self.assertFalse(tribute_groups(INV,v))
    def test_discard_after_clearing_wall(self):
        v=view(life=2500,opposing_hand_count=2,own=(Monster(0,J,True,True),Monster(1,LA,True,True),Monster(2,DISK,True,True)),
               opposing=(Monster(0,replace(MH,attack=1300),True,False),),
               own_face_up_backrow=(ROBBIN,),battle_available=True)
        self.assertGreaterEqual(guaranteed_discard_capacity(v),2)
        self.assertLess(hand_disruption_value(v,DELINQUENT_DUO),0)
    def test_paid_counter_for_paid_hand_spell(self):
        v=view(life=2400,chain_code=JAMMER,chain_sources=((False,8,0,17375316),(True,8,0,JAMMER)))
        self.assertFalse(counter_worth(SEVEN,v))
        self.assertTrue(counter_worth(SEVEN,replace(v,chain_sources=((False,8,0,12580477),(True,8,0,JAMMER)))))
    def test_borrowed_attack_before_fusion(self):
        v=view(own=(Monster(0,MH,True,True),),opposing=(Monster(0,LA,True,True),),
               stolen_slots=(0,),hand=(OX,),battle_available=True)
        future=replace(v,own=(Monster(0,F,True,True),),stolen_slots=())
        self.assertTrue(borrowed_fusion_wait(v,(845,F,(("f",0,MH),("h",0,OX)),future)))

if __name__=="__main__":unittest.main()

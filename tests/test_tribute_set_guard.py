import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.early_rules import tribute_groups, material_cost
from ai.decks.yugi_set1 import summon_policy

V=Card(14898066,2900,1200,4)
I=Card(52675689,1500,1800,5)
E=Card(50259460,1100,900,3)
W=Card(12345,500,500,4)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,4,
        card_types=((V.code,0x11),(I.code,0x21),(E.code,0x21),(W.code,0x11))),**kw)

class DefensiveTributeGuard(unittest.TestCase):
    def test_keep_stronger_equipped_attacker(self):
        v=view(own=(Monster(0,V,True,True),),opposing=(Monster(0,E,True,True),),
               hand=(I,),normal_available=True,equip_links=((False,False,0,40619825),))
        self.assertFalse(tribute_groups(I,v,defensive=True))
        self.assertLess(summon_policy(Choice(0,"set_monster",I),v,(),200,{},{}),0)
    def test_weak_material_for_real_wall(self):
        v=view(own=(Monster(0,W,True,True),),opposing=(Monster(0,E,True,True),),
               hand=(I,),normal_available=True)
        self.assertTrue(tribute_groups(I,v,defensive=True))
    def test_lower_atk_material_not_worth_wall_when_ahead(self):
        ox=Card(5053103,1700,1000,4)
        gadget=Card(86281779,1800,2000,6)
        sword=Card(50005633,1000,1600,6)
        v=view(own=(Monster(0,ox,True,True),),opposing=(Monster(0,sword,True,True),),
               hand=(gadget,),normal_available=True,battle_available=True)
        self.assertFalse(tribute_groups(gadget,v,defensive=True))
    def test_borrowed_body_not_permanent(self):
        v=view(own=(Monster(0,V,True,True),),opposing=(Monster(0,E,True,True),),
               stolen_slots=(0,),hand=(I,),normal_available=True)
        self.assertTrue(tribute_groups(I,v,defensive=True))
        permanent=replace(v,equipped_control_slots=(0,))
        self.assertFalse(tribute_groups(I,permanent,defensive=True))
        self.assertGreater(material_cost(v.own[0],permanent),0)

if __name__=="__main__":unittest.main()

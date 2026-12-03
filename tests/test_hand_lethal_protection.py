import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation
from ai.kaiba_hand import hand_target_rank, CONFISCATION, FORCEFUL_SENTRY
from ai.early_rules import KURIBOH

class HandLethalProtection(unittest.TestCase):
    def test_known_hand_protection_before_visible_lethal(self):
        a=Card(89631139,3000,2500,8)
        k=Card(KURIBOH,300,200,1)
        g=Card(44330098,2700,2500,7)
        p=Card(24094653,0,0,0)
        v=Observation((Monster(0,a,True,True),),(),(),3,2000,1500,6,battle_available=True,
                      card_types=((a.code,0x11),(k.code,0x21),(g.code,0x21),(p.code,2)))
        for source in (CONFISCATION,FORCEFUL_SENTRY):
            self.assertGreater(hand_target_rank(k,v,(k,g,p),source),hand_target_rank(p,v,(k,g,p),source))
            self.assertGreater(hand_target_rank(g,v,(k,g,p),source),hand_target_rank(p,v,(k,g,p),source))
            blocked=replace(v,opposing_backrow=(None,))
            self.assertLess(hand_target_rank(g,blocked,(k,g,p),source),hand_target_rank(k,blocked,(k,g,p),source))

if __name__=="__main__":unittest.main()

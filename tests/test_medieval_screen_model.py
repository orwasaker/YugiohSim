import unittest
from medieval_screen_model import sample, similar, role_matches, same_battle

class ScreenModelTests(unittest.TestCase):
    def frame(self, color):
        return 64,40,bytes([*color,0])*64*40
    def test_role(self):
        a,b=self.frame([10,30,50]),self.frame([160,120,90])
        rect=[0,0,64,40]
        profiles={side:{"size":[64,40],"marker_rect":rect,"marker":sample(frame,rect)}
                  for side,frame in (("attacker",a),("defender",b))}
        self.assertEqual(role_matches(a,profiles),["attacker"])
        self.assertEqual(role_matches(b,profiles),["defender"])
    def test_changed_battle(self):
        a,b=self.frame([10,30,50]),self.frame([160,120,90])
        rect=[0,0,64,40]
        identity=sample(a,rect,64,40)
        self.assertTrue(same_battle(a,{"size":[64,40],"panel_rect":rect},identity))
        self.assertFalse(same_battle(b,{"size":[64,40],"panel_rect":rect},identity))

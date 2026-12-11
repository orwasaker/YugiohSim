import tempfile
import unittest
from pathlib import Path
import json
from medieval_bridge import begin, command_for, result_for

class MedievalBridgeTests(unittest.TestCase):
    def test_outcomes(self):
        for side, outcome, expected in (
            ("attacker", "WIN", "attacker"),
            ("attacker", "LOSS", "defender"),
            ("defender", "WIN", "defender"),
            ("defender", "LOSS", "attacker"),
        ):
            self.assertEqual(command_for(side, outcome), "auto_win " + expected)
        with self.assertRaises(ValueError):
            command_for("attacker", "DRAW")
    def test_unique_and_validated_result(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            request = begin(root, "attacker")
            with self.assertRaises(FileExistsError):
                begin(root, "defender")
            self.assertIsNone(result_for(root, request))
            path = root / ("result-" + request["id"] + ".json")
            for bad in ({"version":1,"id":"old","outcome":"WIN"}, {"version":1,"id":request["id"],"outcome":"DRAW"}):
                path.write_text(json.dumps(bad))
                self.assertIsNone(result_for(root, request))
            path.write_text(json.dumps({"version":1,"id":request["id"],"outcome":"WIN"}))
            self.assertEqual(result_for(root, request), "WIN")
if __name__ == "__main__":
    unittest.main()

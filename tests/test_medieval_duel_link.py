import json
import os
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path
from medieval_bridge import begin, result_for, root_dir
from medieval_duel_link import DuelLink, bridge_root

class DuelLinkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.request = begin(self.root, "attacker")
        self.link = DuelLink(self.root)

    def events(self):
        return [json.loads(p.read_text())["event"] for p in sorted(self.root.glob("event-*.json"))]

    def test_workspace_path_ignores_environment_overrides(self):
        expected = Path(__file__).resolve().parents[1] / ".runtime" / "appdata" / "YugiohSimBridge"
        with patch.dict(os.environ, {"LOCALAPPDATA": "C:/Users/Test/AppData/Local"}):
            self.assertEqual(root_dir(), expected)
        with patch.dict(os.environ, {"LOCALAPPDATA": "C:/OtherRuntime/appdata"}):
            self.assertEqual(bridge_root(), expected)

    def test_win(self):
        self.link.started("start")
        self.assertEqual(self.events(), ["STARTED"])
        self.link.observe({"winner": 0})
        self.link.observe({"winner": 0})
        self.assertEqual(self.events(), ["STARTED", "FINISHED"])
        self.assertEqual(result_for(self.root, self.request), "WIN")

    def test_draw_rematch_loss(self):
        self.link.started("start")
        self.link.observe({"winner": None})
        self.assertIsNone(result_for(self.root, self.request))
        self.link.started("rematch")
        self.link.observe({"winner": 1, "surrendered": True})
        self.assertEqual(self.events(), ["STARTED", "DRAW", "STARTED", "FINISHED"])
        self.assertEqual(result_for(self.root, self.request), "LOSS")

    def test_abandon(self):
        self.link.started("start")
        self.link.abandon("menu")
        self.link.observe({"winner": 0})
        self.assertEqual(self.events(), ["STARTED", "ABANDONED"])
        self.assertIsNone(result_for(self.root, self.request))

    def test_replaced_request(self):
        self.link.started("start")
        (self.root / "request.json").unlink()
        new = begin(self.root, "defender")
        self.link.observe({"winner": 0})
        self.assertIsNone(result_for(self.root, new))
        self.assertIsNone(result_for(self.root, self.request))

    def test_no_request(self):
        (self.root / "request.json").unlink()
        self.link.started("start")
        self.link.observe({"winner": 0})
        self.assertEqual(self.events(), [])

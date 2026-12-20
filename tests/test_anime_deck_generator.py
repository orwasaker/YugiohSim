import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from anime_deck_generator import CardIndex, build_entry, generate
from engine.deck_storage import read_entries
from engine.ydke_decks import validate_deck


class AnimeGeneratorTest(unittest.TestCase):
    def setUp(self):
        def card(code, name, type, ot=3, alias=0):
            return SimpleNamespace(code=code, name=name, type=type, ot=ot, alias=alias,
                                   script_name=f"c{code}.lua")
        self.resources = SimpleNamespace(cards={
            1: card(1, "Blue-Eyes White Dragon", 0x11),
            2: card(2, "Dark Magician", 0x11),
            3: card(3, "Blue-Eyes Ultimate Dragon", 0x41),
            4: card(4, "Blue-Eyes White Dragon (Anime)", 0x21, 4),
            5: card(5, "Test Token", 0x4011),
        }, script_bytes=lambda name: b"script")

    def test_lookup(self):
        index = CardIndex(self.resources)
        self.assertEqual(index.candidates("BLUE–EYES WHITE DRAGON"), [1, 4])
        self.assertEqual(index.candidates("Blue-Eyes White Dragon (Anime)"), [4])
        self.assertEqual(index.candidates("Test Token"), [])
        self.assertEqual(index.candidates("does not exist"), [])

    def test_short_decks_and_extra(self):
        entry = build_entry("Test Duel", [1, 2, 1, 3], self.resources)
        self.assertEqual(entry["main"], [1]*3 + [2]*3)
        self.assertEqual(entry["extra"], [3]*3)
        with self.assertRaises(ValueError):
            validate_deck([entry["main"], entry["extra"], []], self.resources)

    def test_paste_and_read_saved_file(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("builtins.input", side_effect=[
                "Test Duel", "Dark Magician", "Blue-Eyes White Dragon",
                "Blue-Eyes Ultimate Dragon", "", ""]):
                path = generate(self.resources, root)
            self.assertTrue(path.is_file())
            entry = next(iter(read_entries(Path(root)).values()))
            self.assertTrue(entry["anime_deck"])
            self.assertEqual(len(entry["main"]), 6)
            self.assertEqual(len(entry["extra"]), 3)


if __name__ == "__main__":
    unittest.main()

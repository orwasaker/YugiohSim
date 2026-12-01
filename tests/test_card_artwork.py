import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from engine.card_artwork import ArtworkLibrary


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.reference, self.installed = root / "reference", root / "installed"
        self.reference.mkdir()
        self.installed.mkdir()
        self.prefs = root / "prefs.json"
        self.cards = {100: SimpleNamespace(name="Example", type=17, alias=0),
                      101: SimpleNamespace(name="Example", type=17, alias=100),
                      102: SimpleNamespace(name="Different", type=17, alias=100)}
        (self.installed / "100.jpg").write_bytes(b"first")
        (self.installed / "101.jpg").write_bytes(b"second")
        (self.reference / "101.png").write_bytes(b"second")
        (self.installed / "102.jpg").write_bytes(b"unrelated")

    def library(self):
        return ArtworkLibrary(self.cards, self.reference, self.installed, preferences=self.prefs)

    def test_group_variants_and_ignore_duplicates(self):
        gallery = self.library().catalog(lambda code: f"default-{code}")
        self.assertEqual(len(gallery), 1)
        self.assertEqual(gallery[0]["name"], "Example")
        self.assertEqual(len(gallery[0]["variants"]), 2)
        self.assertEqual(gallery[0]["default_image"], "default-100")

    def test_preference_applies_to_all_passcodes_and_survives_restart(self):
        library = self.library()
        entry = library.catalog(str)[0]
        library.select(entry["key"], "1:101.jpg")
        restored = self.library()
        self.assertEqual(restored.selected_path(100), self.installed / "101.jpg")
        self.assertEqual(restored.selected_path(101), self.installed / "101.jpg")
        self.assertIsNone(restored.selected_path(102))
        restored.select(entry["key"], "")
        self.assertIsNone(self.library().selected_path(100))

    def test_invalid_or_missing_artwork_does_not_override(self):
        library = self.library()
        key = library.keys[100]
        with self.assertRaises(ValueError):
            library.select(key, "1:102.jpg")
        with self.assertRaises(ValueError):
            library.select(key, "0:../private.jpg")
        library.select(key, "1:101.jpg")
        (self.installed / "101.jpg").unlink()
        self.assertIsNone(library.selected_path(100))

"""Regression coverage for overwriting a file-backed deck without duplication."""
import base64
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from engine.deck_storage import read_entries, save_entry
from engine import ydke_decks


def ydke(main, extra=(), side=()):
    return "ydke://" + "!".join(base64.b64encode(
        struct.pack("<" + "I" * len(cards), *cards)).decode("ascii")
        for cards in (main, extra, side)) + "!"


class DeckOverwriteTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "WC 2004" / "Example.json"
        self.key = "ydke_wc_example"
        self.entry = dict(id=self.key, kind="imported", name="Example",
                          description="Keep metadata", main=[101]*40, extra=[], side=[])
        save_entry(self.path, self.entry)
        self.resources = SimpleNamespace(cards={
            101: SimpleNamespace(type=17, name="Monster A", script_name="c101.lua"),
            102: SimpleNamespace(type=17, name="Monster B", script_name="c102.lua"),
            103: SimpleNamespace(type=65, name="Fusion", script_name="c103.lua"),
        }, script_bytes=lambda name: b"test")
        self.addCleanup(ydke_decks.IMPORTED.clear)
        self.root_patch = patch.object(ydke_decks, "DECK_ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.migrate = patch.object(ydke_decks, "migrate_legacy_library")
        self.migrate.start()
        self.addCleanup(self.migrate.stop)

    def test_update_same_file_and_id_and_sections(self):
        main = [101]*39 + [102]
        self.assertEqual(ydke_decks.overwrite_deck(self.key,
            ydke(main, [103], [102]), self.resources), self.key)
        entry = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(entry, {**self.entry, "main": main, "extra": [103], "side": [102]})
        self.assertEqual(list(self.root.rglob("*.json")), [self.path])
        self.assertEqual(ydke_decks.IMPORTED[self.key]["main"], main)
        self.assertEqual(ydke_decks.IMPORTED[self.key]["folder"], ["WC 2004"])

    def test_invalid_deck_leaves_original_unchanged(self):
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            ydke_decks.overwrite_deck(self.key, ydke([102]*39), self.resources)
        self.assertEqual(self.path.read_bytes(), original)

    def test_generated_deck_cannot_overwrite_unrelated_file(self):
        with self.assertRaises(ValueError):
            ydke_decks.overwrite_deck("attack", ydke([102]*40), self.resources)
        self.assertEqual(list(self.root.rglob("*.json")), [self.path])

    def test_builtin_deck_keeps_kind(self):
        key = "kaiba_example"
        path = self.root / "Kaiba" / "Example.json"
        save_entry(path, {**self.entry, "id": key, "kind": "kaiba"})
        ydke_decks.overwrite_deck(key, ydke([102]*40), self.resources)
        entry = read_entries(self.root)[key]
        self.assertEqual(entry["kind"], "kaiba")
        self.assertEqual(entry["folder"], ["Kaiba"])
        self.assertEqual(entry["main"], [102]*40)
        self.assertNotIn(key, ydke_decks.IMPORTED)

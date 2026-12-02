import unittest
from types import SimpleNamespace
from unittest.mock import patch

from engine.playable import deck_view


class DeckViewerTests(unittest.TestCase):
    def test_imported_deck_preserves_copies_and_sections(self):
        def card(code, flags):
            return SimpleNamespace(name=str(code), description="text", type=flags,
                                   race=1, attack=1000, defense=500, level=4)
        resources = SimpleNamespace(cards={1: card(1, 1), 2: card(2, 2), 3: card(3, 0x41)},
                                    card_image=lambda code: f"{code}.png",
                                    artwork=SimpleNamespace(selected_path=lambda code: None))
        entry = {"name": "Example", "main": [2, 1, 2, 99], "extra": [3], "side": [1]}
        with patch.dict("engine.playable.IMPORTED", {"ydke_test": entry}):
            view = deck_view(resources, "ydke_test")
        self.assertEqual([c["id"] for c in view["main"]], [1, 2, 2, 99])
        self.assertEqual([c["id"] for c in view["extra"]], [3])
        self.assertEqual(view["main"][0]["image"], "1.png")
        self.assertEqual(view["main"][-1]["image"], "")
        self.assertEqual(entry["main"], [2, 1, 2, 99])

    def test_unknown_deck(self):
        with self.assertRaises(ValueError):
            deck_view(None, "nonexistent_deck")


if __name__ == "__main__":
    unittest.main()

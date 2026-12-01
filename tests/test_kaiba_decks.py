"""Regression coverage for the four PoC decks with an unavailable Barrel Dragon ID."""
import unittest
from engine.kaiba_decks import KAIBA_DECKS


class KaibaDeckTests(unittest.TestCase):
    def test_barrel_dragon_uses_standard_passcode(self):
        expected = {"kaiba_dragon": 2, "kaiba_k": 1, "kaiba_kk": 2, "kaiba_kkk": 2}
        actual = {}
        for key, (_, _, main, extra) in KAIBA_DECKS.items():
            self.assertNotIn(81480461, main + extra)
            self.assertEqual(len(main), 40)
            if 81480460 in main:
                actual[key] = main.count(81480460)
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()

"""Regression coverage for the imported Kaiba decks."""
import unittest
from engine.kaiba_decks import KAIBA_DECKS


class KaibaDeckTests(unittest.TestCase):
    def test_floodgate_stress_deck(self):
        main=KAIBA_DECKS["kaiba_floodgate"][2]
        self.assertEqual(len(main),40)
        self.assertEqual(main.count(58921041),3)
        for code in (61740673,51452091,77585513,84636823,82732705,60082869):
            self.assertIn(code,main)

    def test_barrel_dragon_uses_standard_passcode(self):
        expected = {
            "kaiba_dragon": 2, "kaiba_k": 1, "kaiba_kk": 2, "kaiba_kkk": 2,
            "kaiba_yk_kk": 1, "kaiba_yk_kkk": 2,
        }
        actual = {}
        for key, (_, _, main, extra) in KAIBA_DECKS.items():
            self.assertNotIn(81480461, main + extra)
            self.assertEqual(len(main), 40)
            if 81480460 in main:
                actual[key] = main.count(81480460)
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()

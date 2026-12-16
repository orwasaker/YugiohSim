from contextlib import closing
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from engine import wc2004


class WC2004ProgressionTests(unittest.TestCase):
    def setUp(self):
        work = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(wc2004, "RECORDS", Path(work) / "wc2004.sqlite3"))
        spells = {18144506, 15259703}
        keys = set(wc2004.REQUIRED_GAME_IDS)
        self.resources = SimpleNamespace(cards={
            code: SimpleNamespace(type=2 if code in spells else 1, name=str(code))
            for code in keys | {1}
        })

    def wins(self, keys, count):
        with wc2004.database() as db:
            db.executemany("INSERT OR REPLACE INTO records VALUES (?, ?, 0, 0)",
                           ((key, count) for key in keys))

    def collect(self, ids):
        with wc2004.database() as db:
            db.executemany("INSERT INTO trunk VALUES (?)", ((card,) for card in ids))

    def progress(self):
        with wc2004.database() as db:
            return wc2004.Progress(db)

    def test_existing_records_and_booster_rewards(self):
        with closing(sqlite3.connect(wc2004.RECORDS)) as db, db:
            db.execute("CREATE TABLE records (duelist TEXT PRIMARY KEY, wins, losses, draws)")
            db.execute("INSERT INTO records VALUES ('tea', 1, 2, 3)")
        progress = self.progress()
        self.assertEqual(progress.records["tea"], (1, 2, 3))
        self.assertEqual(len(progress.trunk), 120)
        self.assertEqual(self.progress().trunk, progress.trunk)
        self.assertEqual(progress.rewards, 1)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            wc2004.open_booster("jinzo", self.resources)
        self.assertEqual(len(wc2004.open_booster("blue_eyes", self.resources)), 5)
        self.assertEqual(self.progress().rewards, 0)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            wc2004.open_booster("blue_eyes", self.resources)

    def test_pack_thresholds_are_distinct_and_require_all_level_one_wins(self):
        self.wins(wc2004.LEVELS[1], 3)
        self.wins(("tea",), 2)
        for key, (pack_id, required) in wc2004.PACK_REQUIREMENTS.items():
            with self.subTest(key=key):
                pack = wc2004.PACKS[pack_id]
                cards = pack["common"] + pack["rare"]
                with wc2004.database() as db:
                    db.execute("DELETE FROM trunk")
                self.collect(cards[:required - 1] + [cards[0]] * 3)
                self.assertIn("Level 1", self.progress().locked_reason(key, self.resources))
                self.wins(("tea",), 3)
                self.assertIn(f"{required - 1}/{required}", self.progress().locked_reason(key, self.resources))
                self.collect([cards[required - 1]])
                self.assertEqual(wc2004.choose_opponent(key, [1], self.resources), key)
                self.wins(("tea",), 2)

    def test_key_cards_and_ishizu_remain_deck_restricted_until_ten_wins(self):
        self.wins(wc2004.LEVELS[2], 5)
        self.wins(wc2004.GHOULS, 10)
        with wc2004.database() as db:
            db.execute("DELETE FROM trunk")
        for key, codes in wc2004.TRUNK_REQUIREMENTS.items():
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "Trunk"):
                    wc2004.choose_opponent(key, [1], self.resources)
                self.collect([min(wc2004.REQUIRED_GAME_IDS[code]) for code in codes])
                with self.assertRaisesRegex(ValueError, "Remove"):
                    wc2004.choose_opponent(key, [codes[0]], self.resources)
                self.assertEqual(wc2004.choose_opponent(key, [1], self.resources), key)
                self.wins((key,), 10)
                self.assertEqual(wc2004.choose_opponent(key, [codes[0]], self.resources), key)
        with self.assertRaisesRegex(ValueError, "only monsters"):
            wc2004.choose_opponent("ishizu", [18144506], self.resources)
        self.wins(("ishizu",), 10)
        self.assertEqual(wc2004.choose_opponent("ishizu", [18144506], self.resources), "ishizu")

    def test_deck_restriction_stays_local_to_the_deck(self):
        self.wins(wc2004.GHOULS, 10)
        decks = [
            {"id": wc2004.ROSTER["ishizu"]["deck"], "opponent_allowed": True},
            {"id": "test_deck", "opponent_allowed": True},
        ]
        result = wc2004.catalog(decks, self.resources,
                               lambda deck: [18144506] if deck == "test_deck" else [1])
        ishizu = next(entry for entry in result["wc2004"] if entry["id"] == "ishizu")
        self.assertTrue(ishizu["available"])
        self.assertEqual(set(ishizu["blocked_decks"]), {"test_deck"})

    def test_ghouls_reset_on_loss_and_become_selectable_after_marik(self):
        self.wins(wc2004.LEVELS[3], 7)
        first = wc2004.choose_opponent("ghouls", [1], self.resources)
        wc2004.record_result(first, 0)
        self.assertNotEqual(wc2004.choose_opponent("ghouls", [1], self.resources), first)
        wc2004.record_result(first, 1)
        self.assertFalse(self.progress().ghoul_streak())
        beaten = set()
        for _ in wc2004.GHOULS:
            ghoul = wc2004.choose_opponent("ghouls", [1], self.resources)
            self.assertNotIn(ghoul, beaten)
            beaten.add(ghoul)
            wc2004.record_result(ghoul, 0)
        self.assertEqual(wc2004.choose_opponent("marik", [1], self.resources), "marik")
        with self.assertRaisesRegex(ValueError, "Defeat Marik"):
            wc2004.choose_opponent(first, [1], self.resources)
        wc2004.record_result("marik", 0)
        self.assertEqual(wc2004.choose_opponent(first, [1], self.resources), first)
        with self.assertRaisesRegex(ValueError, "individually"):
            wc2004.choose_opponent("ghouls", [1], self.resources)

    def test_secret_duelist_interrupts_the_fourth_challenge_and_needs_a_win(self):
        self.wins(wc2004.GHOULS, 10)
        self.wins(wc2004.LEVELS[5], 15)
        self.wins(("bakura", "mai", "joey"), 10)
        for secret, triggers in wc2004.SECRET_CHALLENGERS.items():
            with self.subTest(secret=secret):
                source = triggers[0]
                for index in range(3):
                    wc2004.record_result(triggers[index % len(triggers)], 0)
                self.assertEqual(wc2004.choose_opponent(source, [1], self.resources), secret)
                wc2004.record_result(secret, 1)
                with self.assertRaisesRegex(ValueError, "consecutive"):
                    wc2004.choose_opponent(secret, [1], self.resources)
                wc2004.record_result(secret, 0)
                self.assertEqual(wc2004.choose_opponent(secret, [1], self.resources), secret)

"""Random WC 2004 deck constraints without network or EDOPro dependencies."""
from collections import Counter
from dataclasses import dataclass
from random import Random
import unittest

from engine.wc2004_random import (generate_sections, load_catalog, resolve_pool,
                                  category, normal_name, ID_MAP, EXTRA_TYPES)


@dataclass(frozen=True)
class Card:
    code: int
    name: str
    type: int
    level: int = 0
    alias: int = 0
    ot: int = 3

    @property
    def script_name(self):
        return f"c{self.code}.lua"


class Resources:
    def __init__(self, cards):
        self.cards = {c.code: c for c in cards}

    def script_bytes(self, name):
        return b"-- test script"


class RandomDeckTests(unittest.TestCase):
    def setUp(self):
        self.pool = tuple(
            Card(i, f"Card {i}", flags, level)
            for start, count, flags, level in (
                (100, 100, 17, 4), (200, 30, 17, 6),
                (300, 20, 129, 4), (400, 50, 2, 0),
                (500, 50, 4, 0), (600, 25, 65, 5))
            for i in range(start, start + count)
        )
        self.cards = {c.code: c for c in self.pool}

    def test_many_seeded_decks_are_balanced(self):
        sizes = set()
        extras = set()
        rituals = False
        for seed in range(500):
            main, extra, side, (m, s, t) = generate_sections(self.pool, Random(seed))
            sizes.add(len(main))
            extras.add(len(extra))
            self.assertTrue(45 <= len(main) <= 50)
            self.assertTrue(0 <= len(extra) <= 15)
            self.assertEqual(side, [])
            self.assertTrue(23 <= m <= 28 and 11 <= s <= 15 and 7 <= t <= 12)
            self.assertEqual(Counter(category(self.cards[c]) for c in main),
                             {"monster": m, "spell": s, "trap": t})
            self.assertTrue(all(not self.cards[c].type & EXTRA_TYPES for c in main))
            self.assertTrue(all(self.cards[c].type & EXTRA_TYPES for c in extra))
            self.assertLessEqual(max(Counter(main+extra).values()), 3)
            self.assertGreaterEqual(sum(self.cards[c].type & 1 != 0 and
                self.cards[c].level <= 4 and not self.cards[c].type & 0x80 for c in main), 16)
            rituals |= any(self.cards[c].type & 0x80 for c in main)
        self.assertEqual(sizes, set(range(45, 51)))
        self.assertEqual(extras, set(range(16)))
        self.assertTrue(rituals)

    def test_bundled_catalog_is_complete(self):
        ids = load_catalog()
        self.assertEqual(len(ids), 1138)
        self.assertEqual(len(set(ids)), 1138)
        self.assertEqual(set(map(str, ids)), set(ID_MAP))
        self.assertEqual(ids[0], 4007)
        self.assertEqual(ids[-1], 5695)
        self.assertEqual(ids[835], 4943)
        self.assertTrue(all(ID_MAP[str(cid)] for cid in ids))

    def test_trunk_generator_uses_only_owned_copies_and_feasible_ratios(self):
        copies = Counter(range(100, 119))
        copies.update(range(200, 204))
        copies.update(range(400, 411))
        copies.update(range(500, 511))
        copies[600] = 2
        for seed in range(25):
            main, extra, side, ratio = generate_sections(self.pool, Random(seed), copies=copies)
            self.assertEqual(ratio, (23, 11, 11))
            self.assertEqual(len(main), 45)
            self.assertEqual(side, [])
            self.assertLessEqual(Counter(main + extra), copies)

    def test_trunk_generator_can_use_a_starter_trunk_without_traps(self):
        copies = Counter(range(100, 145))
        copies.update(range(400, 421))
        main, extra, _, ratio = generate_sections(self.pool, Random(0), copies=copies)
        counts = Counter(category(self.cards[code]) for code in main)
        self.assertEqual(ratio, (counts["monster"], counts["spell"], 0))
        self.assertGreaterEqual(counts["spell"], 11)
        self.assertTrue(45 <= len(main) <= 50)
        self.assertLessEqual(Counter(main + extra), copies)

    def test_trunk_generator_reports_too_few_cards(self):
        with self.assertRaisesRegex(ValueError, "your WC 2004 Trunk"):
            generate_sections(self.pool, Random(0), copies={100: 1})

    def test_pool_excludes_non_wc_cards_and_deduplicates_artworks(self):
        canonical = Card(89631139, "Blue-Eyes White Dragon", 17, 8)
        alternate = Card(89631140, "Blue-Eyes White Dragon", 17, 8, 89631139)
        modern = Card(999, "Modern unrelated card", 17, 4)
        resources = Resources((canonical, alternate, modern))
        pool, missing = resolve_pool((4007, 4007), resources)
        self.assertEqual(pool, (canonical,))
        self.assertEqual(missing, ())
        self.assertIn(89631140, ID_MAP["4007"])

    def test_alternate_game_numbers_share_card_identity(self):
        magician = Card(46986414, "Dark Magician", 17, 7)
        poly = Card(24094653, "Polymerization", 2)
        pool, missing = resolve_pool((4041, 5165, 4837, 4867),
                                     Resources((magician, poly)))
        self.assertEqual(set(pool), {magician, poly})
        self.assertEqual(missing, ())

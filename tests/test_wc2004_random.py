"""Random WC 2004 deck constraints without network or EDOPro dependencies."""
from collections import Counter
from dataclasses import dataclass
from random import Random
import unittest

from engine.wc2004_random import (generate_sections, parse_catalog, resolve_pool,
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

    def test_parser_requires_all_numbered_entries(self):
        html = "<table>" + "".join(
            f"<tr><td>{i:04d}</td><td>{4006+i}</td><td><a>Card {i}</a></td><td>Monster</td></tr>"
            for i in range(1, 1139)
        ) + "</table>"
        rows = parse_catalog(html)
        self.assertEqual(len(rows), 1138)
        self.assertEqual(rows[0], (1, 4007, "Card 1", "monster"))
        with self.assertRaises(ValueError):
            parse_catalog("<html>Unavailable</html>")

    def test_pool_excludes_non_wc_cards_and_deduplicates_artworks(self):
        canonical = Card(89631139, "Blue-Eyes White Dragon", 17, 8)
        alternate = Card(89631140, "Blue-Eyes White Dragon", 17, 8, 89631139)
        modern = Card(999, "Modern unrelated card", 17, 4)
        resources = Resources((canonical, alternate, modern))
        rows = [(1, 4007, canonical.name, "monster"),
                (2, 4007, canonical.name + " (alternate artwork)", "monster")]
        pool, missing = resolve_pool(rows, resources)
        self.assertEqual(pool, (canonical,))
        self.assertEqual(missing, ())
        self.assertIn(89631140, ID_MAP["4007"])

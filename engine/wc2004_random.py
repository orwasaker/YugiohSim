"""Random WC 2004 decks from the exact game catalogue, cached locally.

The game's 1138 numbered entries include two alternate artworks. Resolve
their Konami database IDs against the installed EDOPro catalogue rather
than admitting arbitrary cards by release date or ID range.
"""
from collections import defaultdict
from functools import lru_cache
from html.parser import HTMLParser
import json
from pathlib import Path
from random import SystemRandom
import re
import unicodedata
from urllib.request import Request, urlopen
from urllib.error import URLError

from .deck_storage import DECK_ROOT, save_entry
from .wc2004 import RECORDS
from .ydke_decks import EXTRA_TYPES, validate_deck

CATALOG_URL = "https://yugipedia.com/index.php?title=List_of_Yu-Gi-Oh!_World_Championship_Tournament_2004_cards&oldid=6010195"
CACHE = RECORDS.with_name("wc2004_card_pool.json")
LOCAL_HTML = CACHE.with_suffix(".html")
DECK_ID = "ydke_wc2004_random"
DECK_FILE = DECK_ROOT / "WC 2004" / "Random Deck.json"
ID_MAP = json.loads(Path(__file__).with_name("wc2004_id_map.json").read_text(encoding="utf-8"))

class CatalogParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = {}
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
            self.cell = None
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            row = self.row
            if (len(row) >= 4 and re.fullmatch(r"[0-9]{1,4}", row[0])
                    and re.fullmatch(r"[0-9]{4,5}", row[1])
                    and row[3].casefold() in ("monster", "spell", "trap")):
                number, cid = int(row[0]), int(row[1])
                self.rows[number] = (number, cid, row[2], row[3].casefold())
            self.row = None
            self.cell = None

def validate_rows(rows):
    if (len(rows) != 1138 or {row[0] for row in rows} != set(range(1, 1139))
            or any(len(row) != 4 or type(row[1]) is not int or not row[2]
                   or row[3] not in ("monster", "spell", "trap") for row in rows)):
        raise ValueError("The WC 2004 card catalogue is incomplete (expected 1138 numbered entries).")
    return tuple(tuple(row) for row in rows)

def parse_catalog(html):
    parser = CatalogParser()
    parser.feed(html)
    return validate_rows([parser.rows[i] for i in sorted(parser.rows)])

def load_catalog():
    if CACHE.is_file():
        try:
            return validate_rows(json.loads(CACHE.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError, IndexError):
            pass
    try:
        if LOCAL_HTML.is_file():
            html = LOCAL_HTML.read_text(encoding="utf-8-sig")
        else:
            request = Request(CATALOG_URL, headers={
                "User-Agent": "YugiohSim/1.0 (WC2004 card list; one-time local cache)",
                "Accept": "text/html",
            })
            with urlopen(request, timeout=6) as response:
                raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError("The WC 2004 catalogue response was unexpectedly large.")
            html = raw.decode("utf-8", errors="replace")
        rows = parse_catalog(html)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        temp = CACHE.with_suffix(".json.tmp")
        temp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        temp.replace(CACHE)
        return rows
    except (OSError, URLError, ValueError, TypeError) as error:
        raise ValueError(
            "Could not initialize the exact WC 2004 card pool. "
            "Connect to the internet once and retry, or save the complete catalogue page as "
            f"{LOCAL_HTML}. No modern-card fallback was used. ({error})"
        ) from error

def normal_name(name):
    name = re.sub(r"\s*\[(?:[0-9]+|[a-z])\]\s*", "", name, flags=re.I)
    name = re.sub(r"\s*\(alternate (?:art|artwork)\)\s*$", "", name, flags=re.I)
    return "".join(ch for ch in unicodedata.normalize("NFKC", name).casefold() if ch.isalnum())

def category(card):
    if card.type & 1:
        return "monster"
    if card.type & 2:
        return "spell"
    if card.type & 4:
        return "trap"
    return ""

def usable(card, resources):
    if not category(card) or card.type & 0x4000 or getattr(card, "ot", 0) & 0x200:
        return False
    if card.type & 0x10 and not card.type & 0x1000000:
        return True
    # Match the existing import validator; an unimplemented card cannot
    # enter the duel even if it appeared in the original game.
    return bool(resources.script_bytes(card.script_name))

def resolve_pool(rows, resources):
    by_name = defaultdict(list)
    for card in resources.cards.values():
        by_name[normal_name(card.name)].append(card)
    chosen = {}
    missing = []
    for _, cid, name, kind in rows:
        wanted = normal_name(name)
        mapped = [resources.cards[code] for code in ID_MAP.get(str(cid), [])
                  if code in resources.cards]
        candidates = [c for c in by_name.get(wanted, []) if category(c) == kind]
        # Prefer exact names, and canonical playable cards over alternate
        # art/printings. The ID map covers renamed cards if necessary.
        def rank(c):
            return (bool(getattr(c, "ot", 0) & 0x4), bool(c.alias), c.code)
        candidates = sorted(candidates, key=rank) + sorted(
            (c for c in mapped if category(c) == kind and c not in candidates), key=rank)
        card = next((c for c in candidates if usable(c, resources)), None)
        if card is None:
            missing.append(name)
            continue
        # One card identity, even when the game lists alternate artworks.
        chosen.setdefault(normal_name(card.name), card)
    return tuple(sorted(chosen.values(), key=lambda c: c.code)), tuple(dict.fromkeys(missing))

@lru_cache(maxsize=1)
def installed_pool(resources):
    return resolve_pool(load_catalog(), resources)

def draw_capped(rng, cards, count):
    # Three physical copies of each card identity, sampled without
    # replacement. Most random decks naturally contain few duplicates.
    population = [c.code for c in cards for _ in range(3)]
    if count > len(population):
        raise ValueError("Not enough supported WC 2004 cards in a deck category.")
    return rng.sample(population, count)

def generate_sections(pool, rng=None):
    rng = rng if rng is not None else SystemRandom()
    total = rng.randint(45, 50)
    # Randomize the ratio, not just the individual cards. Enforce all
    # category bounds simultaneously rather than truncating a draw.
    options = [(m, s, total-m-s) for m in range(23, 29) for s in range(11, 16)
               if 7 <= total-m-s <= 12]
    m, s, t = rng.choice(options)
    monsters = [c for c in pool if category(c) == "monster" and not c.type & EXTRA_TYPES]
    low = [c for c in monsters if 1 <= (c.level & 0xff) <= 4 and not c.type & 0x80]
    high = [c for c in monsters if c not in low]
    spells = [c for c in pool if category(c) == "spell"]
    traps = [c for c in pool if category(c) == "trap"]
    extra = [c for c in pool if c.type & EXTRA_TYPES]
    # Keep a playable opening-hand foundation while allowing all
    # higher-level, Ritual and other special monsters into the pool.
    low_count = rng.randint(max(16, m-8), m-4)
    main = (draw_capped(rng, low, low_count) + draw_capped(rng, high, m-low_count)
            + draw_capped(rng, spells, s) + draw_capped(rng, traps, t))
    rng.shuffle(main)
    extra_cards = draw_capped(rng, extra, rng.randint(0, min(15, 3*len(extra))))
    return main, extra_cards, [], (m, s, t)

def generate_deck(resources):
    pool, missing = installed_pool(resources)
    main, extra, side, (m, s, t) = generate_sections(pool)
    validate_deck([main, extra, side], resources)
    description = f"Random WC 2004 · {m} Monsters / {s} Spells / {t} Traps"
    if missing:
        description += f" · {len(missing)} unavailable card identities skipped"
    entry = {"id": DECK_ID, "kind": "imported", "name": "WC 2004 · Random Deck",
             "description": description, "main": main, "extra": extra, "side": side}
    try:
        save_entry(DECK_FILE, entry)
    except OSError as error:
        raise ValueError(f"Unable to save the generated deck: {error}") from error
    return DECK_ID

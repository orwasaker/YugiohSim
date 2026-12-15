"""Offline random WC 2004 decks from the bundled game catalogue.

The catalogue contains all 1,138 numbered entries, including the two
alternate artworks. The passcode map uses the installed EDOPro database
to supply card types, levels and native script support.
"""
from functools import lru_cache
import json
from pathlib import Path
from random import SystemRandom
import unicodedata

from .deck_storage import DECK_ROOT, save_entry
from .ydke_decks import EXTRA_TYPES, validate_deck

DECK_ID = "ydke_wc2004_random"
DECK_FILE = DECK_ROOT / "WC 2004" / "Random Deck.json"
ID_MAP = json.loads(Path(__file__).with_name("wc2004_id_map.json").read_text(encoding="utf-8"))
CATALOG = Path(__file__).with_name("wc2004_card_pool.json")

def load_catalog():
    ids = json.loads(CATALOG.read_text(encoding="utf-8"))["ids"]
    if (len(ids) != 1138 or len(set(ids)) != 1138
            or any(type(cid) is not int or not ID_MAP.get(str(cid)) for cid in ids)
            or set(ID_MAP) != {str(cid) for cid in ids}):
        raise ValueError("The bundled WC 2004 catalogue is incomplete. Restore the repository files.")
    return tuple(ids)

def normal_name(name):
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
    return bool(resources.script_bytes(card.script_name))

def resolve_pool(ids, resources):
    chosen = {}
    missing = []
    for cid in ids:
        mapped = [resources.cards[code] for code in ID_MAP.get(str(cid), [])
                  if code in resources.cards]
        # Prefer standard cards over alternate art/alias entries. Never
        # expand the pool through a date cutoff or unrelated name match.
        candidates = sorted(mapped, key=lambda c: (
            bool(getattr(c, "ot", 0) & 0x4), bool(c.alias), c.code))
        card = next((c for c in candidates if usable(c, resources)), None)
        if card is None:
            missing.append(cid)
            continue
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

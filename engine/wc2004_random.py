"""Offline random WC 2004 decks from the bundled game catalogue.

The catalogue contains all 1,138 numbered entries, including the two
alternate artworks. The passcode map uses the installed EDOPro database
to supply card types, levels and native script support.
"""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
from random import SystemRandom
import unicodedata

from .deck_storage import DECK_ROOT, save_entry
from .ydke_decks import EXTRA_TYPES, validate_deck

DECK_ID = "ydke_wc2004_random"
DECK_FILE = DECK_ROOT / "WC 2004" / "Random Deck.json"
TRUNK_DECK_ID = "wc2004_random"
TRUNK_DECK_FILE = DECK_ROOT / "WC 2004" / "Trunk Decks" / "Random Trunk Deck.json"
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


def section_ratios(total):
    for monsters in range(23, 29):
        for spells in range(11, 16):
            traps = total - monsters - spells
            if 7 <= traps <= 12:
                yield monsters, spells, traps


def generate_sections(pool, rng=None, *, copies=None):
    rng = rng if rng is not None else SystemRandom()
    stock = {group: [] for group in ("low", "high", "spell", "trap", "extra")}
    for card in pool:
        group = category(card)
        if card.type & EXTRA_TYPES:
            group = "extra"
        elif group == "monster":
            group = "low" if 1 <= (card.level & 0xff) <= 4 and not card.type & 0x80 else "high"
        if group:
            count = 3 if copies is None else min(3, copies.get(card.code, 0))
            stock[group].extend([card.code] * count)
    low, high, spells, traps, extra = stock.values()

    # Choose only ratios that fit the available cards, while keeping the
    # original size ranges and minimum number of low-level monsters.
    options = {}
    for total in range(45, 51):
        recipes = []
        for m, s, t in section_ratios(total):
            low_min = max(16, m - 8, m - len(high))
            low_max = min(m - 4, len(low))
            if low_min <= low_max and s <= len(spells) and t <= len(traps):
                recipes.append((m, s, t, low_min, low_max))
        if recipes:
            options[total] = recipes
    if options:
        m, s, t, low_min, low_max = rng.choice(options[rng.choice(tuple(options))])
        low_count = rng.randint(low_min, low_max)
        main = (rng.sample(low, low_count) + rng.sample(high, m - low_count)
                + rng.sample(spells, s) + rng.sample(traps, t))
    elif copies is not None and len(low) + len(high) + len(spells) + len(traps) >= 45:
        main_stock = low + high + spells + traps
        total = rng.randint(45, min(50, len(main_stock)))
        m, s, t = rng.choice(tuple(section_ratios(total)))
        low_count = rng.randint(max(16, m - 8), m - 4)
        main = [code for cards, count in zip((low, high, spells, traps), (low_count, m - low_count, s, t))
                for code in rng.sample(cards, min(count, len(cards)))]
        remaining = list((Counter(main_stock) - Counter(main)).elements())
        main += rng.sample(remaining, total - len(main))
        categories = {card.code: category(card) for card in pool}
        main_counts = Counter(categories[code] for code in main)
        m, s, t = (main_counts[group] for group in ("monster", "spell", "trap"))
    else:
        source = "your WC 2004 Trunk" if copies is not None else "the WC 2004 card pool"
        raise ValueError(f"There are not enough playable cards in {source} to generate a 45–50 card deck.")
    rng.shuffle(main)
    extra_cards = rng.sample(extra, rng.randint(0, min(15, len(extra))))
    return main, extra_cards, [], (m, s, t)

def generate_deck(resources, *, copies=None):
    trunk_only = copies is not None
    if trunk_only:
        pool = tuple(resources.cards[code] for code in sorted(copies))
        missing = ()
    else:
        pool, missing = installed_pool(resources)
    main, extra, side, (m, s, t) = generate_sections(pool, copies=copies)
    validate_deck([main, extra, side], resources)
    key, path = (TRUNK_DECK_ID, TRUNK_DECK_FILE) if trunk_only else (DECK_ID, DECK_FILE)
    source = "Random WC 2004 Trunk" if trunk_only else "Random WC 2004"
    description = f"{source} · {m} Monsters / {s} Spells / {t} Traps"
    if missing:
        description += f" · {len(missing)} unavailable card identities skipped"
    entry = {"id": key, "kind": "wc2004" if trunk_only else "imported",
             "name": "WC 2004 · Random Trunk Deck" if trunk_only else "WC 2004 · Random Deck",
             "description": description, "main": main, "extra": extra, "side": side}
    try:
        save_entry(path, entry)
    except OSError as error:
        raise ValueError(f"Unable to save the generated deck: {error}") from error
    return key

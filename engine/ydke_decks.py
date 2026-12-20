"""Local YDKE deck library; no network access required."""
import base64
import binascii
import json
import os
import struct
import uuid
from collections import Counter
from pathlib import Path
import logging
import re
from .deck_storage import DECK_ROOT, read_entries, save_entry, is_anime_deck

LIBRARY_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YugiohSim" / "imported_decks.json"
IMPORTED = {}
EXTRA_TYPES = 0x40 | 0x2000 | 0x800000 | 0x4000000

def decode_ydke(link):
    link = link.strip()
    if not link.startswith("ydke://"):
        raise ValueError("Paste a YDKE link starting with ydke://.")
    parts = link[7:].split("!")
    if len(parts) != 4 or parts[-1]:
        raise ValueError("YDKE must contain Main, Extra and Side sections.")
    result = []
    for part in parts[:3]:
        try:
            raw = base64.b64decode(part, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid YDKE base64 data.") from None
        if len(raw) % 4:
            raise ValueError("Invalid YDKE card data length.")
        result.append([code for (code,) in struct.iter_unpack("<I", raw)])
    return result

def validate_deck(sections, resources, *, allow_short=False):
    main, extra, side = sections
    if not 0 <= len(main) <= 60 or len(extra) > 15 or len(side) > 15:
        raise ValueError("Deck allows 0–60 Main cards and at most 15 each in Extra and Side.")
    minimum = 6 if allow_short else 40
    if not minimum <= len(main) <= 60 or len(extra) > 15 or len(side) > 15:
        raise ValueError(f"Deck requires {minimum}–60 Main cards and at most 15 each in Extra and Side.")
    errors = []
    for code in set(main + extra + side):
        card = resources.cards.get(code)
        if card is None:
            errors.append(f"Unknown card ID {code}")
            continue
        if card.type & 0x4000:
            errors.append(f"Token cannot be imported: {card.name}")
        if (not card.type & 0x10 or card.type & 0x1000000) and not resources.script_bytes(card.script_name):
            errors.append(f"Missing script: {card.name} ({code})")
        if (code in main and card.type & EXTRA_TYPES) or (code in extra and not card.type & EXTRA_TYPES):
            errors.append(f"Wrong deck section: {card.name}")
    if errors:
        raise ValueError("; ".join(errors[:12]) + (f"; and {len(errors)-12} more" if len(errors)>12 else ""))

def migrate_legacy_library():
    """Migrate old imports once, leaving the original file as a backup."""
    marker=DECK_ROOT/".legacy_imports_migrated"
    if marker.exists() or not LIBRARY_PATH.exists():return
    try:
        entries=json.loads(LIBRARY_PATH.read_text(encoding="utf-8"))
        if not isinstance(entries,dict):raise ValueError("Invalid old library")
        existing=read_entries(DECK_ROOT)
        for key,entry in entries.items():
            if not isinstance(key,str) or not re.fullmatch(r"ydke_[a-fA-F0-9]+",key) or not isinstance(entry,dict):continue
            if key in existing:continue
            save_entry(DECK_ROOT/(key+".json"),{**entry,"id":key,"kind":"imported"})
        DECK_ROOT.mkdir(parents=True,exist_ok=True)
        marker.touch()
    except (OSError,ValueError,TypeError) as exc:
        logging.warning("Legacy deck migration not completed: %s",exc)

def load_library(resources):
    migrate_legacy_library()
    IMPORTED.clear()
    for key,entry in read_entries(DECK_ROOT).items():
        if entry["kind"] not in ("imported", "wc2004"):continue
        try:
            validate_deck([entry[k] for k in ("main","extra","side")],resources, allow_short=is_anime_deck(entry))
            IMPORTED[key]=entry
        except (ValueError,KeyError,TypeError) as exc:
            logging.warning("Skipping imported deck %s: %s",key,exc)

def import_deck(name, link, resources, *, wc2004=False):
    if not isinstance(name, str) or not isinstance(link, str):
        raise ValueError("Enter a deck name and YDKE link.")
    name = name.strip()
    if not name or len(name) > 64:
        raise ValueError("Enter a deck name of 1–64 characters.")
    sections = decode_ydke(link)
    validate_deck(sections, resources)
    if wc2004:
        from .wc2004 import validate_trunk_deck
        validate_trunk_deck(sections, resources)
    prefix = "wc2004_" if wc2004 else "ydke_"
    key = prefix + uuid.uuid4().hex
    entry = dict(zip(("main", "extra", "side"), sections))
    entry.update(name=name,id=key,kind="wc2004" if wc2004 else "imported")
    if wc2004:
        entry["description"] = "WC 2004 Trunk deck"
    safe=re.sub(r'[^\w .-]+','_',name).strip(" .")[:60] or "deck"
    folder = DECK_ROOT / "WC 2004" / "Trunk Decks" if wc2004 else DECK_ROOT
    try:
        save_entry(folder / f"{prefix}{safe}_{key[len(prefix):]}.json", entry)
    except OSError as error:
        raise ValueError(f"Unable to save imported deck: {error}") from None
    load_library(resources)
    return key


def overwrite_deck(key, link, resources):
    """Update an existing file-backed deck without changing its identity."""
    if not isinstance(key, str) or not isinstance(link, str):
        raise ValueError("Choose an existing deck and provide its cards.")
    paths = {}
    entries = read_entries(DECK_ROOT, paths=paths)
    if key not in entries:
        raise ValueError("This deck has no editable source file. Use Save As Copy.")
    sections = decode_ydke(link)
    entry = dict(entries[key])
    validate_deck(sections, resources, allow_short=is_anime_deck(entry))
    if entry["kind"] == "wc2004":
        from .wc2004 import validate_trunk_deck
        validate_trunk_deck(sections, resources)
    entry.update(zip(("main", "extra", "side"), sections))
    try:
        save_entry(paths[key], entry)
    except OSError as error:
        raise ValueError(f"Unable to save deck changes: {error}") from None
    load_library(resources)
    return key

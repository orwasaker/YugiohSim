"""Local YDKE deck library; no network access required."""
import base64
import binascii
import json
import os
import struct
import uuid
from collections import Counter
from pathlib import Path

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

def validate_deck(sections, resources):
    main, extra, side = sections
    if not 40 <= len(main) <= 60 or len(extra) > 15 or len(side) > 15:
        raise ValueError("Deck requires 40–60 Main cards and at most 15 each in Extra and Side.")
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

def load_library(resources):
    IMPORTED.clear()
    if not LIBRARY_PATH.exists():
        return
    try:
        entries = json.loads(LIBRARY_PATH.read_text(encoding="utf-8"))
        for key, entry in entries.items():
            try:
                if not key.startswith("ydke_"):
                    continue
                validate_deck([entry[k] for k in ("main", "extra", "side")], resources)
                IMPORTED[key] = entry
            except (ValueError, KeyError, TypeError):
                continue
    except (OSError, ValueError, AttributeError):
        return

def import_deck(name, link, resources):
    if not isinstance(name, str) or not isinstance(link, str):
        raise ValueError("Enter a deck name and YDKE link.")
    name = name.strip()
    if not name or len(name) > 64:
        raise ValueError("Enter a deck name of 1–64 characters.")
    sections = decode_ydke(link)
    validate_deck(sections, resources)
    key = "ydke_" + uuid.uuid4().hex
    entry = dict(zip(("main", "extra", "side"), sections))
    entry["name"] = name
    # Merge with the existing file so a deck temporarily missing local scripts
    # is not erased when another deck is added.
    saved = {}
    if LIBRARY_PATH.exists():
        try:
            saved = json.loads(LIBRARY_PATH.read_text(encoding="utf-8"))
            if not isinstance(saved, dict):
                raise ValueError("Invalid deck library.")
        except (OSError, ValueError):
            raise ValueError("Cannot read the existing imported deck library.") from None
    saved[key] = entry
    try:
        LIBRARY_PATH.parent.mkdir(parents=True, exist_ok=True)
        temp = LIBRARY_PATH.with_suffix(".tmp")
        temp.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(LIBRARY_PATH)
    except OSError as error:
        raise ValueError(f"Unable to save imported deck: {error}") from None
    IMPORTED[key] = entry
    return key

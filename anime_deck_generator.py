"""Build simulator decks from pasted card names using the installed EDOPro catalog."""
import argparse
from difflib import get_close_matches
from pathlib import Path
import re
import unicodedata
import uuid

from engine.deck_storage import DECK_ROOT, save_entry
from engine.ydke_decks import EXTRA_TYPES, validate_deck


def normalize(name):
    name = unicodedata.normalize("NFKC", name).casefold()
    return " ".join(name.translate(str.maketrans("’‘–—−", "''---")).split())


def base_name(name):
    return re.sub(r"\s*\((?:anime|manga)(?:[^)]*)\)$", "", normalize(name))


class CardIndex:
    def __init__(self, resources):
        self.cards = {}
        self.names = {}
        self.bases = {}
        for code, card in resources.cards.items():
            if not card.type & 7 or card.type & (0x4000 | 0x8000000):
                continue
            self.cards[code] = card
            self.names.setdefault(normalize(card.name), []).append(code)
            self.bases.setdefault(base_name(card.name), []).append(code)

    def candidates(self, name):
        key = normalize(name)
        if key.isdecimal():
            code = int(key)
            return [code] if code in self.cards else []
        ids = self.bases.get(key, self.names.get(key, []))
        # Prefer the exact printed name, then its original ID, over variants.
        return sorted(ids, key=lambda c: (
            normalize(self.cards[c].name) != key, bool(self.cards[c].ot & 4),
            bool(self.cards[c].alias), c))

    def resolve(self, name):
        while True:
            matches = self.candidates(name)
            if len(matches) == 1:
                return matches[0]
            if matches:
                print(f"\nChoose a version of {name}:")
                for i, code in enumerate(matches, 1):
                    card = self.cards[code]
                    print(f"  {i}. {card.name} [{code}]"
                          + (" (anime/manga)" if card.ot & 4 else ""))
                choice = input("Number [1], or Q to cancel: ").strip().lower()
                if choice == "q":
                    raise ValueError("Cancelled; no deck saved.")
                if not choice:
                    return matches[0]
                if choice.isdecimal() and 1 <= int(choice) <= len(matches):
                    return matches[int(choice)-1]
                continue
            print(f"\nNo exact match for {name}.")
            close = get_close_matches(normalize(name), self.names, n=5, cutoff=0.55)
            for i, key in enumerate(close, 1):
                print(f"  {i}. {self.cards[self.names[key][0]].name}")
            replacement = input("Choose a suggestion number, enter a card name/ID, or Q to cancel: ").strip()
            if replacement.lower() == "q":
                raise ValueError("Cancelled; no deck saved.")
            if replacement.isdecimal() and 1 <= int(replacement) <= len(close):
                name = close[int(replacement)-1]
            elif replacement:
                name = replacement


def build_entry(name, codes, resources):
    if not name.strip() or len(name.strip()) > 64:
        raise ValueError("Deck name must contain 1-64 characters.")
    main, extra = [], []
    for code in dict.fromkeys(codes):
        section = extra if resources.cards[code].type & EXTRA_TYPES else main
        section.extend([code] * 3)
    validate_deck([main, extra, []], resources, allow_short=True)
    return dict(id="ydke_" + uuid.uuid4().hex, name=name.strip(),
                description="Anime duel deck - three copies per card",
                kind="imported", anime_deck=True, main=main, extra=extra, side=[])


def generate(resources, root=DECK_ROOT):
    print("Paste one card name per line. Each distinct card gets three copies.")
    print("Finish the list with a blank line or DONE. No cards are downloaded.")
    name = input("Deck name: ").strip()
    if not name or len(name) > 64:
        raise ValueError("Deck name must contain 1-64 characters.")
    print("Card names:")
    names = []
    while True:
        line = input().strip()
        if not line or line.casefold() == "done":
            break
        names.append(line)
    index = CardIndex(resources)
    codes = [index.resolve(card) for card in dict.fromkeys(names)]
    entry = build_entry(name, codes, resources)
    safe = re.sub(r"[^\w .-]+", "_", name).strip(" .")[:60] or "deck"
    path = Path(root) / "Anime" / f"{safe}_{entry['id'][5:]}.json"
    save_entry(path, entry)
    print(f"\nSaved: {path}")
    print(f"Main: {len(entry['main'])} | Extra: {len(entry['extra'])}")
    return path


def main():
    from engine.resources import DEFAULT_INSTALL, Resources
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=DEFAULT_INSTALL)
    args = parser.parse_args()
    try:
        generate(Resources(args.install))
    except (ValueError, OSError, RuntimeError, EOFError, KeyboardInterrupt) as exc:
        print(f"\nDeck not saved: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

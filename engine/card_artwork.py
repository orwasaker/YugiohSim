"""Offline, cosmetic artwork selection. Never changes the native card ID."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path

EXTENSIONS = (".jpg", ".png", ".webp", ".bmp")
PREFERENCES = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YugiohSim" / "card_artwork.json"


class ArtworkLibrary:
    def __init__(self, cards, reference, installed, artwork_codes=None, preferences=None, *,
                 imported=None, fixed_images=None):
        self.cards = cards
        self.roots = (Path(reference), Path(installed))
        if imported is not None:
            # Keep source IDs 0 and 1 stable for existing artwork preferences.
            self.roots += (Path(imported),)
        self.preferences_path = Path(preferences) if preferences is not None else PREFERENCES
        self.artwork_codes = dict(artwork_codes or {})
        self.fixed_images = dict(fixed_images or {})
        self.groups = defaultdict(list)
        self.keys = {}
        # Identical printed names and card types group alternate passcodes
        # without conflating different monsters, tokens or Spell/Trap types.
        # Alias relationships alone can include cards with different names.
        for code, card in cards.items():
            key = f"{card.name.casefold()}|{card.type}"
            self.groups[key].append(code)
            self.keys[code] = key
        for codes in self.groups.values():
            codes.sort(key=lambda code: (bool(cards[code].alias), code))
        try:
            stored = json.loads(self.preferences_path.read_text(encoding="utf-8"))
            self.preferences = {key: value for key, value in stored.items()
                                if isinstance(key, str) and isinstance(value, str)} if isinstance(stored, dict) else {}
        except (OSError, ValueError):
            self.preferences = {}

    def _group_codes(self, key):
        codes = self.groups.get(key, ())
        # Include the existing explicitly mapped art IDs even when the
        # corresponding alternate printing has no local database entry.
        return tuple(dict.fromkeys([*codes, *(self.artwork_codes[code] for code in codes
                                               if code in self.artwork_codes)]))

    def _names(self, key):
        names = {str(code) + ext for code in self._group_codes(key) for ext in EXTENSIONS}
        if 74677422 in self.groups.get(key, ()):
            names.add("red_eyes_original.png")
        return names

    def _file(self, source, name):
        root = self.roots[source].resolve()
        candidate = root / name
        try:
            if candidate.is_file() and candidate.resolve().is_relative_to(root):
                return candidate.resolve()
        except OSError:
            pass
        return None

    def _candidates(self, key, indexes=None):
        if key not in self.groups:
            return []
        names = self._names(key)
        result = []
        for source in range(len(self.roots)):
            available = names if indexes is None else names.intersection(indexes[source])
            for name in sorted(available):
                path = self._file(source, name)
                if path is not None:
                    label = ("Local reference", "EDOPro", "HD import")[source]
                    result.append({"id": f"{source}:{name}", "image": str(path), "label": f"{label} — {name}"})
        return result

    def _variants(self, key, indexes=None):
        # Deduplicate identical files. Keep the saved choice if it is one
        # of several identical copies, so the preference remains visible.
        selected = self.preferences.get(key)
        candidates = self._candidates(key, indexes)
        candidates.sort(key=lambda option: option["id"] != selected)
        result, seen = [], set()
        for option in candidates:
            try:
                digest = hashlib.sha256(Path(option["image"]).read_bytes()).digest()
            except OSError:
                continue
            if digest not in seen:
                seen.add(digest)
                result.append(option)
        return result

    def selected_path(self, code):
        if code in self.fixed_images:
            return self.fixed_images[code]
        key = self.keys.get(code)
        selected = self.preferences.get(key, "")
        if ":" in selected:
            source, name = selected.split(":", 1)
            if source in ("0", "1", "2")[:len(self.roots)] and name in self._names(key):
                path = self._file(int(source), name)
                if path is not None:
                    return path
        return self.imported_path(code)

    def imported_path(self, code):
        if len(self.roots) < 3 or code not in self.cards:
            return None
        for extension in EXTENSIONS:
            path = self._file(2, f"{code}{extension}")
            if path is not None:
                return path
        return None

    def entry(self, key, default_image, indexes=None):
        codes = self.groups.get(key)
        if not codes or any(code in self.fixed_images for code in codes):
            return None
        # Avoid hashing singleton images when building the catalog.
        candidates = self._candidates(key, indexes)
        special_default = 70781052 in codes  # Built-in original artwork composite.
        show_single = special_default or any(option["id"].startswith("2:") for option in candidates)
        if not candidates or (len(candidates) < 2 and not show_single):
            return None
        variants = self._variants(key, indexes)
        if not variants or (len(variants) < 2 and not show_single):
            return None
        code = codes[0]
        selected = self.preferences.get(key, "")
        if not any(option["id"] == selected for option in variants):
            selected = ""
        return {"key": key, "code": code, "name": self.cards[code].name,
                "default_image": default_image(code), "selected": selected,
                "variants": variants}

    def catalog(self, default_image):
        indexes = []
        for root in self.roots:
            try:
                indexes.append({path.name for path in root.iterdir()
                                if path.suffix.lower() in EXTENSIONS})
            except OSError:
                indexes.append(set())
        entries = []
        for key in self.groups:
            entry = self.entry(key, default_image, indexes)
            if entry is not None:
                entries.append(entry)
        return sorted(entries, key=lambda entry: (entry["name"].casefold(), entry["code"]))

    def select(self, key, variant):
        if not isinstance(key, str) or key not in self.groups or not isinstance(variant, str):
            raise ValueError("Invalid card or artwork selection.")
        if any(code in self.fixed_images for code in self.groups[key]):
            raise ValueError("This card uses fixed artwork.")
        if variant and not any(option["id"] == variant for option in self._candidates(key)):
            raise ValueError("That artwork is no longer available.")
        updated = dict(self.preferences)
        if variant:
            updated[key] = variant
        else:
            updated.pop(key, None)
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.preferences_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.preferences_path)
        self.preferences = updated

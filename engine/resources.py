"""Read-only EDOPro card catalog and script lookup for the pinned core."""

from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path
import re
import sqlite3

from .card_artwork import ArtworkLibrary


DEFAULT_INSTALL = Path(r"C:\Games\ProjectIgnis")
UPDATE_PATH = Path("repositories/delta-bagooska")
TCG_PICTURES = Path(__file__).resolve().parent.parent / ".reference" / "tcg_cards"
IMPORTED_PICTURES = TCG_PICTURES.parent.parent / "card_images"
BLUE_EYES_ULTIMATE_DRAGON = 23995346
IMPERIAL_ORDER = 61740673
PRE_ERRATA_IMPERIAL_ORDER = 511002996
IMPERIAL_ORDER_PRINTS = frozenset((IMPERIAL_ORDER, PRE_ERRATA_IMPERIAL_ORDER))
RING_OF_DESTRUCTION = 83555666
PRE_ERRATA_RING_OF_DESTRUCTION = 511000824
RING_PRE_ERRATA_PRINTS = (PRE_ERRATA_RING_OF_DESTRUCTION, 511000825)
TCG_ARTWORK_CODES = dict.fromkeys((RING_OF_DESTRUCTION, *RING_PRE_ERRATA_PRINTS), 83555667)
CUSTOM_CARD_CODE = 90002004
CUSTOM_CARD_ROOT = Path(__file__).with_name("custom_cards")
CUSTOM_RITUAL_TEXT = (
    "This card can be used to Ritual Summon any Ritual Monster. "
    "Ritual Summon 1 Ritual Monster from your hand by sending monsters from your hand "
    "or field to the GY and/or banishing monsters from your GY, whose total Levels equal "
    "or exceed the Level of the Ritual Monster you Ritual Summon. "
    "If this card is in your Deck: You can banish 1 card from your hand; add this card to your hand. "
    "If this card is in your GY: You can banish 2 other cards from your GY; add this card to your hand."
)
TYPE_NORMAL = 0x10
ANIME_MANGA_FLAG = 0x4
TYPE_PENDULUM = 0x1000000
TYPE_LINK = 0x4000000
TYPE_FIELD = 0x80000
BASE_DATABASES = (
    "cards.cdb", "cards-unofficial.cdb", "cards-unofficial-new.cdb",
    "cards-skills.cdb", "cards-skills-unofficial.cdb", "cards-rush.cdb",
    "goat-entries.cdb",
)


@dataclass(frozen=True)
class Card:
    code: int
    ot: int
    alias: int
    setcode: int
    type: int
    attack: int
    defense: int
    level: int
    race: int
    attribute: int
    name: str
    description: str

    @property
    def script_name(self):
        code = self.alias if self.alias and abs(self.alias - self.code) < 10 else self.code
        return f"c{code}.lua"


class Resources:
    def __init__(self, install):
        self.install = install.resolve(strict=True)
        self.update = self.install / UPDATE_PATH
        self.cards = {}
        self.option_strings = {}
        self.system_strings = {}
        self.databases = {}
        self.overwritten = 0
        self.scripts = {}
        self.script_roots = []
        expansions = self.install / "expansions"
        databases = [self.install / "cards.cdb"]
        databases.extend(expansions / name for name in BASE_DATABASES)
        databases.extend(sorted(self.update.glob("*.cdb")))
        for database in databases:
            if not database.is_file():
                continue
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                rows = db.execute(
                    """SELECT d.id, d.ot, d.alias, d.setcode, d.type, d.atk, d.def,
                              d.level, d.race, d.attribute, t.name, t.desc,
                              t.str1, t.str2, t.str3, t.str4, t.str5, t.str6, t.str7, t.str8,
                              t.str9, t.str10, t.str11, t.str12, t.str13, t.str14, t.str15, t.str16
                       FROM datas AS d JOIN texts AS t ON d.id = t.id"""
                )
                count = 0
                for row in rows:
                    card = Card(*row[:12])
                    self.option_strings[card.code] = tuple(row[12:])
                    self.overwritten += card.code in self.cards
                    self.cards[card.code] = card
                    count += 1
                self.databases[database.relative_to(self.install).as_posix()] = count
        for path in (self.install / "strings.conf", self.update / "strings.conf"):
            if path.is_file():
                for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                    fields = line.split(maxsplit=2)
                    if len(fields) == 3 and fields[0] == "!system" and fields[1].isdigit():
                        self.system_strings[int(fields[1])] = fields[2]
        if not self.cards:
            raise RuntimeError(f"No standard card metadata found under {self.install}")
        for code in RING_PRE_ERRATA_PRINTS:
            if code in self.cards:
                self.cards[code] = replace(self.cards[code], name="Ring of Destruction")

        if CUSTOM_CARD_CODE in self.cards:
            raise RuntimeError(f"Custom card ID {CUSTOM_CARD_CODE} collides with an installed card.")
        self.cards[CUSTOM_CARD_CODE] = Card(CUSTOM_CARD_CODE, 0x4, 0, 0, 0x82,
                                           0, 0, 0, 0, 0, "All Encompassing Ritual",
                                           CUSTOM_RITUAL_TEXT)
        self.option_strings[CUSTOM_CARD_CODE] = (
            "Banish 1 card from your hand; add this card from your Deck to your hand",
            "Banish 2 other cards from your GY; add this card to your hand",
        ) + ("",) * 14

        ultimate_scan = TCG_PICTURES / "blue_eyes_ultimate_dragon_original.jpg"
        if not ultimate_scan.is_file():
            ultimate_scan = self.install / "pics" / f"{BLUE_EYES_ULTIMATE_DRAGON}.jpg"
        fixed_images = {}
        if ultimate_scan.is_file():
            fixed_images = {
                code: ultimate_scan.resolve() for code, card in self.cards.items()
                if card.name.casefold() == "blue-eyes ultimate dragon"
                or (card.alias == BLUE_EYES_ULTIMATE_DRAGON
                    and card.name.casefold().startswith("blue-eyes ultimate dragon ("))
            }
        self.artwork = ArtworkLibrary(self.cards, TCG_PICTURES, self.install / "pics", TCG_ARTWORK_CODES,
                                      imported=IMPORTED_PICTURES, fixed_images=fixed_images)

        # Repository updates take priority over bundled scripts. Archive and
        # user expansion scripts can be added once custom-card precedence is defined.
        for root in (CUSTOM_CARD_ROOT, self.update / "script", self.install / "script"):
            self.script_roots.append(root.resolve())
            paths = sorted(root.rglob("*.lua"),
                           key=lambda path: (len(path.relative_to(root).parts), path))
            for path in paths:
                name = path.relative_to(root).as_posix()
                self.scripts.setdefault(name, path)
                self.scripts.setdefault(path.name, path)

    def option_text(self, value):
        code, index = divmod(value, 1 << 20)
        if code == 0:
            return self.system_strings.get(value) or None
        strings = self.option_strings.get(code, ())
        if index < len(strings) and strings[index]:
            return strings[index]
        return None

    def script_bytes(self, name):
        if Path(name).name == "c34124316.lua":
            return Path(__file__).with_name("cyber_jar.lua").read_bytes()
        path = self.scripts.get(name)
        if path is None:
            return None
        path = path.resolve(strict=True)
        if not any(path.is_relative_to(root) for root in self.script_roots):
            raise RuntimeError(f"Script resolves outside the configured roots: {path}")
        return path.read_bytes().removeprefix(b"\xef\xbb\xbf")

    def card_image(self, code):
        if code == CUSTOM_CARD_CODE:
            return self.default_card_image(code)
        selected = self.artwork.selected_path(code)
        if selected is not None:
            return str(selected)
        return self.default_card_image(code)

    def default_card_image(self, code):
        fixed = self.artwork.fixed_images.get(code)
        if fixed is not None:
            return str(fixed)
        if code == CUSTOM_CARD_CODE:
            # Local custom art must not depend on the remote anime-card
            # catalogue. Accept the packaged image and the original
            # user-supplied filename as well as a normal passcode scan.
            for folder in (CUSTOM_CARD_ROOT, IMPORTED_PICTURES):
                for name in ("90002004.png", "90002004.webp", "90002004.jpg",
                             "All Encompassing Ritual.webp", "All Encompassing Ritual.png"):
                    candidate = folder / name
                    if candidate.is_file() and candidate.resolve().is_relative_to(folder.resolve()):
                        return str(candidate.resolve())
        imported = self.artwork.imported_path(code)
        if imported is not None:
            return str(imported)
        if code == 74677422:
            original = TCG_PICTURES / "red_eyes_original.png"
            if original.is_file():
                return str(original.resolve())
        artwork = TCG_ARTWORK_CODES.get(code, code)
        for code in dict.fromkeys((artwork, code)):
            for pictures in (TCG_PICTURES, self.install / "pics"):
                root = pictures.resolve()
                for extension in (".jpg", ".png", ".webp"):
                    candidate = root / f"{code}{extension}"
                    if candidate.is_file() and candidate.resolve().is_relative_to(root):
                        return str(candidate)
        return ""

    def field_asset_card(self, code):
        return {"id": code, "name": self.cards[code].name, "image": self.card_image(code)}

    def missing_scripts(self):
        return [card for card in self.cards.values()
                if (not card.type & TYPE_NORMAL or card.type & TYPE_PENDULUM)
                and card.script_name not in self.scripts]

    def report(self):
        return {
            "databases": self.databases,
            "cards": len(self.cards),
            "overwritten_rows": self.overwritten,
            "script_files": len(set(self.scripts.values())),
        }


def is_card_script(name):
    return re.fullmatch(r"c\d+\.lua", name) is not None

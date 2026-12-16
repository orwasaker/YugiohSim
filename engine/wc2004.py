"""WC 2004 opponent progression, records and booster collection."""

from contextlib import closing, contextmanager
from collections import Counter
import json
import os
from pathlib import Path
from random import SystemRandom
import sqlite3

from .wc2004_random import ID_MAP, resolve_pool


ROSTER = {
    item["id"]: item
    for item in json.loads(Path(__file__).with_name("wc2004_roster.json").read_text(encoding="utf-8"))
}
PACKS = {
    item["id"]: item
    for item in json.loads(Path(__file__).with_name("wc2004_packs.json").read_text(encoding="utf-8"))
}
RECORDS = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YugiohSim" / "wc2004.sqlite3"
LEVELS = {level: tuple(key for key, entry in ROSTER.items() if entry["level"] == level)
          for level in range(1, 7)}
GHOULS = LEVELS[4]
PACK_REQUIREMENTS = dict(zip(LEVELS[2], zip(tuple(PACKS)[:5], (30, 30, 25, 40, 17))))
TRUNK_REQUIREMENTS = {
    "mai": (18144506,),
    "keith": (81480460,),
    "joey": (77585513,),
    "pegasus": (15259703, 53183600, 91842653),
}
SECRET_CHALLENGERS = {
    "simon": ("tea", "tristan", "trusdale"),
    "yami_bakura": ("bakura",),
    "yami_marik": ("marik",),
    "duel_computer": ("kaiba",),
    "yami_yugi": ("yugi",),
}
GHOUL_ENTRY = {"id": "ghouls", "name": "Ghouls", "theme": "Random opponent",
               "level": 4, "icon": "?", "color": "#b2b9ec"}
RNG = SystemRandom()
REQUIRED_GAME_IDS = {
    code: {int(card) for card, codes in ID_MAP.items() if code in codes}
    for group in TRUNK_REQUIREMENTS.values() for code in group
}


@contextmanager
def database():
    RECORDS.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(RECORDS)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS records (
                   duelist TEXT PRIMARY KEY, wins INTEGER NOT NULL,
                   losses INTEGER NOT NULL, draws INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS duel_history (
                   id INTEGER PRIMARY KEY, duelist TEXT NOT NULL, won INTEGER NOT NULL)""")
        db.execute("CREATE TABLE IF NOT EXISTS trunk (card_id INTEGER NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS pack_claims (pack TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS milestones (name TEXT PRIMARY KEY)")
        if db.execute("INSERT OR IGNORE INTO milestones VALUES ('starter_trunk')").rowcount:
            commons = sorted({card for pack in list(PACKS.values())[:5] for card in pack["common"]})
            db.executemany("INSERT INTO trunk VALUES (?)", ((card,) for card in RNG.sample(commons, 120)))
        yield db


class Progress:
    def __init__(self, db):
        self.records = {row[0]: row[1:] for row in db.execute("SELECT * FROM records")}
        self.history = tuple(db.execute("SELECT duelist, won FROM duel_history ORDER BY id DESC LIMIT 5"))
        self.trunk = {row[0] for row in db.execute("SELECT DISTINCT card_id FROM trunk")}
        self.milestones = {row[0] for row in db.execute("SELECT name FROM milestones")}
        self.rewards = max(0, sum(row[0] for row in self.records.values())
                           - db.execute("SELECT COUNT(*) FROM pack_claims").fetchone()[0])

    def wins(self, key):
        return self.records.get(key, (0, 0, 0))[0]

    def all_won(self, keys, count):
        return all(self.wins(key) >= count for key in keys)

    def streak(self, keys, length):
        results = self.history[:length]
        return len(results) == length and all(won and key in keys for key, won in results)

    def ghoul_streak(self):
        beaten = set()
        for key, won in self.history:
            if not won or key not in GHOULS or key in beaten:
                break
            beaten.add(key)
        return beaten

    def pack_owned(self, pack):
        return len(self.trunk.intersection(pack["common"] + pack["rare"]))

    def pack_unlocked(self, pack):
        return "wins" not in pack or self.wins(pack["wins"]) >= 10

    def locked_reason(self, key, resources):
        level = 4 if key == "ghouls" else ROSTER[key]["level"]
        if level == 2:
            if not self.all_won(LEVELS[1], 3):
                return "Win 3 duels against each Level 1 opponent."
            pack_id, required = PACK_REQUIREMENTS[key]
            pack = PACKS[pack_id]
            count = self.pack_owned(pack)
            if count < required:
                return f"Collect {required} different cards from {pack['name']} ({count}/{required})."
        elif level == 3:
            if not self.all_won(LEVELS[2], 5):
                return "Win 5 duels against each Level 2 opponent."
            if self.wins(key) < 10:
                missing = [code for code in TRUNK_REQUIREMENTS[key] if not self.owns(code)]
                if missing:
                    return "Collect " + ", ".join(resources.cards[code].name for code in missing) + " in your Trunk."
        elif level == 4:
            if key == "ghouls" and not self.all_won(LEVELS[3], 7):
                return "Win 7 duels against each Level 3 opponent."
            if key != "ghouls" and not self.wins("marik"):
                return "Defeat Marik Ishtar to challenge each Ghoul directly."
        elif key == "marik":
            if "marik" not in self.milestones and not self.wins("marik"):
                return "Defeat all five Ghouls in consecutive duels."
        elif level == 5:
            if not self.all_won(GHOULS, 10):
                return "Win 10 duels against each of the five Ghouls."
            extra_wins = {"kaiba": ("bakura", "mai", "joey", "ishizu"),
                          "shadi": ("bakura", "mai", "yugi", "joey", "marik", "ishizu", "kaiba")}
            missing = [ROSTER[duelist]["name"] for duelist in extra_wins.get(key, ()) if self.wins(duelist) < 10]
            if missing:
                return "Win 10 duels each against " + ", ".join(missing) + "."
        elif level == 6 and not self.wins(key):
            if not self.all_won(LEVELS[5], 15):
                return "Win 15 duels against each Level 5 opponent."
            names = ", ".join(ROSTER[duelist]["name"] for duelist in SECRET_CHALLENGERS[key])
            return f"Win 3 consecutive duels against {names}, then challenge them again."
        return ""

    def owns(self, code):
        return not self.trunk.isdisjoint(REQUIRED_GAME_IDS[code])

    def deck_rule(self, key, cards, resources):
        if self.wins(key) >= 10:
            return ""
        if key == "ishizu" and any(not resources.cards[code].type & 1 for code in cards):
            return "Use a deck with only monsters."
        excluded = TRUNK_REQUIREMENTS.get(key, ())
        if excluded:
            names = {resources.cards[code].name for code in excluded}
            found = sorted({resources.cards[code].name for code in cards} & names)
            if found:
                return "Remove " + ", ".join(found) + " from your deck."
        return ""


def catalog(decks, resources, deck_cards):
    with database() as db:
        progress = Progress(db)
    available = {deck["id"] for deck in decks if deck["opponent_allowed"]}
    roster = list(ROSTER.values())
    if not progress.wins("marik"):
        roster.insert(next(i for i, row in enumerate(roster) if row["level"] == 4), GHOUL_ENTRY)
    result = []
    cards_by_deck = {}
    for duelist in roster:
        key = duelist["id"]
        reason = progress.locked_reason(key, resources)
        if not reason and key != "ghouls" and duelist["deck"] not in available:
            reason = "Opponent deck is unavailable."
        blocked = {}
        if not reason and (key in TRUNK_REQUIREMENTS or key == "ishizu") and progress.wins(key) < 10:
            if not cards_by_deck:
                cards_by_deck = {deck["id"]: deck_cards(deck["id"]) for deck in decks}
            blocked = {deck: deck_reason for deck, cards in cards_by_deck.items()
                       if (deck_reason := progress.deck_rule(key, cards, resources))}
        record = progress.records.get(key, (0, 0, 0))
        if key == "ghouls":
            record = tuple(sum(progress.records.get(ghoul, (0, 0, 0))[i] for ghoul in GHOULS) for i in range(3))
        result.append({**duelist, "record": record, "available": not reason,
                       "locked_reason": reason, "blocked_decks": blocked})
    boosters = [
        {"id": pack["id"], "name": pack["name"], "owned": progress.pack_owned(pack),
         "total": len(pack["common"]) + len(pack["rare"]),
         "unlock": "" if progress.pack_unlocked(pack) else f"Win 10 duels against {ROSTER[pack['wins']]['name']}."}
        for pack in PACKS.values()
    ]
    return {"wc2004": result, "wc2004_boosters": boosters, "wc2004_rewards": progress.rewards,
            "wc2004_trunk_size": len(progress.trunk)}


def choose_opponent(key, cards, resources):
    if not isinstance(key, str) or (key not in ROSTER and key != "ghouls"):
        raise ValueError("Unknown WC 2004 duelist.")
    with database() as db:
        progress = Progress(db)
        if key == "ghouls" and progress.wins("marik"):
            raise ValueError("The Ghouls can now be challenged individually.")
        reason = progress.locked_reason(key, resources) or progress.deck_rule(key, cards, resources)
        if reason:
            raise ValueError(reason)
        if key == "ghouls":
            remaining = tuple(ghoul for ghoul in GHOULS if ghoul not in progress.ghoul_streak())
            return RNG.choice(remaining or GHOULS)
        if progress.all_won(LEVELS[5], 15):
            for challenger, triggers in SECRET_CHALLENGERS.items():
                if key in triggers and not progress.wins(challenger) and progress.streak(triggers, 3):
                    return challenger
        return key


def record_result(duelist, winner):
    wins, losses, draws = int(winner == 0), int(winner == 1), int(winner is None)
    with database() as db:
        db.execute("""INSERT INTO records (duelist, wins, losses, draws) VALUES (?, ?, ?, ?)
                   ON CONFLICT(duelist) DO UPDATE SET
                   wins = wins + excluded.wins, losses = losses + excluded.losses,
                   draws = draws + excluded.draws""", (duelist, wins, losses, draws))
        db.execute("INSERT INTO duel_history (duelist, won) VALUES (?, ?)", (duelist, wins))
        if duelist in GHOULS and wins and len(Progress(db).ghoul_streak()) == len(GHOULS):
            db.execute("INSERT OR IGNORE INTO milestones VALUES ('marik')")


def trunk_card_code(card_id, resources):
    cards, _ = resolve_pool((card_id,), resources)
    return cards[0].code if cards else None


def trunk_copies(resources):
    with database() as db:
        rows = db.execute("SELECT card_id, COUNT(*) FROM trunk GROUP BY card_id").fetchall()
    copies = Counter()
    for card_id, count in rows:
        code = trunk_card_code(card_id, resources)
        if code is not None:
            copies[code] += count
    return copies


def validate_trunk_deck(sections, resources):
    copies = trunk_copies(resources)
    for code, count in Counter(code for section in sections for code in section).items():
        if count > min(3, copies[code]):
            raise ValueError(f"{resources.cards[code].name}: this deck can use up to "
                             f"{min(3, copies[code])} copies from your WC 2004 Trunk.")


def open_booster(key):
    if not isinstance(key, str) or key not in PACKS:
        raise ValueError("Choose an available WC 2004 booster pack.")
    pack = PACKS[key]
    with database() as db:
        progress = Progress(db)
        if not progress.rewards or not progress.pack_unlocked(pack):
            raise ValueError("That booster pack is unavailable.")
        common = pack["common"]
        rare = pack["rare"] if RNG.random() < 0.8 else []
        prizes = RNG.sample(common, 4 if rare else 5)
        if rare:
            unseen = list(set(rare) - progress.trunk)
            prizes.append(RNG.choice(unseen if unseen and RNG.random() < 0.75 else rare))
        db.executemany("INSERT INTO trunk VALUES (?)", ((card,) for card in prizes))
        db.execute("INSERT INTO pack_claims VALUES (?)", (key,))
    return prizes

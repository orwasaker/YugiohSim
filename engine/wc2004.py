"""WC 2004 roster and local player records."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3


ROSTER = {
    duelist["id"]: duelist
    for duelist in json.loads(Path(__file__).with_name("wc2004_roster.json").read_text(encoding="utf-8"))
}
RECORDS = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YugiohSim" / "wc2004.sqlite3"


def catalog(decks):
    records = {}
    if RECORDS.is_file():
        with closing(sqlite3.connect(RECORDS)) as db:
            records = {
                duelist: (wins, losses, draws)
                for duelist, wins, losses, draws in db.execute(
                    "SELECT duelist, wins, losses, draws FROM records"
                )
            }
    available = {deck["id"] for deck in decks if deck["opponent_allowed"]}
    return [
        {**duelist, "record": records.get(key, (0, 0, 0)), "available": duelist["deck"] in available}
        for key, duelist in ROSTER.items()
    ]


def record_result(duelist, winner):
    RECORDS.parent.mkdir(parents=True, exist_ok=True)
    wins, losses, draws = int(winner == 0), int(winner == 1), int(winner is None)
    with closing(sqlite3.connect(RECORDS)) as db, db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS records (
                duelist TEXT PRIMARY KEY, wins INTEGER NOT NULL,
                losses INTEGER NOT NULL, draws INTEGER NOT NULL
            )"""
        )
        db.execute(
            """INSERT INTO records (duelist, wins, losses, draws) VALUES (?, ?, ?, ?)
               ON CONFLICT(duelist) DO UPDATE SET
               wins = wins + excluded.wins, losses = losses + excluded.losses,
               draws = draws + excluded.draws""",
            (duelist, wins, losses, draws),
        )

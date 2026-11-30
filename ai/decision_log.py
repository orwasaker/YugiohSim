"""Non-invasive decision diagnostics and offline scoring replay."""
import json
import os
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from ai.observation import Card, Monster, Observation, Choice

LOG_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YugiohSim" / "logs"

class DecisionLog:
    def __init__(self, profile):
        self.profile = profile
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
        self.path = LOG_DIR / ("AI_Duel_" + self.id + ".jsonl")
        self.sequence = 0
        self.pending = []
        self.error = ""

    def record(self, view, choices, ranked, selected, phase, kind, planning, resources, priority=None, predictions=None):
        self.sequence += 1
        scored = {x.choice.index: x for x in ranked}
        def name(code):
            card = resources.cards.get(code)
            return card.name if card else str(code) if code else ""
        entry = {
            "schema": 1, "duel": self.id, "sequence": self.sequence, "profile": self.profile,
            "turn": view.turn, "phase": phase, "prompt_kind": kind, "planning": planning,
            "observation": asdict(view), "selected": asdict(selected),
            "choices": [asdict(c) for c in choices],
            "scores": [{"index": c.index, "action": c.action,
                        "name": name(c.card.code if c.card else c.source_code),
                        "score": scored[c.index].score if c.index in scored else None,
                        "contributions": scored[c.index].contributions if c.index in scored else {},
                        "priority": priority(scored[c.index]) if priority and c.index in scored else 0,
                        "status": "scored" if c.index in scored else "not ranked"}
                       for c in choices],
            "predictions": [{"action": k[0], "code": k[1], "gain": v} for k,v in (predictions or {}).items()],
        }
        self.pending.append(entry)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as exc:
            self.error = str(exc)

    def drain(self):
        result, self.pending = self.pending, []
        return result

def _tuples(value):
    if isinstance(value, list):
        return tuple(_tuples(v) for v in value)
    return value

def _card(value):
    return Card(**value) if value is not None else None

def _monster(value):
    if value is None:
        return None
    data = {k: _tuples(v) for k,v in value.items()}
    data["card"] = _card(data["card"])
    return Monster(**data)

def replay(entry):
    """Re-score the recorded observation; never execute native actions."""
    from ai.decks.early_era import score_choices
    data = {k: _tuples(v) for k,v in entry["observation"].items()}
    for key in ("own", "opposing"):
        data[key] = tuple(_monster(v) for v in data[key])
    for key in ("hand", "own_grave", "opposing_grave", "extra_cards"):
        data[key] = tuple(_card(v) for v in data[key])
    data["attacking"] = _monster(data["attacking"])
    view = Observation(**data)
    choices = tuple(Choice(**{**{k:_tuples(v) for k,v in c.items()}, "card":_card(c["card"])}) for c in entry["choices"])
    ranked = score_choices(view, choices, entry["profile"], planning=entry["planning"])
    priorities = {x["index"]: x.get("priority", 0) for x in entry["scores"]}
    best = max(ranked, key=lambda x:(priorities.get(x.choice.index,0), x.score, -(x.choice.slot or 0)))
    return {"sequence": entry["sequence"], "original": entry["selected"], "current": asdict(best.choice),
            "scores": [{"choice":asdict(x.choice),"score":x.score,"contributions":x.contributions} for x in ranked]}

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Replay recorded AI scoring decisions")
    parser.add_argument("log", type=Path)
    parser.add_argument("--decision", type=int)
    args = parser.parse_args()
    raw = args.log.read_text(encoding="utf-8")
    if raw.lstrip().startswith("["):
        entries = json.loads(raw)
    else:
        entries = [json.loads(line) for line in raw.splitlines() if line.strip()]
    for entry in entries:
        if args.decision is None or entry["sequence"] == args.decision:
            print(json.dumps(replay(entry), ensure_ascii=False))

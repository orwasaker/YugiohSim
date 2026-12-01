"""Non-invasive decision diagnostics and offline scoring replay."""
import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from ai.observation import Card, Monster, Observation, Choice

CATALOG_KEYS = ("card_types", "races", "original_attacks", "original_defenses")

LOG_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "YugiohSim" / "logs"

class DecisionLog:
    def __init__(self, profile, directory=None, player=None):
        self.profile = profile
        self.player = player
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
        suffix = "" if player is None else f"_P{player+1}"
        self.path = (Path(directory) if directory is not None else LOG_DIR) / ("AI_Duel_" + self.id + suffix + ".jsonl")
        self.sequence = 0
        self.pending = []
        self.error = ""
        self.catalog = None

    def record(self, view, choices, ranked, selected, phase, kind, planning, resources, priority=None, predictions=None):
        if selected.action == "pass_chain" and all(c.action == "pass_chain" for c in choices):
            return
        if selected.action == "place" and all(c.action == "place" for c in choices):
            return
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
            "predictions": [{"action": k[0], "code": k[1], **v} for k,v in (predictions or {}).items()],
        }
        if self.player is not None:
            entry["player"] = self.player
        self.pending.append(entry)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                compact = {**entry, "observation": dict(entry["observation"])}
                catalog = {k: compact["observation"].pop(k) for k in CATALOG_KEYS}
                if catalog != self.catalog:
                    f.write(json.dumps({"catalog": catalog}, ensure_ascii=False, separators=(",", ":")) + "\n")
                f.write(json.dumps(compact, ensure_ascii=False, separators=(",", ":")) + "\n")
                self.catalog = catalog
        except OSError as exc:
            self.error = str(exc)

    def drain(self):
        result, self.pending = self.pending, []
        return result

def _tuples(value):
    if isinstance(value, list):
        return tuple(_tuples(v) for v in value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value

def _card(value):
    return Card(**{k:_tuples(v) for k,v in value.items()}) if value is not None else None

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
    for key in ("hand", "own_grave", "opposing_grave", "extra_cards", "known_opposing_hand", "ready_set_spells"):
        if key in data:data[key] = tuple(_card(v) for v in data[key])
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
        try:
            single = json.loads(raw)
            entries = [single]
        except json.JSONDecodeError:
            entries = [json.loads(line) for line in raw.splitlines() if line.strip()]
    catalog = {}
    for entry in entries:
        if "catalog" in entry and "observation" not in entry:
            catalog = entry["catalog"]
            continue
        entry["observation"] = {**catalog, **entry["observation"]}
        if args.decision is None or entry["sequence"] == args.decision:
            print(json.dumps(replay(entry), ensure_ascii=False))

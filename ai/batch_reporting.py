"""Portable batch scheduling and log diagnostics; no engine dependency."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random


def make_jobs(count, seed, left, right, pool, swap=True, policies=("current", "current")):
    if count < 1 or not pool:
        raise ValueError("At least one duel and one available deck are required.")
    rng = Random(seed)
    jobs = []
    used_seeds = set()
    for i in range(count):
        # Independent deck selection and shuffle for every duel. Alternating
        # starters is independent of the RNG stream. A fixed batch seed
        # still reproduces this exact manifest, including every duel seed.
        decks = tuple(rng.choice(pool) if deck == "random" else deck for deck in (left, right))
        match_seed = rng.getrandbits(64)
        while match_seed in used_seeds:
            match_seed = rng.getrandbits(64)
        used_seeds.add(match_seed)
        reversed_seats = swap and i % 2 == 1
        jobs.append({"number": i+1, "seed": match_seed,
                     "decks": list(decks[::-1] if reversed_seats else decks),
                     "policies": list(policies[::-1] if reversed_seats else policies),
                     "sides": [1,0] if reversed_seats else [0,1]})
    return jobs


def log_flags(path):
    """Review candidates, not proven blunders. Never assume a hidden card."""
    flags = []
    with Path(path).open(encoding="utf-8") as file:
        for line in file:
            entry = json.loads(line)
            if "observation" not in entry:
                continue
            action = entry["selected"]["action"]
            view = entry["observation"]
            scores = entry["scores"]
            if action in ("end_phase", "main_phase_2") and any(
                    score.get("contributions", {}).get("battle_sequence", 0) >= 1900
                    for score in scores):
                flags.append(("possible_missed_lethal", entry))
            elif action == "end_phase" and any(choice["action"] == "main_phase_2" for choice in entry["choices"]) and (
                    view["normal_available"] and view["hand"] or any(
                        card.get("level",0) == 0 for card in view["hand"])):
                flags.append(("skipped_main2_with_resources", entry))
            elif action == "end_phase" and not view["own"] and view["opposing"] and any(
                    choice["action"] == "set_monster" for choice in entry["choices"]):
                from ai.exodia import EXODIA
                hand_counts = Counter(card.get("code") for card in view["hand"])
                sets = [choice for choice in entry["choices"] if choice["action"] == "set_monster"]
                protected = view.get("exodia_possible") and all(
                    (choice.get("card") or {}).get("code") in EXODIA and
                    ((choice.get("card") or {}).get("code") == 33396948 or
                     hand_counts[(choice.get("card") or {}).get("code")] <= 1)
                    for choice in sets)
                if not protected:
                    flags.append(("ended_exposed_with_legal_set", entry))
    return [{"kind": kind, "turn": entry["turn"], "sequence": entry["sequence"],
             "player": entry.get("player"), "log": str(path.name)} for kind, entry in flags]


def summarize(results):
    totals = Counter()
    by_deck = defaultdict(Counter)
    by_policy = defaultdict(Counter)
    by_side = defaultdict(Counter)
    flags = Counter()
    for result in results:
        status = result["status"]
        totals[status] += 1
        flags.update(flag["kind"] for flag in result.get("flags", ()))
        if status != "completed":
            continue
        winner = result.get("winner")
        totals["draws" if winner not in (0,1) else "seat_%s_wins" % (winner+1)] += 1
        for seat, deck in enumerate(result["decks"]):
            outcome = "draws" if winner not in (0,1) else "wins" if winner == seat else "losses"
            for row in (by_deck[deck],by_policy[result["policies"][seat]],by_side[str(result["sides"][seat]+1)]):
                row["games"] += 1
                row[outcome] += 1
    return {"totals": dict(totals), "decks": {k:dict(v) for k,v in by_deck.items()},
            "policies": {k:dict(v) for k,v in by_policy.items()},
            "configured_sides": {k:dict(v) for k,v in by_side.items()},
            "review_flags":dict(flags)}

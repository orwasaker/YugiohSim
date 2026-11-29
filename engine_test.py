"""Load the pinned DLL and run deterministic engine checks in a child process."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from engine.core import CORE_HASH, Core, Duel, LOCATION_DECK, LOCATION_EXTRA
from engine.beatdown_match import SEED_DEFAULT, run_beatdown
from engine.effect_fixture import run_effect_fixture
from engine.resources import DEFAULT_INSTALL, UPDATE_PATH, Resources
from engine.smoke_duel import SEED, run_duel


def worker(install, trace_path, scenario, seed):
    trace = {"install": str(install)}
    try:
        core = Core(install / UPDATE_PATH / "bin/ocgcore.dll")
        trace["api"] = core.version
        trace["core_sha256"] = CORE_HASH
        resources = Resources(install)
        trace["resources"] = resources.report()
        if scenario == "beatdown":
            started = perf_counter()
            run_beatdown(core, resources, seed, trace)
            for match in trace["matches"]:
                result = match["result"]
                player = result["winner"]
                winner = f"player {player} ({match['decks'][player]})" if player in (0, 1) else "draw"
                reason = {1: "LP depletion", 2: "deck-out"}.get(result["reason"], result["reason"])
                print(f"{' vs '.join(match['decks'])}: {winner}, "
                      f"turn {result['turns']}, {reason}, {match['responses']} replies")
            print(f"Beatdown completed {len(trace['matches'])} matches in {perf_counter() - started:.2f}s.")
            return
        if scenario == "effects":
            run_effect_fixture(core, resources, trace)
            print("Effects fixture passed: Waboku chained, resolved before Mystical Space Typhoon, "
                  "and prevented all 1850 battle damage. Passing took 1850 damage.")
            return
        trace["script_files_missing"] = [
            {"code": card.code, "name": card.name, "expected": card.script_name,
             "availability": card.ot, "type": card.type}
            for card in resources.missing_scripts()
        ]
        modern = (14558127, 32909498, 29301450)
        with Duel(core, resources, SEED) as duel:
            trace["shared_scripts"] = sorted(duel.loaded_scripts)
            trace["modern_probes"] = []
            for code in modern:
                card = resources.cards[code]
                duel.add(0, code, LOCATION_EXTRA if code == 29301450 else LOCATION_DECK)
                if card.script_name not in duel.loaded_scripts:
                    raise RuntimeError(f"Missing effect script for {card.name}.")
                trace["modern_probes"].append(card.name)

        run_duel(core, resources, trace)
        result = trace["result"]
        if result != {"winner": 0, "reason": 1}:
            raise RuntimeError(f"Unexpected outcome for this smoke fixture: {result}")
        print(f"ocgcore API {core.version[0]}.{core.version[1]} with {len(resources.cards):,} card records")
        print(f"Loaded {len(trace['shared_scripts'])} shared Lua scripts and initialized "
              + ", ".join(trace["modern_probes"]))
        print(f"Missing script filenames in catalog audit: {len(trace['script_files_missing'])}")
        print(f"Duel result: player {result['winner']} won (reason {result['reason']}) "
              f"in {len(trace['turns'])} turns after {len(trace['decisions'])} responses")
    except Exception as error:
        trace["error"] = str(error)
        raise
    finally:
        if trace_path:
            trace_path.parent.mkdir(parents=True, exist_ok=True)
            trace_path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n",
                                  encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=DEFAULT_INSTALL)
    parser.add_argument("--trace", type=Path)
    parser.add_argument("--scenario", choices=("normal", "effects", "beatdown"), default="normal")
    parser.add_argument("--seed", type=int, default=SEED_DEFAULT, help="Beatdown deck shuffle seed")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.install, args.trace, args.scenario, args.seed)
        return 0
    command = [sys.executable, "-X", "faulthandler", "-B", "-u",
               str(Path(__file__).resolve()), *sys.argv[1:], "--worker"]
    try:
        result = subprocess.run(command, timeout=60)
    except subprocess.TimeoutExpired:
        print("Engine worker timed out after 60 seconds.", file=sys.stderr)
        return 1
    if result.returncode:
        print(f"Engine worker exited with status {result.returncode}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Stage 1 local bridge: one pending Medieval II battle per duel session."""
import argparse
import json
import os
from pathlib import Path
import time
import uuid
from medieval_duel_link import bridge_root

def command_for(side, outcome):
    if side not in ("attacker", "defender") or outcome not in ("WIN", "LOSS"):
        raise ValueError("Invalid side or final outcome")
    other = "defender" if side == "attacker" else "attacker"
    return "auto_win " + (side if outcome == "WIN" else other)

def root_dir():
    return bridge_root()

def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

def result_for(root, request):
    result = read_json(root / ("result-" + request["id"] + ".json"))
    if not isinstance(result, dict):
        return None
    if result.get("version") != 1 or result.get("id") != request["id"]:
        return None
    outcome = result.get("outcome")
    return outcome if outcome in ("WIN", "LOSS") else None

def begin(root, side, auto_menu=False):
    request = {"version": 1, "id": uuid.uuid4().hex, "side": side}
    if auto_menu:
        request["auto_menu"] = True
    # Exclusive creation prevents accidentally replacing another pending battle.
    with (root / "request.json").open("x", encoding="utf-8") as file:
        json.dump(request, file)
    return request

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--side", choices=["attacker", "defender"])
    parser.add_argument("--cancel", action="store_true")
    parser.add_argument("--hotkey", action="store_true", help="Wait for Alt+Y in Medieval II")
    args = parser.parse_args()
    root = root_dir()
    root.mkdir(parents=True, exist_ok=True)
    path = root / "request.json"
    if args.cancel:
        if path.exists() and input("Cancel the pending battle link? [y/N] ").lower() == "y":
            path.unlink()
        return
    windows = None
    battle_window = None
    if args.hotkey and os.name == "nt":
        import medieval_windows as windows
    if path.exists():
        request = read_json(path)
        if not isinstance(request, dict) or request.get("version") != 1 or request.get("side") not in ("attacker", "defender") or not isinstance(request.get("id"), str) or len(request["id"]) != 32 or any(c not in "0123456789abcdef" for c in request["id"]):
            raise SystemExit("Invalid pending request. Use --cancel to clear it.")
        print("Existing battle request:", request["id"])
        answer = input("[R]esume it or start a [N]ew test? [R/N]: ").strip().lower()
        if answer == "n":
            path.unlink()
            request = begin(root, request["side"])
            print("Created fresh test request:", request["id"])
        else:
            print("Resuming pending battle:", request["id"])
    else:
        side = args.side
        if windows and not side:
            print("Press Alt+Y on the Medieval II pre-battle screen.", flush=True)
            battle_window, side = windows.wait_for_battle()
            if not side:
                print("Cancelled. No battle started.")
                return
        while side not in ("attacker", "defender"):
            answer = input("Your Medieval II side [A]ttacker / [D]efender: ").strip().lower()
            side = {"a": "attacker", "d": "defender", "attacker": "attacker", "defender": "defender"}.get(answer)
        request = begin(root, side)
        if windows:
            windows.open_simulator(Path(__file__).resolve().parent)
    print("Bridge folder:", root, flush=True)
    print("Battle ID:", request["id"], flush=True)
    print("Leave Medieval II at the pending battle screen.")
    print("Open the simulator's deck menu, choose both decks and Start Duel.")
    print("Draws do not resolve the battle; use Rematch. Ctrl+C leaves the request pending.")
    seen = set()
    print("Waiting for the duel engine to confirm a duel started...", flush=True)
    try:
        while True:
            if read_json(path) != request:
                print("Pending battle was cancelled or replaced; no command generated.")
                return
            for event_path in sorted(root.glob("event-" + request["id"] + "-*.json")):
                if event_path in seen:
                    continue
                event = read_json(event_path)
                if not isinstance(event, dict) or event.get("id") != request["id"]:
                    continue
                seen.add(event_path)
                kind = event.get("event")
                if kind == "STARTED":
                    print("[SIM] Duel started! (" + str(event.get("command")) + ")", flush=True)
                elif kind == "DRAW":
                    print("[SIM] Draw detected. Waiting for rematch...", flush=True)
                elif kind == "ABANDONED":
                    print("[SIM] Duel abandoned: " + str(event.get("reason")) + ". Waiting for another duel.", flush=True)
                elif kind == "ERROR":
                    print("[SIM] Bridge error: " + str(event.get("message")), flush=True)
                elif kind == "FINISHED":
                    print("[SIM] Duel finished: " + str(event.get("outcome")), flush=True)
            outcome = result_for(root, request)
            if outcome:
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nPending battle retained. Relaunch the bridge to resume.")
        return
    command = command_for(request["side"], outcome)
    print("\nDuel result:", outcome)
    print("Return to the SAME Medieval II battle. Enter:", command)
    print("Then click Auto-resolve. The native game determines the casualties and result label.")
    if windows:
        windows.show_outcome(battle_window, outcome, command)
    if input("Mark this battle link consumed after resolving it? [y/N] ").lower() == "y":
        if read_json(path) == request:
            path.unlink()
        print("Battle link closed.")
    else:
        print("Result retained; relaunch to display it again.")
if __name__ == "__main__":
    main()

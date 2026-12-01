"""Run headless duels with the same PlayableDuel policy and native rules."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import hashlib
import faulthandler
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
import traceback
import zipfile

from ai.batch_reporting import make_jobs, log_flags, summarize

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("LOCALAPPDATA", str(ROOT / ".runtime" / "appdata"))
os.environ.setdefault("APPDATA", os.environ["LOCALAPPDATA"])


def write_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def run_worker(job_file):
    from engine.core import Core
    from engine.playable import PlayableDuel
    from engine.resources import Resources, UPDATE_PATH
    from engine.ydke_decks import IMPORTED
    job = json.loads(Path(job_file).read_text(encoding="utf-8"))
    # Dump Python stacks before the parent kills a hung worker.
    faulthandler.dump_traceback_later(max(0.1,job.get("timeout",180)*.8))
    folder = Path(job_file).parent
    started = time.perf_counter()
    duel = None
    result = {k:job[k] for k in ("number","seed","decks","policies","sides")}
    try:
        install = Path(job["install"])
        core = Core(install / UPDATE_PATH / "bin/ocgcore.dll")
        resources = Resources(install)
        IMPORTED.update(job["imported"])
        duel = PlayableDuel(core, resources, tuple(job["decks"]), job["seed"],
                            self_play=True, log_dir=folder, detailed=job["detailed"],
                            policies=job["policies"])
        result["deck_orders"] = duel.deck_orders
        result["extra_decks"] = duel.initial_extra_decks
        # Persist the actual deck orders before play so a native crash is reproducible.
        write_json(folder / "starting_state.json", result)
        while duel.result is None and duel.state.turn < job["max_turns"]:
            duel.advance()
        result.update(status="completed" if duel.result is not None else "turn_limit",
                      winner=duel.result.get("winner") if duel.result else None,
                      reason=duel.result.get("reason") if duel.result else None)
    except Exception as exc:
        result.update(status="error", error=str(exc), traceback=traceback.format_exc())
    finally:
        if duel is not None:
            result.update(turns=duel.state.turn, life=list(duel.state.life), frames=duel.frames_processed,
                          decisions=[logger.sequence for logger in duel.decision_logs],
                          logs=[logger.path.name for logger in duel.decision_logs if logger.path.exists()],
                          log_errors=[logger.error for logger in duel.decision_logs if logger.error])
            if result["log_errors"]:
                result["status"] = "error"
                result["error"] = "Decision logging failed."
            duel.close()
        result["seconds"] = round(time.perf_counter()-started,3)
        write_json(folder/"result.json",result)
        faulthandler.cancel_dump_traceback_later()


def run_job(folder, job, timeout):
    folder.mkdir(parents=True, exist_ok=True)
    job_file = folder / "job.json"
    write_json(job_file, job)
    started = time.perf_counter()
    failure = None
    try:
        with (folder / "worker.log").open("w",encoding="utf-8") as output:
            completed = subprocess.run([sys.executable,"-B","-u","-X","faulthandler",
                str(Path(__file__).resolve()),"--worker",str(job_file)],
                stdout=output, stderr=subprocess.STDOUT, timeout=timeout, cwd=ROOT)
        if completed.returncode:
            failure = ("crash", f"Worker exited with status {completed.returncode}")
    except subprocess.TimeoutExpired:
        failure = ("timeout",f"Worker exceeded {timeout} seconds")
    except OSError as exc:
        failure = ("error",str(exc))
    result_file = folder / "result.json"
    if result_file.exists():
        result = json.loads(result_file.read_text(encoding="utf-8"))
    else:
        status,error = failure or ("error","Worker did not publish a result")
        result = {k:job[k] for k in ("number","seed","decks","policies","sides")}
        result.update(status=status,error=error,seconds=round(time.perf_counter()-started,3))
    result["folder"] = folder.name
    result["logs"] = sorted(path.name for path in folder.glob("AI_Duel_*.jsonl"))
    result["flags"] = []
    for log in result["logs"]:
        try:
            result["flags"].extend(log_flags(folder/log))
        except (OSError,ValueError,KeyError) as exc:
            result.setdefault("review_errors",[]).append(str(exc))
    write_json(result_file,result)
    return result


def code_fingerprint():
    digest = hashlib.sha256()
    for path in sorted([*ROOT.glob("ai/**/*.py"),*ROOT.glob("engine/*.py"),*ROOT.glob("engine/*.lua"),
                        ROOT/"ai_simulation.py"]):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def pick_deck(prompt, menu, default):
    while True:
        value = input(f"{prompt} [{default}]: ").strip()
        if not value:
            return default
        if value == "0" or value.lower() == "random":
            return "random"
        if value.isdigit() and 1 <= int(value) <= len(menu):
            return menu[int(value)-1]["id"]
        if value in {item["id"] for item in menu}:
            return value
        print("Choose a deck number or ID.")


def pick_int(prompt, default, low, high):
    while True:
        value = input(f"{prompt} [{default}]: ").strip()
        if not value:
            return default
        if value.isdigit() and low <= int(value) <= high:
            return int(value)
        print(f"Enter a number from {low} to {high}.")


def load_manifest(path):
    if path.suffix.lower()==".zip":
        with zipfile.ZipFile(path) as archive:
            return json.loads(archive.read("jobs.json"))
    return json.loads(path.read_text(encoding="utf-8"))


def archive_batch(batch):
    """Delete the working folder only after a complete, verified ZIP exists."""
    archive=batch.with_suffix(".zip")
    temporary=archive.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temporary,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for path in sorted(batch.rglob("*")):
            if path.is_file():
                z.write(path,path.relative_to(batch))
    with zipfile.ZipFile(temporary) as z:
        bad=z.testzip()
        if bad is not None:
            raise RuntimeError(f"Archive verification failed for {bad}; retained {batch}")
    temporary.replace(archive)
    shutil.rmtree(batch)
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker",type=Path,help=argparse.SUPPRESS)
    parser.add_argument("--interactive",action="store_true")
    parser.add_argument("--install",type=Path)
    parser.add_argument("--duels",type=int,default=100)
    parser.add_argument("--player1",default="kaiba_gensaku")
    parser.add_argument("--player2",default="random")
    parser.add_argument("--workers",type=int,default=min(4,os.cpu_count() or 1))
    parser.add_argument("--seed",type=int)
    parser.add_argument("--policy1",choices=("current","beatdown"),default="current")
    parser.add_argument("--policy2",choices=("current","beatdown"),default="current")
    parser.add_argument("--timeout",type=int,default=180)
    parser.add_argument("--max-turns",type=int,default=150)
    parser.add_argument("--output",type=Path,default=ROOT/"logs"/"ai-simulation")
    parser.add_argument("--jobs",type=Path,help="reuse an earlier batch ZIP or jobs.json")
    args = parser.parse_args()
    if args.worker:
        run_worker(args.worker)
        return
    from engine.playable import deck_menu, DECK_INFO
    from engine.resources import Resources, DEFAULT_INSTALL, UPDATE_PATH
    from engine.ydke_decks import load_library, IMPORTED
    install = (args.install or DEFAULT_INSTALL).resolve()
    if not (install / UPDATE_PATH / "bin/ocgcore.dll").is_file():
        if args.interactive:
            install = Path(input(f"Project Ignis folder [{install}]: ").strip() or str(install)).resolve()
        if not (install / UPDATE_PATH / "bin/ocgcore.dll").is_file():
            raise SystemExit(f"Cannot find the pinned core in {install}. Start the normal simulator first or use --install.")
    resources = Resources(install)
    load_library(resources)
    menu = deck_menu()
    if args.interactive and not args.jobs:
        print("\n=== Yu-Gi-Oh! AI Batch Simulator ===\n0. Random built-in deck")
        for i,item in enumerate(menu,1):
            print(f"{i:2}. {item['name']} ({item['id']})")
        args.player1 = pick_deck("Player 1 deck",menu,args.player1)
        args.player2 = pick_deck("Player 2 deck",menu,args.player2)
        args.duels = pick_int("Number of duels",args.duels,1,10000)
        args.workers = pick_int("Parallel workers",args.workers,1,32)
        # Always pair alternating starters and include forward predictions.
        # New interactive runs use a fresh seed; old batches can be replayed.
        args.seed = None
    if not 1 <= args.workers <= 32 or args.timeout < 1 or args.max_turns < 2:
        raise SystemExit("Invalid worker count, timeout or turn limit.")
    seed = args.seed if args.seed is not None else secrets.randbits(64)
    if args.jobs:
        manifest = load_manifest(args.jobs)
        jobs = manifest["jobs"]
        seed = manifest["seed"]
        imported = manifest.get("imported",{})
        IMPORTED.update(imported)
    else:
        if args.duels < 1 or any(deck != "random" and deck not in DECK_INFO and deck not in IMPORTED
                                for deck in (args.player1,args.player2)):
            raise SystemExit("Invalid deck ID or number of duels.")
        jobs = make_jobs(args.duels,seed,args.player1,args.player2,sorted(DECK_INFO),
                         True,(args.policy1,args.policy2))
        used = {deck for job in jobs for deck in job["decks"]}
        imported = {deck:IMPORTED[deck] for deck in used if deck in IMPORTED}
    batch = args.output.resolve()/("batch_"+datetime.now().strftime("%Y%m%d-%H%M%S")+"_"+secrets.token_hex(3))
    batch.mkdir(parents=True)
    manifest = {"schema":1,"seed":seed,"fingerprint":code_fingerprint(),
                "jobs":jobs,"imported":imported,"detailed":True,
                "max_turns":args.max_turns,"timeout":args.timeout}
    write_json(batch/"jobs.json",manifest)
    started = time.perf_counter()
    results = []
    print(f"\nRunning {len(jobs)} duels using {args.workers} workers. Seed: {seed}",flush=True)
    print(f"Logs: {batch}",flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(run_job,batch/f"duel_{job['number']:05d}",
                    {**job,"install":str(install),"imported":imported,
                     "detailed":True,"max_turns":args.max_turns,"timeout":args.timeout},args.timeout):job for job in jobs}
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(f"[{len(results)}/{len(jobs)}] Duel {result['number']}: {result['status']} "
                  f"winner={result.get('winner')} turns={result.get('turns','?')} "
                  f"({result.get('seconds',0):.2f}s)",flush=True)
            write_json(batch/"summary.json",{"seed":seed,"fingerprint":manifest["fingerprint"],
                       **summarize(results),"duels":sorted(results,key=lambda r:r["number"])})
    elapsed = time.perf_counter()-started
    summary = {"seed":seed,"fingerprint":manifest["fingerprint"],"seconds":round(elapsed,3),
               "duels_per_minute":round(60*len(results)/max(elapsed,.001),2),
               **summarize(results),"duels":sorted(results,key=lambda r:r["number"])}
    write_json(batch/"summary.json",summary)
    archive = archive_batch(batch)
    print(f"\nFinished: {summary['totals']}. {elapsed:.1f} seconds; {summary['duels_per_minute']} duels/minute.")
    print("Upload this ZIP for analysis:\n"+str(archive))


if __name__ == "__main__":
    main()

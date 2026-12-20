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
LAST_TEST = ROOT / ".runtime" / "last_ai_test.json"
os.environ.setdefault("LOCALAPPDATA", str(ROOT / ".runtime" / "appdata"))
os.environ.setdefault("APPDATA", os.environ["LOCALAPPDATA"])


def retry_file_operation(operation, attempts=10):
    """Retry transient Windows sharing/access violations, not arbitrary I/O errors."""
    for attempt in range(attempts):
        try:
            return operation()
        except OSError as exc:
            if not (isinstance(exc, PermissionError) or getattr(exc,"winerror",None) in (5,32,33)):
                raise
            if attempt+1==attempts:
                raise
            time.sleep(min(.5,.05*2**attempt))


def write_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    payload=json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    retry_file_operation(lambda:temp.write_text(payload,encoding="utf-8"))
    # Do not delete the destination or fall back to a non-atomic overwrite.
    # Preserve the temporary data if a persistent lock prevents replacement.
    retry_file_operation(lambda:temp.replace(path))


def checkpoint_summary(path,value):
    """Intermediate summaries are conveniences, not essential duel data."""
    try:
        write_json(path,value)
    except OSError as exc:
        print(f"Warning: summary checkpoint could not be saved ({exc}); continuing duels.",flush=True)
        return False
    return True


def read_saved_result(path):
    """Accept an intact worker result even if its final rename was blocked."""
    path=Path(path)
    temp=path.with_suffix(path.suffix+".tmp")
    for candidate in (path,temp):
        try:
            value=retry_file_operation(lambda:json.loads(candidate.read_text(encoding="utf-8")))
            if isinstance(value,dict) and "status" in value and "number" in value:
                return value
        except (OSError,ValueError):
            continue
    return None


def collect_log_metadata(folder,result):
    result={**result,"folder":folder.name}
    result["logs"]=sorted(path.name for path in folder.glob("AI_Duel_*.jsonl"))
    result["flags"]=[]
    for log in result["logs"]:
        try:
            result["flags"].extend(log_flags(folder/log))
        except (OSError,ValueError,KeyError) as exc:
            result.setdefault("review_errors",[]).append(str(exc))
    return result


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
                            policies=job["policies"], classic_field_spells=job.get("classic_field_spells", True))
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
    result=read_saved_result(result_file)
    if result is None:
        status,error = failure or ("error","Worker did not publish a result")
        result = {k:job[k] for k in ("number","seed","decks","policies","sides")}
        result.update(status=status,error=error,seconds=round(time.perf_counter()-started,3))
    result=collect_log_metadata(folder,result)
    try:
        write_json(result_file,result)
    except OSError as exc:
        # The parent still has the result in memory; keep running and include
        # it in the final summary. Any existing worker result stays intact.
        result.setdefault("review_errors",[]).append(f"Result file update failed: {exc}")
        print(f"Warning: duel {job['number']} result-file update failed; retaining result in summary.",flush=True)
    return result


def code_fingerprint():
    digest = hashlib.sha256()
    from engine.deck_storage import DECK_ROOT
    builtins=[]
    for path in DECK_ROOT.rglob("*.json"):
        try:
            if json.loads(path.read_text(encoding="utf-8-sig")).get("kind") in ("kaiba","yugi"):
                builtins.append(path)
        except (OSError,ValueError,AttributeError):continue
    for path in sorted([*ROOT.glob("ai/**/*.py"),*ROOT.glob("engine/*.py"),*ROOT.glob("engine/*.lua"),
                        ROOT/"ai_simulation.py",*builtins]):
        digest.update((path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)).encode())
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


TEST_SETTINGS = ("player1","player2","duels","workers","policy1","policy2",
                 "timeout","max_turns","modern_field_spells")


def test_settings(args):
    return {key:getattr(args,key) for key in TEST_SETTINGS}


def settings_from_manifest(manifest,defaults):
    """Recover a previous matchup, including the original configured sides.

    Older archives did not record worker count or random-deck settings.
    Use the default worker count and infer random when a side varies.
    """
    if isinstance(manifest.get("test_settings"),dict):
        return {**defaults,**manifest["test_settings"]}
    jobs=manifest["jobs"]
    if not jobs:
        raise ValueError("Empty previous batch")
    decks=[set(),set()]
    policies=[set(),set()]
    for job in jobs:
        for seat,side in enumerate(job["sides"]):
            if side not in (0,1):
                raise ValueError("Invalid configured side")
            decks[side].add(job["decks"][seat])
            policies[side].add(job["policies"][seat])
    return {**defaults,
            "player1":next(iter(decks[0])) if len(decks[0])==1 else "random",
            "player2":next(iter(decks[1])) if len(decks[1])==1 else "random",
            "duels":len(jobs),
            "workers":manifest.get("workers",defaults["workers"]),
            "policy1":next(iter(policies[0])) if len(policies[0])==1 else defaults["policy1"],
            "policy2":next(iter(policies[1])) if len(policies[1])==1 else defaults["policy2"],
            "timeout":manifest.get("timeout",defaults["timeout"]),
            "max_turns":manifest.get("max_turns",defaults["max_turns"]),
            "modern_field_spells":not jobs[0].get("classic_field_spells",False)}


def valid_test_settings(settings,menu):
    ids={"random",*(item["id"] for item in menu)}
    try:
        return (all(settings[key] in ids for key in ("player1","player2"))
                and all(settings[key] in ("current","beatdown") for key in ("policy1","policy2"))
                and all(type(settings[key]) is int and low<=settings[key]<=high
                        for key,low,high in (("duels",1,10000),("workers",1,32),
                                             ("timeout",1,2**31-1),("max_turns",2,2**31-1)))
                and isinstance(settings["modern_field_spells"],bool))
    except (KeyError,TypeError):
        return False


def previous_test(args,menu,settings_path=None):
    """Prefer the saved configuration; bootstrap from older local ZIPs."""
    settings_path=LAST_TEST if settings_path is None else Path(settings_path)
    defaults=test_settings(args)
    try:
        saved=json.loads(settings_path.read_text(encoding="utf-8"))
        if isinstance(saved,dict) and valid_test_settings(saved,menu):
            return {key:saved[key] for key in TEST_SETTINGS}
        # A removed or renamed deck is not silently replaced by an older test.
        return None
    except (OSError,ValueError,TypeError):
        pass
    folders={ROOT,ROOT/"logs"/"ai-simulation",args.output.resolve()}
    archives={path for folder in folders for path in folder.glob("batch_*.zip")}
    for path in sorted(archives,key=lambda p:(p.name,str(p)),reverse=True):
        try:
            settings=settings_from_manifest(load_manifest(path),defaults)
            if valid_test_settings(settings,menu):
                return settings
            return None
        except (OSError,ValueError,TypeError,KeyError,IndexError,zipfile.BadZipFile):
            continue
    return None


def choose_test(args,menu):
    print("\n=== Yu-Gi-Oh! AI Batch Simulator ===")
    saved=previous_test(args,menu)
    if saved is not None:
        names={item["id"]:item["name"] for item in menu}
        names["random"]="Random built-in deck"
        print(f"Last test: {names[saved['player1']]} vs {names[saved['player2']]}")
        while True:
            answer=input("Same as before? [Y/N]: ").strip().lower()
            if answer in ("y","yes"):
                for key in TEST_SETTINGS:
                    setattr(args,key,saved[key])
                args.seed=None
                return
            if answer in ("n","no"):
                break
            print("Enter Y or N.")
    print("0. Random built-in deck")
    for i,item in enumerate(menu,1):
        folder="/".join(item.get("folder",[]))
        print(f"{i:2}. {folder+' / ' if folder else ''}{item['name']} ({item['id']})")
    args.player1=pick_deck("Player 1 deck",menu,args.player1)
    args.player2=pick_deck("Player 2 deck",menu,args.player2)
    args.duels=pick_int("Number of duels",args.duels,1,10000)
    args.workers=pick_int("Parallel workers",args.workers,1,32)
    args.seed=None


def save_last_test(settings):
    try:
        LAST_TEST.parent.mkdir(parents=True,exist_ok=True)
        write_json(LAST_TEST,settings)
    except OSError as exc:
        print(f"Warning: could not remember last test settings ({exc}).",flush=True)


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
    retry_file_operation(lambda:temporary.replace(archive))
    # Once the archive is verified and published, cleanup must not turn
    # a successful batch into an error. A locked directory may remain.
    try:
        shutil.rmtree(batch)
    except OSError as exc:
        print(f"Warning: verified ZIP saved; could not remove all working files in {batch}: {exc}",flush=True)
    return archive


def recover_batch(batch):
    """Package a stopped batch from persisted duel results without rerunning it.

    Missing or unreadable results are recorded as incomplete, never counted
    as completed duels. Preserve the original manifest and source fingerprint.
    """
    batch=Path(batch).resolve()
    if not batch.is_dir():
        raise SystemExit(f"Working batch folder not found: {batch}")
    manifest=load_manifest(batch/"jobs.json")
    results=[]
    for job in manifest["jobs"]:
        folder=batch/f"duel_{job['number']:05d}"
        result=read_saved_result(folder/"result.json")
        identity={k:job[k] for k in ("number","seed","decks","policies","sides")}
        if result is None or any(result.get(k)!=v for k,v in identity.items()):
            result={**identity,"status":"incomplete",
                    "error":"No matching readable result was saved before recovery."}
        result=collect_log_metadata(folder,result)
        results.append(result)
    summary={"seed":manifest["seed"],"fingerprint":manifest.get("fingerprint"),
             "recovered":True,"expected_duels":len(manifest["jobs"]),
             **summarize(results),"duels":sorted(results,key=lambda r:r["number"])}
    write_json(batch/"summary.json",summary)
    archive=archive_batch(batch)
    print(f"Recovered: {summary['totals']}.",flush=True)
    print("Upload this ZIP for analysis:\n"+str(archive),flush=True)
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker",type=Path,help=argparse.SUPPRESS)
    parser.add_argument("--interactive",action="store_true")
    parser.add_argument("--gui-menu",type=Path,help=argparse.SUPPRESS)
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
    parser.add_argument("--modern-field-spells",action="store_true",help="allow one face-up Field Spell per player in new batches")
    parser.add_argument("--output",type=Path,default=ROOT)
    parser.add_argument("--jobs",type=Path,help="reuse an earlier batch ZIP or jobs.json")
    parser.add_argument("--recover",type=Path,help="archive a stopped batch directory without replaying duels")
    args = parser.parse_args()
    if args.recover:
        if args.worker or args.jobs:parser.error("--recover cannot be combined with --worker or --jobs")
        recover_batch(args.recover)
        return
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
    if args.gui_menu:
        write_json(args.gui_menu, {"menu":menu,"settings":previous_test(args,menu) or test_settings(args)})
        return
    if args.interactive and not args.jobs:
        choose_test(args,menu)
    if not 1 <= args.workers <= 32 or args.timeout < 1 or args.max_turns < 2:
        raise SystemExit("Invalid worker count, timeout or turn limit.")
    seed = args.seed if args.seed is not None else secrets.randbits(64)
    if args.jobs:
        manifest = load_manifest(args.jobs)
        jobs = manifest["jobs"]
        # Older manifests were recorded under the previous MR5 default.
        for job in jobs:
            job.setdefault("classic_field_spells",False)
        seed = manifest["seed"]
        imported = manifest.get("imported",{})
        IMPORTED.update(imported)
    else:
        if args.duels < 1 or any(deck != "random" and deck not in DECK_INFO and deck not in IMPORTED
                                for deck in (args.player1,args.player2)):
            raise SystemExit("Invalid deck ID or number of duels.")
        jobs = make_jobs(args.duels,seed,args.player1,args.player2,sorted(DECK_INFO),
                         True,(args.policy1,args.policy2))
        for job in jobs:
            job["classic_field_spells"]=not args.modern_field_spells
        used = {deck for job in jobs for deck in job["decks"]}
        imported = {deck:IMPORTED[deck] for deck in used if deck in IMPORTED}
    settings=test_settings(args)
    if args.jobs:
        # Remember the matchup actually replayed, not the CLI's default decks.
        settings=settings_from_manifest(manifest,settings)
        settings.update(duels=len(jobs),workers=args.workers,timeout=args.timeout,max_turns=args.max_turns,
                        modern_field_spells=not jobs[0].get("classic_field_spells",False))
    batch = args.output.resolve()/("batch_"+datetime.now().strftime("%Y%m%d-%H%M%S")+"_"+secrets.token_hex(3))
    batch.mkdir(parents=True)
    # Replayed manifests keep their exact jobs (including any legacy
    # duplicate seeds). Only new batches generate independent duel seeds.
    manifest = {"schema":1,"seed":seed,"fingerprint":code_fingerprint(),
                "unique_duel_seeds":len({job["seed"] for job in jobs}),
                "jobs":jobs,"imported":imported,"detailed":True,
                "max_turns":args.max_turns,"timeout":args.timeout,
                "test_settings":settings}
    write_json(batch/"jobs.json",manifest)
    started = time.perf_counter()
    results = []
    print(f"\nRunning {len(jobs)} duels using {args.workers} workers. Batch seed: {seed}",flush=True)
    print(f"Unique duel seeds: {manifest['unique_duel_seeds']}/{len(jobs)}",flush=True)
    print(f"Logs: {batch}",flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(run_job,batch/f"duel_{job['number']:05d}",
                    {**job,"install":str(install),"imported":imported,
                     "detailed":True,"max_turns":args.max_turns,"timeout":args.timeout},args.timeout):job for job in jobs}
        for future in as_completed(futures):
            job=futures[future]
            try:
                result=future.result()
            except Exception as exc:
                folder=batch/f"duel_{job['number']:05d}"
                # Even an unexpected per-job I/O failure need not discard the
                # rest of the batch. Salvage a worker result when possible.
                result=read_saved_result(folder/"result.json")
                if result is None:
                    result={k:job[k] for k in ("number","seed","decks","policies","sides")}
                    result.update(status="error",error=str(exc),traceback=traceback.format_exc())
                result=collect_log_metadata(folder,result)
                result.setdefault("review_errors",[]).append(f"Parent job error: {exc}")
            results.append(result)
            print(f"[{len(results)}/{len(jobs)}] Duel {result['number']}: {result['status']} "
                  f"winner={result.get('winner')} turns={result.get('turns','?')} "
                  f"({result.get('seconds',0):.2f}s)",flush=True)
            # Each duel already has an independent result file. Avoid
            # rewriting a growing summary after every single completion.
            if len(results)%10==0 and len(results)<len(jobs):
                checkpoint_summary(batch/"summary.json",{"seed":seed,"fingerprint":manifest["fingerprint"],
                           "expected_duels":len(jobs),**summarize(results),
                           "duels":sorted(results,key=lambda r:r["number"])})
    elapsed = time.perf_counter()-started
    summary = {"seed":seed,"fingerprint":manifest["fingerprint"],"seconds":round(elapsed,3),
               "duels_per_minute":round(60*len(results)/max(elapsed,.001),2),
               **summarize(results),"duels":sorted(results,key=lambda r:r["number"])}
    try:
        write_json(batch/"summary.json",summary)
        archive = archive_batch(batch)
    except OSError as exc:
        raise SystemExit(f"All duels have finished, but final output is locked or inaccessible: {exc}\n"
                         f"Working logs retained at {batch}\n"
                         f'After closing the program locking the files, run: Launch AI Simulation.bat --recover "{batch}"') from exc
    save_last_test(settings)
    print(f"\nFinished: {summary['totals']}. {elapsed:.1f} seconds; {summary['duels_per_minute']} duels/minute.")
    print("Upload this ZIP for analysis:\n"+str(archive))


if __name__ == "__main__":
    main()

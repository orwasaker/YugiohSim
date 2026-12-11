"""Stage 1B experimental visual bridge for local Medieval II campaign battles."""
import json
import struct
import time
from pathlib import Path
from medieval_bridge import begin, command_for, read_json, result_for, root_dir, main as manual_main
from medieval_duel_link import publish
from medieval_screen_model import sample, similar, role_matches, same_battle
import medieval_screen_windows as screen
from medieval_windows import open_simulator

ROOT = root_dir()
CONFIG = ROOT / "screen_profiles.json"

def say(*args):
    print(*args, flush=True)

def beep():
    try:
        import winsound
        winsound.Beep(850, 90)
    except Exception:
        pass

def config():
    value=read_json(CONFIG)
    return value if isinstance(value,dict) and value.get("version")==1 else {"version":1,"profiles":{},"console_scan":0x29}

def mark(hwnd, text):
    say(text, "Point with mouse, then press F8.")
    screen.wait_key(screen.F8,hwnd)
    point=screen.cursor(hwnd)
    beep()
    return point

def rectangle(hwnd, title):
    a=mark(hwnd,title+" - top left")
    b=mark(hwnd,title+" - bottom right")
    rect=[min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])]
    if rect[2]-rect[0]<12 or rect[3]-rect[1]<12:
        raise ValueError("Selection too small")
    return rect

def calibrate(side):
    cfg=config()
    say("Open an actual battle deployment screen as",side.upper(),"(not siege equipment).")
    say("Keep the game focused. F8 confirms each cursor point, F10 cancels.")
    say("Seven F8 presses: role marker corners, battle panel corners, Auto-resolve center, console marker corners.")
    say("Select a STATIC role-specific label/icon for the first rectangle, not army counts.")
    say("The full panel rectangle should include both armies and their names, but not animated campaign scenery.")
    say("Open the console yourself only after selecting the Auto-resolve center.")
    say("For the console marker, choose a static distinctive part of the OPEN console.")
    input("Press Enter here, then switch to Medieval II.")
    hwnd=screen.wait_key(screen.F8)
    # First press is the first corner, so no additional confirmation is needed.
    first=screen.cursor(hwnd)
    normal=screen.capture(hwnd)
    beep()
    last=mark(hwnd,"Role marker - bottom right")
    marker=[min(first[0],last[0]),min(first[1],last[1]),max(first[0],last[0]),max(first[1],last[1])]
    if marker[2]-marker[0]<12 or marker[3]-marker[1]<12:
        raise ValueError("Role marker too small")
    panel=rectangle(hwnd,"Battle panel")
    point=mark(hwnd,"Auto-resolve button CENTER (do not click)")
    before_console=screen.capture(hwnd)
    say("Now OPEN the game's console with your usual key.")
    console_rect=rectangle(hwnd,"OPEN console marker")
    opened=screen.capture(hwnd)
    console=sample(opened,console_rect)
    if similar(console,sample(before_console,console_rect)):
        raise ValueError("Console region did not visibly change; choose a different console marker.")
    if not (panel[0]<=point[0]<panel[2] and panel[1]<=point[1]<panel[3]):
        raise ValueError("Auto-resolve button is outside the battle panel")
    profile={"size":list(normal[:2]),"marker_rect":marker,"marker":sample(normal,marker),
             "panel_rect":panel,"auto_point":point,"console_rect":console_rect,"console_marker":console}
    cfg["profiles"][side]=profile
    publish(CONFIG,cfg)
    say("Profile saved:",side,". Close console manually before using the controller.")
    say("Calibrate both sides for automatic role detection. Press F10 to stop controller at any point.")

def events(request,seen):
    for path in sorted(ROOT.glob("event-"+request["id"]+"-*.json")):
        if path in seen: continue
        value=read_json(path)
        if not isinstance(value,dict) or value.get("id")!=request["id"]: continue
        seen.add(path)
        say("[SIM]",value.get("event"),value.get("outcome",""),value.get("reason",""),value.get("message",""))

def wait_result(request):
    seen=set()
    say("Waiting for duel start/result. Draw = rematch. F10 stops without applying a result.")
    while read_json(ROOT/"request.json")==request:
        if screen.key_down(screen.F10):
            return None
        events(request,seen)
        outcome=result_for(ROOT,request)
        if outcome: return outcome
        time.sleep(.3)
    return None

def resolve(hwnd, profile, identity, side, outcome, console_scan):
    command=command_for(side,outcome)
    say("[M2] Result:",outcome,"->",command)
    say("[M2] Returning to original battle. If focus fails, Alt+Tab to it.")
    if not screen.wait_return(hwnd):
        raise RuntimeError("Original window not available; no command sent")
    if not same_battle(screen.capture(hwnd),profile,identity):
        raise RuntimeError("Original battle panel no longer matches; no command sent")
    screen.tap(hwnd,console_scan)
    time.sleep(.5)
    frame=screen.capture(hwnd)
    if not similar(sample(frame,profile["console_rect"]),profile["console_marker"]):
        raise RuntimeError("Could not verify the console opened; no command typed")
    screen.type_command(hwnd,command)
    screen.tap(hwnd,0x1c)
    say("[M2] Native console command submitted.")
    time.sleep(.45)
    frame=screen.capture(hwnd)
    if not same_battle(frame,profile,identity):
        if not similar(sample(frame,profile["console_rect"]),profile["console_marker"]):
            raise RuntimeError("Unexpected screen after command; auto-resolve not clicked")
        screen.tap(hwnd,console_scan)
        time.sleep(.45)
    if not same_battle(screen.capture(hwnd),profile,identity):
        raise RuntimeError("Battle no longer matches; auto-resolve not clicked")
    screen.click(hwnd,profile["auto_point"])
    say("[M2] Auto-resolve clicked. Check native battle result.")

def save_frame(frame):
    w,h,raw=frame
    path=ROOT / "last-unmatched-screen.bmp"
    # Top-down 32-bit BGRA bitmap, no external dependencies.
    header=struct.pack("<2sIHHI",b"BM",54+len(raw),0,0,54)
    info=struct.pack("<IiiHHIIiiII",40,w,-h,1,32,0,len(raw),0,0,0,0)
    path.write_bytes(header+info+raw)
    say("Saved screen diagnostic:",path)


def run_controller(dry=False):
    cfg=config()
    profiles=cfg["profiles"]
    if not profiles:
        say("No battle profiles yet. Calibrate attacker and defender first.")
        return
    if (ROOT/"request.json").exists():
        say("A previous battle/test request exists. Use menu option 5 to clear it if it is finished.")
        return
    say("Controller ready. On the battle deployment screen press F8 to resolve by duel.")
    say("F10 exits. Only matching calibrated screens can start a linked duel.")
    previous=""
    next_scan=0.0
    while True:
        if screen.key_pressed(screen.F10): return
        pressed=screen.key_pressed(screen.F8)
        hwnd=screen.game_foreground()
        if not hwnd:
            if pressed: say("[M2] F8 detected but Medieval II is not focused.")
            time.sleep(.035); continue
        if not pressed and time.monotonic()<next_scan:
            time.sleep(.035); continue
        next_scan=time.monotonic()+.65
        frame=None
        if pressed:
            say("[M2] F8 detected.")
            while screen.key_down(screen.F8): time.sleep(.03)
        try:
            frame=screen.capture(hwnd)
            matches=role_matches(frame,profiles)
            current=" / ".join(matches)
            if current!=previous:
                if len(matches)==1: say("[M2] Battle screen recognized:",matches[0].upper())
                elif len(matches)>1: say("[M2] Ambiguous role markers; recalibrate.")
                previous=current
        except (RuntimeError,ValueError) as exc:
            matches=[]
            if str(exc)!=previous:
                say("[M2]",exc)
                previous=str(exc)
        if pressed:
            if len(matches)!=1:
                say("[M2] F8 ignored: no unique calibrated battle screen.")
                if frame is not None: save_frame(frame)
                continue
            side=matches[0]
            profile=profiles[side]
            identity=sample(frame,profile["panel_rect"],64,40)
            if dry:
                say("[TEST] Would start battle as",side,"; no game input or duel request.")
                continue
            request=begin(ROOT,side,auto_menu=True)
            say("[M2] Battle linked:",side,request["id"])
            open_simulator(Path(__file__).resolve().parent)
            outcome=wait_result(request)
            if not outcome:
                say("Pending request retained; no battle result applied.")
                return
            try:
                resolve(hwnd,profile,identity,side,outcome,int(cfg["console_scan"]))
            except (RuntimeError,ValueError,OSError) as exc:
                say("[M2] Automatic resolution stopped:",exc)
                say("Result retained. Verify the original battle and use",command_for(side,outcome),"manually if needed.")
                return
            # Do not silently retry an auto-resolve if it was ignored by the game.
            say("Check the Medieval II result. Return to this console and confirm before starting another battle.")
            if input("Battle resolved successfully? [y/N]: ").lower()!="y":
                say("Result retained; no automatic retry.")
                return
            if read_json(ROOT/"request.json")==request:
                (ROOT/"request.json").unlink()
            say("Ready for the next battle. F8 links; F10 exits.")
            previous=""
        time.sleep(.035)

def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    while True:
        say("\nMedieval II - Duel bridge (Stage 1B, experimental)")
        say("1 Start battle controller (F8)\n2 Calibrate attacker\n3 Calibrate defender\n4 Manual bridge test\n5 Clear old pending request\n6 Recognition-only test\n7 Set console key scan code\n0 Exit")
        option=input("> ").strip()
        try:
            if option=="1": run_controller()
            elif option=="2": calibrate("attacker")
            elif option=="3": calibrate("defender")
            elif option=="4": manual_main()
            elif option=="5":
                if input("Clear pending battle link? [y/N]: ").lower()=="y":
                    (ROOT/"request.json").unlink(missing_ok=True)
            elif option=="6": run_controller(dry=True)
            elif option=="7":
                cfg=config()
                value=int(input("Physical console key scan code in hex (default 29): "),16)
                if not 1<=value<=0x58: raise ValueError("Invalid scan code")
                cfg["console_scan"]=value
                publish(CONFIG,cfg)
            elif option=="0": return
        except (KeyboardInterrupt,RuntimeError,ValueError,OSError) as exc:
            say("Stopped:",str(exc) or "cancelled")

if __name__=="__main__":
    main()

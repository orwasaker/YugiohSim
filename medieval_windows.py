"""Windows convenience adapter: keyboard shortcut and normal window focus only."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import time

U = C.WinDLL("user32", use_last_error=True)
K = C.WinDLL("kernel32", use_last_error=True)
U.GetForegroundWindow.restype = W.HWND
U.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
U.GetWindowThreadProcessId.restype = W.DWORD
K.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
K.OpenProcess.restype = W.HANDLE
K.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]
K.QueryFullProcessImageNameW.restype = W.BOOL
K.CloseHandle.argtypes = [W.HANDLE]
U.GetWindowTextLengthW.argtypes = [W.HWND]
U.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
U.IsWindowVisible.argtypes = [W.HWND]
U.IsWindow.argtypes = [W.HWND]
U.IsIconic.argtypes = [W.HWND]
U.ShowWindow.argtypes = [W.HWND, C.c_int]
U.SetForegroundWindow.argtypes = [W.HWND]
U.MessageBoxW.argtypes = [W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT]
U.RegisterHotKey.argtypes = [W.HWND, C.c_int, W.UINT, W.UINT]
U.UnregisterHotKey.argtypes = [W.HWND, C.c_int]
U.PeekMessageW.argtypes = [C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT]
EnumProc = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
U.EnumWindows.argtypes = [EnumProc, W.LPARAM]

def process_name(hwnd):
    pid = W.DWORD()
    U.GetWindowThreadProcessId(hwnd, C.byref(pid))
    handle = K.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return ""
    try:
        size = W.DWORD(32768)
        buf = C.create_unicode_buffer(size.value)
        if K.QueryFullProcessImageNameW(handle, 0, buf, C.byref(size)):
            return Path(buf.value).name.lower()
        return ""
    finally:
        K.CloseHandle(handle)

def windows_matching(predicate):
    found = []
    @EnumProc
    def callback(hwnd, unused):
        if U.IsWindowVisible(hwnd):
            length = U.GetWindowTextLengthW(hwnd)
            if length:
                buf = C.create_unicode_buffer(length + 1)
                U.GetWindowTextW(hwnd, buf, length + 1)
                if predicate(hwnd, buf.value):
                    found.append(hwnd)
        return True
    U.EnumWindows(callback, 0)
    return found

def focus(hwnd):
    if not hwnd or not U.IsWindow(hwnd):
        return False
    if U.IsIconic(hwnd):
        U.ShowWindow(hwnd, 9)
    return bool(U.SetForegroundWindow(hwnd))

def wait_for_battle():
    # Alt+Y, no autorepeat. No action when another application's window is active.
    if not U.RegisterHotKey(None, 1, 0x0001 | 0x4000, ord("Y")):
        print("Alt+Y is unavailable. Use the launcher with --side attacker or --side defender.")
        return None, None
    try:
        msg = W.MSG()
        while True:
            if U.PeekMessageW(C.byref(msg), None, 0x0312, 0x0312, 1):
                hwnd = U.GetForegroundWindow()
                if not hwnd or process_name(hwnd) not in ("medieval2.exe", "kingdoms.exe"):
                    print("Alt+Y ignored: Medieval II is not the active application.", flush=True)
                    continue
                answer = U.MessageBoxW(None,
                    "Use a duel for this pending campaign battle?\n\n"
                    "YES: I am the attacker.\nNO: I am the defender.\nCANCEL: return without linking.",
                    "Medieval II - Duel resolution", 3 | 0x40000 | 0x10000)
                if answer == 6:
                    return hwnd, "attacker"
                if answer == 7:
                    return hwnd, "defender"
                return None, None
            time.sleep(0.1)
    finally:
        U.UnregisterHotKey(None, 1)

def open_simulator(workspace):
    matches = windows_matching(lambda hwnd, title: title.startswith("Yu-Gi-Oh! Simulator"))
    if len(matches) == 1:
        if not focus(matches[0]):
            print("Windows blocked automatic focus; switch to the simulator manually.")
    elif not matches:
        launcher = workspace / "Yu-gi-oh Simulator.vbs"
        if launcher.is_file():
            try:
                os.startfile(str(launcher))
            except OSError as exc:
                print("Simulator launch failed:", exc)
        else:
            print("Simulator launcher not found. Open it manually.")
    else:
        print("Multiple simulator windows found. Choose the correct deck menu manually.")

def show_outcome(battle_window, outcome, command):
    # Never type commands or click Auto-resolve in an unverified battle window.
    if battle_window and process_name(battle_window) in ("medieval2.exe", "kingdoms.exe"):
        focus(battle_window)
    U.MessageBoxW(None,
        "Duel result: " + outcome + "\n\nReturn to the SAME pending Medieval II battle.\n"
        "Enter: " + command + "\nThen click Auto-resolve.\n\n"
        "Confirm consumption in the bridge console only after the battle resolves.",
        "Medieval II - Duel result", 0x40000 | 0x10000)

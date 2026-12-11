"""Windows screen/keyboard adapter for an explicitly selected offline campaign battle."""
import ctypes as C
from ctypes import wintypes as W
import time
from medieval_windows import U, process_name, focus

G = C.WinDLL("gdi32", use_last_error=True)
U.GetAsyncKeyState.argtypes = [C.c_int]
U.GetAsyncKeyState.restype = C.c_short
U.GetClientRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
U.ClientToScreen.argtypes = [W.HWND, C.POINTER(W.POINT)]
U.GetCursorPos.argtypes = [C.POINTER(W.POINT)]
U.SetCursorPos.argtypes = [C.c_int, C.c_int]
U.GetDC.argtypes = [W.HWND]
U.GetDC.restype = W.HDC
U.ReleaseDC.argtypes = [W.HWND, W.HDC]
U.GetKeyboardLayout.argtypes = [W.DWORD]
U.GetKeyboardLayout.restype = W.HANDLE
U.VkKeyScanExW.argtypes = [W.WCHAR, W.HANDLE]
U.VkKeyScanExW.restype = C.c_short
U.MapVirtualKeyExW.argtypes = [W.UINT, W.UINT, W.HANDLE]
U.MapVirtualKeyExW.restype = W.UINT
G.CreateCompatibleDC.argtypes = [W.HDC]
G.CreateCompatibleDC.restype = W.HDC
G.CreateCompatibleBitmap.argtypes = [W.HDC, C.c_int, C.c_int]
G.CreateCompatibleBitmap.restype = W.HANDLE
G.SelectObject.argtypes = [W.HDC, W.HANDLE]
G.SelectObject.restype = W.HANDLE
G.DeleteObject.argtypes = [W.HANDLE]
G.DeleteDC.argtypes = [W.HDC]
G.BitBlt.argtypes = [W.HDC,C.c_int,C.c_int,C.c_int,C.c_int,W.HDC,C.c_int,C.c_int,W.DWORD]

class BitmapHeader(C.Structure):
    _fields_ = [("size",W.DWORD),("width",W.LONG),("height",W.LONG),
                ("planes",W.WORD),("bits",W.WORD),("compression",W.DWORD),
                ("image_size",W.DWORD),("x",W.LONG),("y",W.LONG),
                ("used",W.DWORD),("important",W.DWORD)]
G.GetDIBits.argtypes = [W.HDC,W.HANDLE,W.UINT,W.UINT,C.c_void_p,C.POINTER(BitmapHeader),W.UINT]
G.GetDIBits.restype = C.c_int

UPTR = C.c_size_t
class Mouse(C.Structure):
    _fields_ = [("dx",W.LONG),("dy",W.LONG),("data",W.DWORD),("flags",W.DWORD),("time",W.DWORD),("extra",UPTR)]
class Keyboard(C.Structure):
    _fields_ = [("vk",W.WORD),("scan",W.WORD),("flags",W.DWORD),("time",W.DWORD),("extra",UPTR)]
class Hardware(C.Structure):
    _fields_ = [("message",W.DWORD),("low",W.WORD),("high",W.WORD)]
class InputUnion(C.Union):
    _fields_ = [("mouse",Mouse),("keyboard",Keyboard),("hardware",Hardware)]
class Input(C.Structure):
    _fields_ = [("type",W.DWORD),("u",InputUnion)]
U.SendInput.argtypes = [W.UINT,C.POINTER(Input),C.c_int]
U.SendInput.restype = W.UINT

try:
    U.SetProcessDPIAware()
except AttributeError:
    pass

F8 = 0x77
F9 = 0x78
F10 = 0x79

def game_foreground():
    hwnd = U.GetForegroundWindow()
    return hwnd if hwnd and process_name(hwnd) in ("medieval2.exe","kingdoms.exe") else None

def require_focus(hwnd):
    if not hwnd or game_foreground() != hwnd:
        raise RuntimeError("Medieval II is not the active window")

def key_down(vk):
    return bool(U.GetAsyncKeyState(vk) & 0x8000)

def key_pressed(vk):
    # High bit catches held keys; low bit also catches quick presses between polls.
    return bool(U.GetAsyncKeyState(vk) & 0x8001)

def wait_key(vk, hwnd=None):
    while True:
        if key_down(F10):
            raise KeyboardInterrupt
        active = game_foreground()
        if active and (hwnd is None or hwnd == active) and key_down(vk):
            while key_down(vk):
                time.sleep(.035)
            return active
        time.sleep(.035)

def geometry(hwnd):
    rect, point = W.RECT(), W.POINT()
    if not U.GetClientRect(hwnd,C.byref(rect)) or not U.ClientToScreen(hwnd,C.byref(point)):
        raise RuntimeError("Could not read game window dimensions")
    return point.x,point.y,rect.right-rect.left,rect.bottom-rect.top

def cursor(hwnd):
    require_focus(hwnd)
    x,y,w,h = geometry(hwnd)
    point = W.POINT()
    U.GetCursorPos(C.byref(point))
    return [point.x-x,point.y-y]

def capture(hwnd):
    require_focus(hwnd)
    x,y,w,h = geometry(hwnd)
    if w<300 or h<200 or w*h>18000000:
        raise RuntimeError("Unsupported game window dimensions")
    dc = U.GetDC(None)
    mem = G.CreateCompatibleDC(dc)
    bitmap = G.CreateCompatibleBitmap(dc,w,h)
    old = None
    try:
        if not dc or not mem or not bitmap:
            raise RuntimeError("Screen capture allocation failed")
        old = G.SelectObject(mem,bitmap)
        if not G.BitBlt(mem,0,0,w,h,dc,x,y,0x00CC0020):
            raise RuntimeError("Screen capture failed. Use windowed mode.")
        G.SelectObject(mem,old)
        old = None
        header = BitmapHeader(C.sizeof(BitmapHeader),w,-h,1,32,0,w*h*4,0,0,0,0)
        data = C.create_string_buffer(w*h*4)
        if G.GetDIBits(mem,bitmap,0,h,data,C.byref(header),0) != h:
            raise RuntimeError("Cannot read screen pixels")
        require_focus(hwnd)
        raw = data.raw
        if len(set(raw[::max(4, ((w*h)//1000)*4)]))<3:
            raise RuntimeError("Capture appears blank. Try windowed mode.")
        return w,h,raw
    finally:
        if old:
            G.SelectObject(mem,old)
        if bitmap:
            G.DeleteObject(bitmap)
        if mem:
            G.DeleteDC(mem)
        if dc:
            U.ReleaseDC(None,dc)

def inject(item):
    if U.SendInput(1,C.byref(item),C.sizeof(Input)) != 1:
        raise RuntimeError("Windows rejected input. Check game/bridge privilege levels.")

def scan_key(hwnd, scan, up=False):
    if not up:
        require_focus(hwnd)
    event = Input()
    event.type = 1
    event.u.keyboard = Keyboard(0,scan,8|(2 if up else 0),0,0)
    inject(event)

def tap(hwnd, scan):
    scan_key(hwnd,scan)
    time.sleep(.035)
    scan_key(hwnd,scan,True)
    time.sleep(.045)

def type_command(hwnd, command):
    # Use the actual game's keyboard layout, including the underscore and German Y/Z.
    layout = U.GetKeyboardLayout(U.GetWindowThreadProcessId(hwnd,None))
    for ch in command:
        require_focus(hwnd)
        v = U.VkKeyScanExW(ch,layout)
        if v == -1 or (v >> 8) & ~1:
            raise RuntimeError("Cannot type command using the current keyboard layout")
        scan = U.MapVirtualKeyExW(v & 255,0,layout)
        if not scan:
            raise RuntimeError("Cannot map keyboard key")
        shifted = bool((v >> 8)&1)
        if shifted:
            scan_key(hwnd,0x2a)
        try:
            tap(hwnd,scan)
        finally:
            if shifted:
                scan_key(hwnd,0x2a,True)

def click(hwnd, point):
    require_focus(hwnd)
    x,y,w,h = geometry(hwnd)
    if not (0<=point[0]<w and 0<=point[1]<h):
        raise RuntimeError("Auto-resolve coordinate outside game window")
    if not U.SetCursorPos(x+point[0],y+point[1]):
        raise RuntimeError("Cannot position mouse")
    time.sleep(.13)
    require_focus(hwnd)
    for flags in (2,4):
        event = Input()
        event.type = 0
        event.u.mouse = Mouse(0,0,0,flags,0,0)
        inject(event)
        time.sleep(.06)

def wait_return(hwnd, timeout=60):
    focus(hwnd)
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if key_down(F10):
            return False
        if game_foreground()==hwnd:
            time.sleep(.6)
            return game_foreground()==hwnd
        time.sleep(.1)
    return False

"""Drive the game window: click / type / key.  Coordinates are physical pixels relative to the window.

usage: python uinput.py click X Y | rclick X Y | dclick X Y | move X Y | type TEXT | key NAME [NAME...] | focus
"""
import ctypes, sys, time
from ctypes import wintypes

u32 = ctypes.windll.user32
u32.SetProcessDPIAware()

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_KEYUP, KEYEVENTF_UNICODE, KEYEVENTF_SCANCODE = 2, 4, 8
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 2, 4
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 8, 16


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG), ('mouseData', wintypes.DWORD),
                ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wintypes.WORD), ('wScan', wintypes.WORD), ('dwFlags', wintypes.DWORD),
                ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]


class _I(ctypes.Union):
    _fields_ = [('mi', MOUSEINPUT), ('ki', KEYBDINPUT), ('pad', ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [('type', wintypes.DWORD), ('u', _I)]


def send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    u32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def find_window():
    hwnd = u32.FindWindowW(None, 'Element Client')
    return hwnd


def focus():
    h = find_window()
    if h:
        u32.ShowWindow(h, 9)
        u32.SetForegroundWindow(h)
    return h


def win_origin():
    h = find_window()
    r = wintypes.RECT()
    pt = wintypes.POINT(0, 0)
    u32.ClientToScreen(h, ctypes.byref(pt))
    return pt.x, pt.y


def mouse(flags):
    i = INPUT(); i.type = INPUT_MOUSE; i.u.mi.dwFlags = flags
    return i


def click(x, y, right=False, double=False):
    focus(); time.sleep(0.15)
    ox, oy = win_origin()
    u32.SetCursorPos(ox + x, oy + y); time.sleep(0.1)
    d, up = (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP) if right else (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)
    for _ in range(2 if double else 1):
        send(mouse(d)); time.sleep(0.05); send(mouse(up)); time.sleep(0.08)


VK = {'enter': 0x0D, 'tab': 0x09, 'esc': 0x1B, 'back': 0x08, 'space': 0x20, 'left': 0x25, 'up': 0x26,
      'right': 0x27, 'down': 0x28, 'f1': 0x70, 'w': 0x57, 'a': 0x41, 's': 0x53, 'd': 0x44, 'del': 0x2E}


def key(name, hold=0.05):
    vk = VK[name.lower()] if name.lower() in VK else ord(name.upper())
    sc = u32.MapVirtualKeyW(vk, 0)
    a = INPUT(); a.type = INPUT_KEYBOARD; a.u.ki.wVk = vk; a.u.ki.wScan = sc
    b = INPUT(); b.type = INPUT_KEYBOARD; b.u.ki.wVk = vk; b.u.ki.wScan = sc; b.u.ki.dwFlags = KEYEVENTF_KEYUP
    send(a); time.sleep(hold); send(b); time.sleep(0.05)


def type_text(t):
    for ch in t:
        a = INPUT(); a.type = INPUT_KEYBOARD; a.u.ki.wScan = ord(ch); a.u.ki.dwFlags = KEYEVENTF_UNICODE
        b = INPUT(); b.type = INPUT_KEYBOARD; b.u.ki.wScan = ord(ch); b.u.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
        send(a, b); time.sleep(0.05)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'click':
        click(int(sys.argv[2]), int(sys.argv[3]))
    elif cmd == 'rclick':
        click(int(sys.argv[2]), int(sys.argv[3]), right=True)
    elif cmd == 'dclick':
        click(int(sys.argv[2]), int(sys.argv[3]), double=True)
    elif cmd == 'type':
        focus(); time.sleep(0.1); type_text(sys.argv[2])
    elif cmd == 'key':
        focus(); time.sleep(0.1)
        for k in sys.argv[2:]:
            hold = 0.05
            if ':' in k:
                k, hold = k.split(':'); hold = float(hold)
            key(k, hold)
    elif cmd == 'drag':
        focus(); time.sleep(0.15)
        ox, oy = win_origin()
        x1, y1, x2, y2 = map(int, sys.argv[2:6])
        u32.SetCursorPos(ox + x1, oy + y1); time.sleep(0.15)
        send(mouse(MOUSEEVENTF_LEFTDOWN)); time.sleep(0.2)
        for k in range(1, 11):
            u32.SetCursorPos(ox + x1 + (x2 - x1) * k // 10, oy + y1 + (y2 - y1) * k // 10); time.sleep(0.03)
        time.sleep(0.2); send(mouse(MOUSEEVENTF_LEFTUP)); time.sleep(0.1)
    elif cmd == 'wheel':
        focus(); time.sleep(0.1)
        n = int(sys.argv[2])
        for _ in range(abs(n)):
            i = INPUT(); i.type = INPUT_MOUSE; i.u.mi.dwFlags = 0x0800; i.u.mi.mouseData = (120 if n > 0 else -120) & 0xffffffff
            send(i); time.sleep(0.05)
    elif cmd == 'move':                 # hover (tooltips)
        focus(); time.sleep(0.1)
        ox, oy = win_origin()
        u32.SetCursorPos(ox + int(sys.argv[2]) + 3, oy + int(sys.argv[3])); time.sleep(0.1)
        u32.SetCursorPos(ox + int(sys.argv[2]), oy + int(sys.argv[3]))
    elif cmd == 'focus':
        print(focus(), win_origin())

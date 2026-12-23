"""Click and paste into the visible WeChat window. Sends only after the title matches."""

import ctypes
import time
from ctypes import wintypes

import pyperclip

from momo_wx.observe import find_text, recognize
from momo_wx.policy import check_chat, check_text
from momo_wx.screen import capture, find_main_window, focus

user32 = ctypes.windll.user32
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
KEYEVENTF_KEYUP = 0x0002
VK_CONTROL = 0x11
VK_RETURN = 0x0D
VK_V = 0x56
VK_F = 0x46
VK_A = 0x41


class ActError(Exception):
    pass


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUTUNION)]


def _send(inputs):
    array = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise ActError("input was not delivered")


def click_screen(x, y):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    down = INPUT(type=INPUT_MOUSE, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, None)))
    up = INPUT(type=INPUT_MOUSE, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, None)))
    _send((down, up))


def _key(vk, up=False):
    flags = KEYEVENTF_KEYUP if up else 0
    return INPUT(type=INPUT_KEYBOARD, union=INPUTUNION(ki=KEYBDINPUT(vk, 0, flags, 0, None)))


def hotkey(*keys):
    _send(tuple(_key(key) for key in keys) + tuple(_key(key, up=True) for key in reversed(keys)))


def paste_text(text):
    pyperclip.copy(text)
    time.sleep(0.1)
    hotkey(VK_CONTROL, VK_V)


def _shot(window, path):
    focus(window)
    time.sleep(0.2)
    fresh = find_main_window()
    capture(fresh, path)
    return fresh, recognize(path)


def open_chat(who, shot_dir):
    window = find_main_window()
    focus(window)
    time.sleep(0.3)
    image = shot_dir / "before.png"
    capture(window, image)
    rows = recognize(image)
    hit = find_text(rows, who, max_x=int(window["width"] * 0.4))
    focus(window)
    time.sleep(0.15)
    if hit is None:
        hotkey(VK_CONTROL, VK_F)
        time.sleep(0.2)
        hotkey(VK_CONTROL, VK_A)
        paste_text(who)
        time.sleep(0.4)
        hotkey(VK_RETURN)
    else:
        click_screen(window["left"] + hit["x"] + hit["w"] / 2, window["top"] + hit["y"] + hit["h"] / 2)
    time.sleep(0.8)
    opened, opened_rows = _shot(find_main_window(), shot_dir / "opened.png")
    title = find_text(opened_rows, who, min_x=int(opened["width"] * 0.3), max_x=opened["width"])
    if title is None or title["y"] > opened["height"] * 0.2:
        raise ActError(f"opened chat title is not {who}; nothing was sent")
    return opened, opened_rows


def send_text(who, text, allow, shot_dir):
    name = check_chat(who, allow)
    body = check_text(text)
    window, opened_rows = open_chat(name, shot_dir)
    focus(window)
    click_screen(
        window["left"] + window["width"] * 0.68,
        window["top"] + window["height"] * 0.86,
    )
    time.sleep(0.2)
    paste_text(body)
    time.sleep(0.3)
    button = None
    for row in opened_rows:
        if row["text"] in ("发送", "发") and row["x"] > window["width"] * 0.75 and row["y"] > window["height"] * 0.75:
            button = row
    if button is not None:
        click_screen(window["left"] + button["x"] + button["w"] / 2, window["top"] + button["y"] + button["h"] / 2)
    else:
        hotkey(VK_RETURN)
    time.sleep(0.8)
    after, rows = _shot(find_main_window(), shot_dir / "after.png")
    visible = find_text(rows, body[:12], min_x=int(after["width"] * 0.3))
    if visible is None:
        raise ActError("title matched, but the sent text is not visible yet")
    return {"chat": name, "text": body, "image": str(shot_dir / "after.png")}

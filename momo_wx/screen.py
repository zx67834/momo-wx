"""Find the logged-in Weixin window and copy what is on screen."""

import ctypes
from ctypes import wintypes
from pathlib import Path

import psutil

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32
user32.SetProcessDPIAware()

SW_RESTORE = 9
SRCCOPY = 0x00CC0020


class ScreenError(Exception):
    pass


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def _text(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _class_name(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def find_main_window():
    pids = {
        proc.info["pid"]
        for proc in psutil.process_iter(["pid", "name"])
        if (proc.info["name"] or "").lower() == "weixin.exe"
    }
    if not pids:
        raise ScreenError("Weixin.exe is not running")
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lp):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in pids or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        if _text(hwnd) != "微信":
            return True
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width, height = rect.right - rect.left, rect.bottom - rect.top
        if width < 600 or height < 400:
            return True
        found.append((hwnd, rect.left, rect.top, width, height, _class_name(hwnd)))
        return True

    user32.EnumWindows(visit, 0)
    if not found:
        raise ScreenError("Weixin main window is minimized or not visible")
    hwnd, left, top, width, height, class_name = max(found, key=lambda item: item[3] * item[4])
    return {
        "hwnd": hwnd,
        "left": left,
        "top": top,
        "width": width,
        "height": height,
        "class_name": class_name,
    }


def capture(window, path):
    left, top, width, height = window["left"], window["top"], window["width"], window["height"]
    screen = user32.GetDC(0)
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, width, height)
    old = gdi32.SelectObject(memory, bitmap)
    if not gdi32.BitBlt(memory, 0, 0, width, height, screen, left, top, SRCCOPY):
        raise ScreenError("screen copy failed")
    header = BITMAPINFOHEADER()
    header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    header.biWidth = width
    header.biHeight = -height
    header.biPlanes = 1
    header.biBitCount = 32
    pixels = (ctypes.c_ubyte * (width * height * 4))()
    lines = gdi32.GetDIBits(memory, bitmap, 0, height, pixels, ctypes.byref(header), 0)
    gdi32.SelectObject(memory, old)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memory)
    user32.ReleaseDC(0, screen)
    if lines == 0:
        raise ScreenError("screen pixels are empty")
    from PIL import Image

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.frombuffer("RGBA", (width, height), bytes(pixels), "raw", "BGRA", 0, 1).save(target)
    return target


def focus(window):
    hwnd = window["hwnd"]
    user32.ShowWindow(hwnd, SW_RESTORE)
    foreground = user32.GetForegroundWindow()
    current = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(foreground, None)
    user32.AttachThreadInput(other, current, True)
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    user32.AttachThreadInput(other, current, False)

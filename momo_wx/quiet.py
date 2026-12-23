"""Send through WeChat 4.1 controls without taking the mouse or the keyboard."""

import ctypes
from ctypes import wintypes

import psutil

from momo_wx.policy import check_chat, check_text

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


class QuietError(Exception):
    pass


kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
user32.OpenClipboard.argtypes = [ctypes.c_void_p]
user32.GetClipboardData.argtypes = [ctypes.c_uint]
user32.GetClipboardData.restype = ctypes.c_void_p
user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
user32.SetClipboardData.restype = ctypes.c_void_p
user32.EmptyClipboard.argtypes = []
user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
user32.RegisterClipboardFormatW.restype = wintypes.UINT
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_ulonglong]


def _title(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _class_name(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _size(hwnd):
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.right - rect.left, rect.bottom - rect.top


def _show_without_activate(hwnd):
    """Show a minimized main window on its current desktop without taking the foreground."""
    import time

    previous = user32.GetForegroundWindow()
    user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
    time.sleep(0.4)
    if user32.GetForegroundWindow() == hwnd and previous and previous != hwnd:
        _return_foreground(previous)
    if user32.IsIconic(hwnd):
        raise QuietError("微信还是最小化的，这次没有发送")
    width, height = _size(hwnd)
    if width < 400 or height < 300:
        raise QuietError("微信窗口没有展开，这次没有发送")
    return hwnd


def _main_hwnd():
    pids = {
        proc.info["pid"]
        for proc in psutil.process_iter(["pid", "name"])
        if (proc.info["name"] or "").lower() == "weixin.exe"
    }
    open_windows = []
    minimized = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in pids or not user32.IsWindowVisible(hwnd):
            return True
        if _title(hwnd) != "微信" or "Qt" not in _class_name(hwnd):
            return True
        if user32.IsIconic(hwnd):
            minimized.append(int(hwnd))
            return True
        width, height = _size(hwnd)
        if width >= 400 and height >= 300:
            open_windows.append(int(hwnd))
        return True

    user32.EnumWindows(visit, 0)
    if open_windows:
        return open_windows[0]
    if minimized:
        return _show_without_activate(minimized[0])
    raise QuietError("微信主窗口没开着。缩到托盘里时不会把它弹出来，所以这次没有发送")


def _walk(root):
    edit = None
    send_button = None
    cells = {}

    def visit(ctrl, depth):
        nonlocal edit, send_button
        if depth > 22:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            class_name = child.ClassName or ""
            name = child.Name or ""
            if class_name == "mmui::ChatInputField":
                edit = child
            elif class_name == "mmui::XOutlineButton" and name == "发送":
                send_button = child
            elif class_name == "mmui::ChatSessionCell":
                cells.setdefault(name.split("\n", 1)[0], child)
            visit(child, depth + 1)

    visit(root, 1)
    return edit, send_button, cells


def _post_click(hwnd, control):
    """Click a control with a posted mouse message, which does not activate the window."""
    rect = control.BoundingRectangle
    point = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
    if not user32.ScreenToClient(hwnd, ctypes.byref(point)):
        raise QuietError("没法点到控件")
    packed = (point.y << 16) | (point.x & 0xFFFF)
    user32.PostMessageW(hwnd, 0x0201, 0x0001, packed)
    user32.PostMessageW(hwnd, 0x0202, 0, packed)


def _type_text(hwnd, text):
    for char in text:
        user32.PostMessageW(hwnd, 0x0102, ord(char), 1)


def _alloc(data):
    handle = kernel32.GlobalAlloc(0x0002, len(data))
    if not handle:
        raise QuietError("内存不够，没有发送")
    pointer = kernel32.GlobalLock(handle)
    if not pointer:
        kernel32.GlobalFree(handle)
        raise QuietError("内存锁不上，没有发送")
    ctypes.memmove(pointer, data, len(data))
    kernel32.GlobalUnlock(handle)
    return handle


def _put_clipboard(items, required):
    """Put formats on the clipboard. `required` formats must be accepted."""
    if not user32.OpenClipboard(None):
        for _, handle in items:
            kernel32.GlobalFree(handle)
        raise QuietError("剪贴板打不开，没有发送")
    try:
        user32.EmptyClipboard()
        accepted = set()
        for fmt, handle in items:
            if user32.SetClipboardData(fmt, handle):
                accepted.add(fmt)
            else:
                kernel32.GlobalFree(handle)
        missing = [fmt for fmt in required if fmt not in accepted]
        if missing:
            raise QuietError("附件没放进剪贴板，没有发送")
    finally:
        user32.CloseClipboard()


def _empty_clipboard():
    if not user32.OpenClipboard(None):
        return
    try:
        user32.EmptyClipboard()
    finally:
        user32.CloseClipboard()


def _clipboard_text():
    CF_UNICODETEXT = 13
    if not user32.OpenClipboard(None):
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return None
        text = ctypes.wstring_at(pointer)
        kernel32.GlobalUnlock(handle)
        return text
    finally:
        user32.CloseClipboard()


def _set_clipboard_text(text):
    CF_UNICODETEXT = 13
    data = (text + "\0").encode("utf-16-le")
    handle = kernel32.GlobalAlloc(0x0002, len(data))
    pointer = kernel32.GlobalLock(handle)
    ctypes.memmove(pointer, data, len(data))
    kernel32.GlobalUnlock(handle)
    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(handle)
        return
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(CF_UNICODETEXT, handle):
            kernel32.GlobalFree(handle)
    finally:
        user32.CloseClipboard()


def _set_clipboard_image(path):
    import io

    from PIL import Image

    image = Image.open(path).convert("RGB")
    bmp = io.BytesIO()
    image.save(bmp, "BMP")
    png = io.BytesIO()
    image.save(png, "PNG")
    png_format = user32.RegisterClipboardFormatW("PNG")
    items = [(_alloc(bmp.getvalue()[14:]), 8)]
    if png_format:
        items.append((_alloc(png.getvalue()), png_format))
    # _put_clipboard wants (format, handle)
    _put_clipboard([(fmt, handle) for handle, fmt in items], {8})


def _set_clipboard_files(paths):
    import struct
    from pathlib import Path

    CF_HDROP = 15
    files = "\0".join(str(Path(path).resolve()) for path in paths)
    payload = (files + "\0\0").encode("utf-16-le")
    header = struct.pack("<IIIII", 20, 0, 0, 0, 1)
    items = [(CF_HDROP, _alloc(header + payload))]
    effect = user32.RegisterClipboardFormatW("Preferred DropEffect")
    if effect:
        items.append((effect, _alloc(struct.pack("<I", 1))))
    _put_clipboard(items, {CF_HDROP})


def _paste(hwnd):
    """Paste into WeChat. Ctrl is held briefly so the posted V is a shortcut, not the letter v."""
    import time

    user32.keybd_event(0x11, 0, 0, 0)
    try:
        time.sleep(0.05)
        _key(hwnd, 0x56, True)
        time.sleep(0.05)
        _key(hwnd, 0x56, False)
    finally:
        time.sleep(0.05)
        user32.keybd_event(0x11, 0, 2, 0)


def _key(hwnd, key, down):
    user32.PostMessageW(hwnd, 0x0100 if down else 0x0101, key, 0)


def _find_search(root):
    found = None

    def visit(ctrl, depth):
        nonlocal found
        if found is not None or depth > 22:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            class_name = child.ClassName or ""
            name = child.Name or ""
            if class_name == "mmui::XValidatorTextEdit" or (name == "搜索" and "Edit" in (child.ControlTypeName or "")):
                found = child
                return
            visit(child, depth + 1)

    visit(root, 1)
    return found


def _search_open(hwnd, root, who):
    """Open a chat from the search box. Keys are posted to WeChat, not typed into the user's window."""
    import time

    from wxauto4 import uia

    _key(hwnd, 0x11, True)
    _key(hwnd, 0x46, True)
    _key(hwnd, 0x46, False)
    _key(hwnd, 0x11, False)
    time.sleep(0.3)
    if user32.GetForegroundWindow() == hwnd:
        raise QuietError("搜索时微信跑到了前台，没有发送")
    search = _find_search(uia.ControlFromHandle(hwnd))
    if search is None or not search.HasKeyboardFocus:
        if search is not None:
            _post_click(hwnd, search)
            time.sleep(0.3)
            search = _find_search(uia.ControlFromHandle(hwnd))
    if search is None or not search.HasKeyboardFocus:
        _key(hwnd, 0x1B, True)
        _key(hwnd, 0x1B, False)
        raise QuietError("搜索框没有获得输入，没有发送，避免把字打进当前聊天")
    _type_text(hwnd, who)
    time.sleep(0.4)
    _key(hwnd, 0x0D, True)
    _key(hwnd, 0x0D, False)
    time.sleep(0.6)


def _clear_input(hwnd):
    for message, key in ((0x0100, 0x11), (0x0100, 0x41), (0x0101, 0x41), (0x0101, 0x11), (0x0100, 0x08), (0x0101, 0x08)):
        user32.PostMessageW(hwnd, message, key, 0)


def _return_foreground(previous):
    foreground = user32.GetForegroundWindow()
    if foreground == previous:
        return False
    current = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(foreground, None)
    user32.AttachThreadInput(other, current, True)
    user32.SetForegroundWindow(previous)
    user32.AttachThreadInput(other, current, False)
    return True


def _contains(root, text):
    found = False

    def visit(ctrl, depth):
        nonlocal found
        if found or depth > 24:
            return
        if text and text in (ctrl.Name or ""):
            found = True
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            visit(child, depth + 1)

    visit(root, 1)
    return found


def send_quiet(who, text, allow):
    """Write into the open composer and press 发送 without SetForegroundWindow."""
    import time

    from wxauto4 import uia

    name = check_chat(who, allow)
    body = check_text(text)
    hwnd = _main_hwnd()
    previous_foreground = user32.GetForegroundWindow()
    if previous_foreground == hwnd:
        raise QuietError("微信正在前台，这次不发送，避免抢键盘")
    root = uia.ControlFromHandle(hwnd)
    edit, button, cells = _walk(root)
    if edit is None:
        raise QuietError("找不到输入框")
    previous_chat = edit.Name or ""
    switched = False
    try:
        if user32.GetForegroundWindow() == hwnd:
            raise QuietError("微信正在前台，这次不发送，避免抢键盘")
        if previous_chat != name:
            cell = cells.get(name)
            if cell is not None:
                _post_click(hwnd, cell)
            else:
                _search_open(hwnd, root, name)
            switched = True
            time.sleep(0.5)
            if user32.GetForegroundWindow() == hwnd:
                raise QuietError("切换会话时微信跑到了前台，没有发送")
            root = uia.ControlFromHandle(hwnd)
            edit, button, _cells = _walk(root)
        if edit is None or (edit.Name or "") != name:
            raise QuietError(f"没有打开{name}，没有发送")
        if button is None:
            raise QuietError("找不到发送按钮")
        value = edit.GetPattern(uia.PatternId.ValuePattern)
        draft = "" if value is None else (value.Value or "")
        if draft.strip():
            raise QuietError("输入框里已有内容，没有发送")
        _post_click(hwnd, edit)
        time.sleep(0.3)
        if user32.GetForegroundWindow() == hwnd:
            raise QuietError("点输入框时微信跑到了前台，没有发送")
        _type_text(hwnd, body)
        time.sleep(0.2)
        _post_click(hwnd, button)
        time.sleep(0.6)
        root = uia.ControlFromHandle(hwnd)
        edit, _button, _cells = _walk(root)
        pattern = None if edit is None else edit.GetPattern(uia.PatternId.ValuePattern)
        still_there = pattern is not None and body == (pattern.Value or "")
        sent = _contains(root, body)
        if still_there and not sent:
            _clear_input(hwnd)
            raise QuietError("文字还留在输入框里，没有发出去")
        if not sent:
            raise QuietError("发送按钮已点，但还没有在控件里看到这句话")
        return {"chat": name, "text": body, "stole_focus": user32.GetForegroundWindow() == hwnd}
    finally:
        if switched and previous_chat and previous_chat != name:
            try:
                root = uia.ControlFromHandle(hwnd)
                _edit, _button, cells = _walk(root)
                cell = cells.get(previous_chat)
                if cell is not None:
                    _post_click(hwnd, cell)
                    time.sleep(0.3)
            except Exception:
                pass
        _return_foreground(previous_foreground)


def _edit_draft(edit):
    from wxauto4 import uia

    if edit is None:
        return ""
    value = edit.GetPattern(uia.PatternId.ValuePattern)
    return "" if value is None else (value.Value or "")


def _backspace(hwnd, count):
    for _ in range(count):
        _key(hwnd, 0x08, True)
        _key(hwnd, 0x08, False)


def _cell_clickable(hwnd, cell):
    rect = cell.BoundingRectangle
    if rect.right <= rect.left or rect.bottom <= rect.top:
        return False
    window = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(window))
    cx = (rect.left + rect.right) // 2
    cy = (rect.top + rect.bottom) // 2
    return window.left <= cx < window.right and window.top <= cy < window.bottom


def _composer_sig(root, edit, filename):
    """Class counts around the composer. Filenames are only used as a yes/no match."""
    if edit is None:
        return (0, 0, (), False)
    rect = edit.BoundingRectangle
    top = rect.top - 220
    bottom = rect.bottom + 40
    left = rect.left - 40
    right = rect.right + 40
    classes = []
    images = 0
    named = False
    needle = (filename or "").lower()

    def visit(ctrl, depth):
        nonlocal images, named
        if depth > 24:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            crect = child.BoundingRectangle
            width = crect.right - crect.left
            height = crect.bottom - crect.top
            cx = (crect.left + crect.right) // 2
            cy = (crect.top + crect.bottom) // 2
            if width > 0 and height > 0 and left <= cx <= right and top <= cy <= bottom:
                cls = child.ClassName or ""
                if cls and cls != "mmui::ChatInputField":
                    classes.append(cls)
                    if "Image" in cls or "Video" in cls or "Thumb" in cls:
                        images += 1
                if needle and needle in (child.Name or "").lower():
                    named = True
            visit(child, depth + 1)

    visit(root, 1)
    return (len(classes), images, tuple(classes), named)


def _attachment_ready(before, after):
    if after[3] or after[1] > before[1]:
        return True
    hints = ("Image", "Video", "Thumb", "Pic", "File", "Media", "Attach", "Photo")
    before_counts = {}
    for cls in before[2]:
        before_counts[cls] = before_counts.get(cls, 0) + 1
    after_counts = {}
    for cls in after[2]:
        after_counts[cls] = after_counts.get(cls, 0) + 1
    for cls, count in after_counts.items():
        if count > before_counts.get(cls, 0) and any(hint in cls for hint in hints):
            return True
    return False


def _new_classes(before, after):
    before_counts = {}
    for cls in before[2]:
        before_counts[cls] = before_counts.get(cls, 0) + 1
    after_counts = {}
    for cls in after[2]:
        after_counts[cls] = after_counts.get(cls, 0) + 1
    found = []
    for cls, count in after_counts.items():
        extra = count - before_counts.get(cls, 0)
        if extra > 0:
            found.append(f"{cls}x{extra}")
    return found[:8]


def _page_stats(root):
    stats = {"nodes": 0, "image": 0, "video": 0}

    def visit(ctrl, depth, in_page):
        if depth > 24:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            cls = child.ClassName or ""
            now = in_page or cls == "mmui::ChatMessagePage"
            if now and cls != "mmui::ChatMessagePage":
                stats["nodes"] += 1
                if "Video" in cls:
                    stats["video"] += 1
                elif "Image" in cls:
                    stats["image"] += 1
            visit(child, depth + 1, now)

    visit(root, 1, False)
    return stats


def _media_token(cell_name):
    for line in (cell_name or "").split("\n")[1:]:
        stripped = line.strip()
        for token in ("[视频]", "[图片]", "[文件]"):
            if stripped.startswith(token):
                return token
    return ""


def _open_target(hwnd, who, previous_foreground):
    """Switch to `who` with a posted click. Returns edit, button, cells, previous chat, switched."""
    import time

    from wxauto4 import uia

    root = uia.ControlFromHandle(hwnd)
    edit, button, cells = _walk(root)
    if edit is None:
        raise QuietError("找不到输入框")
    previous_chat = edit.Name or ""
    switched = False
    try:
        if previous_chat != who:
            cell = cells.get(who)
            if cell is not None and _cell_clickable(hwnd, cell):
                _post_click(hwnd, cell)
            else:
                _search_open(hwnd, root, who)
            switched = True
            time.sleep(0.5)
            if user32.GetForegroundWindow() == hwnd:
                raise QuietError("切换会话时微信跑到了前台，没有发送")
            root = uia.ControlFromHandle(hwnd)
            edit, button, cells = _walk(root)
        if edit is None or (edit.Name or "") != who:
            raise QuietError(f"没有打开{who}，没有发送")
        if button is None:
            raise QuietError("找不到发送按钮")
        return edit, button, cells, previous_chat, switched
    except Exception:
        _restore_chat(hwnd, previous_chat, who, switched)
        _return_foreground(previous_foreground)
        raise


def _restore_chat(hwnd, previous_chat, who, switched):
    import time

    from wxauto4 import uia

    if not switched or not previous_chat or previous_chat == who:
        return
    try:
        root = uia.ControlFromHandle(hwnd)
        _edit, _button, cells = _walk(root)
        cell = cells.get(previous_chat)
        if cell is not None and _cell_clickable(hwnd, cell):
            _post_click(hwnd, cell)
            time.sleep(0.3)
    except Exception:
        pass


def send_file_quiet(who, path, allow):
    """Paste a local image or video into an allow-listed chat and press 发送."""
    import time
    from pathlib import Path

    from wxauto4 import uia

    from momo_wx.messages import MediaError, media_kind

    name = check_chat(who, allow)
    try:
        kind = media_kind(path)
    except MediaError as exc:
        raise QuietError(str(exc)) from exc
    file = Path(path)
    hwnd = _main_hwnd()
    previous_foreground = user32.GetForegroundWindow()
    if previous_foreground == hwnd:
        raise QuietError("微信正在前台，这次不发送，避免抢键盘")
    edit, button, cells, previous_chat, switched = _open_target(hwnd, name, previous_foreground)
    draft = _edit_draft(edit)
    leftover = draft.replace("\ufffc", "").strip()
    if leftover and file.name.lower() not in leftover.lower():
        if set(leftover) <= {"v"}:
            _post_click(hwnd, edit)
            time.sleep(0.15)
            _backspace(hwnd, len(leftover) + 1)
            time.sleep(0.2)
            draft = _edit_draft(edit)
            leftover = draft.replace("\ufffc", "").strip()
        if leftover and file.name.lower() not in leftover.lower():
            _restore_chat(hwnd, previous_chat, name, switched)
            _return_foreground(previous_foreground)
            raise QuietError("输入框里已有内容，没有发送")
    named = file.name.lower() in draft.lower()
    object_only = "\ufffc" in draft and not named
    if kind != "image" and object_only:
        _restore_chat(hwnd, previous_chat, name, switched)
        _return_foreground(previous_foreground)
        raise QuietError("输入框里还有没发出去的附件，没有改发别的文件")
    already = named or (kind == "image" and object_only)

    root = uia.ControlFromHandle(hwnd)
    before_sig = _composer_sig(root, edit, file.name)
    before_stats = _page_stats(root)
    before_label = cells.get(name).Name if cells.get(name) is not None else ""
    before_token = _media_token(before_label)
    saved_clip = _clipboard_text()
    clip_set = False
    try:
        ready = already
        after_sig = before_sig
        if not already:
            if kind == "image":
                _set_clipboard_image(file)
            else:
                _set_clipboard_files([file])
            clip_set = True
            _post_click(hwnd, edit)
            time.sleep(0.2)
            if user32.GetForegroundWindow() == hwnd:
                raise QuietError("点输入框时微信跑到了前台，没有发送")
            _paste(hwnd)
            deadline = time.time() + 2.5
            while time.time() < deadline:
                time.sleep(0.35)
                root = uia.ControlFromHandle(hwnd)
                edit, button, cells = _walk(root)
                if edit is None or button is None:
                    continue
                pasted = _edit_draft(edit)
                after_sig = _composer_sig(root, edit, file.name)
                if "\ufffc" in pasted or file.name.lower() in pasted.lower() or _attachment_ready(before_sig, after_sig):
                    ready = True
                    break
        if user32.GetForegroundWindow() == hwnd:
            raise QuietError("粘贴时微信跑到了前台，没有点发送")
        if not ready or edit is None or button is None:
            extra = "、".join(_new_classes(before_sig, after_sig))
            detail = f"（多出来的控件：{extra}）" if extra else ""
            raise QuietError(f"粘贴后输入框没有出现附件，没有点发送{detail}")
        had_object = ready
        _post_click(hwnd, button)
        deadline = time.time() + (4.0 if kind == "image" else 6.0)
        confirmed = False
        key = "video" if kind == "video" else "image"
        expect = "[视频]" if kind == "video" else "[图片]"
        stats = before_stats
        token = before_token
        while time.time() < deadline:
            time.sleep(0.5)
            root = uia.ControlFromHandle(hwnd)
            stats = _page_stats(root)
            _edit, _button, cells = _walk(root)
            cell = cells.get(name)
            label = "" if cell is None else (cell.Name or "")
            token = _media_token(label)
            draft_now = _edit_draft(_edit)
            kind_up = stats[key] > before_stats[key]
            nodes_up = stats["nodes"] > before_stats["nodes"]
            token_ok = token in (expect, "[文件]") and token != before_token
            left = had_object and "\ufffc" not in draft_now and file.name.lower() not in draft_now.lower()
            if kind_up or token_ok or left:
                confirmed = True
                break
        if not confirmed:
            raise QuietError(
                "发送按钮已点，但还没有看到新的图片或视频"
                f"（{key} {before_stats[key]}->{stats[key]}，节点 {before_stats['nodes']}->{stats['nodes']}，预览 {before_token or '无'}->{token or '无'}）"
            )
        return {
            "chat": name,
            "kind": kind,
            "file": file.name,
            "stole_focus": user32.GetForegroundWindow() == hwnd,
            "preview": token,
            "kind_delta": stats[key] - before_stats[key],
            "nodes_delta": stats["nodes"] - before_stats["nodes"],
        }
    finally:
        if clip_set:
            try:
                if saved_clip is None:
                    _empty_clipboard()
                else:
                    _set_clipboard_text(saved_clip)
            except Exception:
                pass
        _restore_chat(hwnd, previous_chat, name, switched)
        _return_foreground(previous_foreground)

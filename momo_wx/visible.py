"""Read the open WeChat chat without switching sessions or activating the window."""

from wxauto4 import uia

from momo_wx.quiet import _main_hwnd


def classify_item(class_name, name):
    text = (name or "").strip()
    kind = (class_name or "").removeprefix("mmui::")
    if kind == "ChatTextItemView":
        return {"type": "text", "text": text} if text else None
    if "Image" in kind:
        return {"type": "image", "text": text}
    if "Link" in kind or "Url" in kind:
        return {"type": "link", "text": text}
    if "Video" in kind:
        return {"type": "video", "text": text}
    if kind.endswith("ItemView") or kind.endswith("Item"):
        return {"type": kind, "text": text} if text else None
    return None


def _collect(root):
    chat = ""
    sessions = []
    page = None

    def visit(ctrl, depth):
        nonlocal chat, page
        if depth > 24:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            class_name = child.ClassName or ""
            if class_name == "mmui::ChatInputField":
                chat = child.Name or ""
            elif class_name == "mmui::ChatSessionCell":
                sessions.append((child.Name or "").split("\n", 1)[0])
            elif class_name == "mmui::ChatMessagePage":
                page = child
            visit(child, depth + 1)

    visit(root, 1)
    names = [name for name in dict.fromkeys(sessions) if name]
    return chat, names, page


def _messages(page):
    rows = []
    if page is None:
        return rows

    def visit(ctrl, depth):
        if depth > 8:
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            return
        for child in children:
            row = classify_item(child.ClassName or "", child.Name or "")
            if row is not None:
                rows.append(row)
            visit(child, depth + 1)

    visit(page, 1)
    return rows


def read_open():
    """Return the visible session names and the bubbles of the already open chat."""
    root = uia.ControlFromHandle(_main_hwnd())
    chat, sessions, page = _collect(root)
    return {"chat": chat, "sessions": sessions, "messages": _messages(page)}

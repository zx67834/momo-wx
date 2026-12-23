"""See which WeChat desktop client is actually running."""

import psutil

NEW_IMAGE = "weixin.exe"
OLD_IMAGE = "wechat.exe"


class DesktopError(Exception):
    pass


def _version(path):
    if not path:
        return ""
    try:
        import win32api

        info = win32api.GetFileVersionInfo(path, "\\")
        ms, ls = info["FileVersionMS"], info["FileVersionLS"]
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        return ""


def running_clients():
    found = []
    for proc in psutil.process_iter(["name", "exe", "pid"]):
        name = (proc.info["name"] or "").lower()
        if name not in (NEW_IMAGE, OLD_IMAGE):
            continue
        exe = proc.info["exe"] or ""
        found.append(
            {
                "pid": proc.info["pid"],
                "image": name,
                "exe": exe,
                "version": _version(exe),
                "generation": 4 if name == NEW_IMAGE else 3,
            }
        )
    return found


def version_tuple(version):
    parts = []
    for piece in (version or "").split("."):
        digits = ""
        for char in piece:
            if char.isdigit():
                digits += char
            else:
                break
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def hides_chat_controls(version):
    """4.2 draws the window itself. UI Automation no longer exposes messages."""
    parts = version_tuple(version)
    return len(parts) >= 2 and parts[:2] >= (4, 2)


def require_weixin4():
    """wxauto4 drives Weixin 4.1. The 4.2 window does not expose chat controls."""
    clients = running_clients()
    new = [c for c in clients if c["generation"] == 4]
    old = [c for c in clients if c["generation"] == 3]
    if not new:
        if old:
            ver = old[0]["version"] or "3.x"
            raise DesktopError(
                f"running client is WeChat {ver} ({OLD_IMAGE}). "
                "This project targets Weixin 4.1.x. Install and log in to Weixin.exe, then close the 3.9 client."
            )
        raise DesktopError("Weixin.exe is not running. Install WeChat 4.1.x, log in, and leave the main window open.")
    if old:
        raise DesktopError("both Weixin 4 and WeChat 3.9 are running. Close the 3.9 client so the UI driver cannot attach to it.")
    ver = next((c["version"] for c in new if c["version"]), "")
    if hides_chat_controls(ver):
        raise DesktopError(
            f"微信 {ver} 已经打开，但这个版本把聊天画在 MMUIRenderSubWindowHW 上，"
            "无障碍树里没有消息文字。wxauto4 只能读到 4.1.8 及更早的 4.1 客户端。"
            "不解密本地数据库、也不读内存的话，4.2.2 抓不到消息。"
        )
    return new

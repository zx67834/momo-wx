"""Drive a logged-in Weixin 4 window. No protocol work."""

from pathlib import Path

from momo_wx.desktop import require_weixin4
from momo_wx.messages import describe, media_kind
from momo_wx.policy import check_chat, check_text, load_allow

ROOT = Path(__file__).resolve().parents[1]
MEDIA_DIR = ROOT / "data" / "media"


def _ok(resp):
    if not resp:
        message = resp["message"] if resp is not None else "send failed"
        raise RuntimeError(message or "send failed")
    return {"status": resp["status"], "message": resp["message"]}


class Client:
    def __init__(self, allow=None):
        self.allow = allow if allow is not None else load_allow()[0]
        require_weixin4()
        from wxauto4 import WeChat

        self.wx = WeChat()

    def read(self, who, save=False):
        name = check_chat(who, self.allow)
        switched = self.wx.ChatWith(name, exact=True)
        if switched is not None and not switched:
            message = switched.get("message") if isinstance(switched, dict) else ""
            raise RuntimeError(message or f"cannot open chat: {name}")
        rows = []
        for msg in self.wx.GetAllMessage():
            row = describe(msg)
            if save and row["type"] in ("image", "video") and hasattr(msg, "download"):
                target = MEDIA_DIR / name
                target.mkdir(parents=True, exist_ok=True)
                saved = msg.download(dir_path=str(target))
                row["file"] = "" if saved is None else str(saved)
            rows.append(row)
        return {"chat": name, "messages": rows}

    def send_text(self, who, text):
        name = check_chat(who, self.allow)
        body = check_text(text)
        return {"chat": name, "kind": "text", **_ok(self.wx.SendMsg(body, who=name, exact=True))}

    def send_file(self, who, path):
        name = check_chat(who, self.allow)
        file = Path(path).resolve()
        kind = media_kind(file)
        return {
            "chat": name,
            "kind": kind,
            "file": str(file),
            **_ok(self.wx.SendFiles(str(file), who=name, exact=True)),
        }

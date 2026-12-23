"""Who this personal client is allowed to open."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_TEXT = 1000


class PolicyError(Exception):
    pass


def load_allow(path=None):
    chosen = Path(path) if path else ROOT / "config.json"
    if not chosen.is_file():
        chosen = ROOT / "config.example.json"
    data = json.loads(chosen.read_text(encoding="utf-8"))
    allow = data.get("allow")
    if not isinstance(allow, list) or not allow or not all(isinstance(x, str) and x.strip() for x in allow):
        raise PolicyError("config allow must be a non-empty list of chat names")
    return tuple(dict.fromkeys(x.strip() for x in allow)), chosen


def check_chat(who, allow):
    name = (who or "").strip()
    if name not in allow:
        raise PolicyError(f"chat is not in the allow list: {name}")
    return name


def check_text(text):
    body = (text or "").strip()
    if not body:
        raise PolicyError("text is empty")
    if len(body) > MAX_TEXT:
        raise PolicyError(f"text is longer than {MAX_TEXT}")
    return body

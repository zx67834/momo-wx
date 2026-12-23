"""CLI an agent can call. Prints one JSON object."""

import argparse
import json
import sys

from momo_wx.act import ActError
from momo_wx.desktop import DesktopError, running_clients
from momo_wx.messages import MediaError
from momo_wx.observe import ObserveError
from momo_wx.policy import PolicyError
from momo_wx.quiet import QuietError
from momo_wx.screen import ScreenError


def _print(payload, code=0):
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return code


def status():
    from momo_wx.policy import load_allow
    from momo_wx.screen import find_main_window

    clients = running_clients()
    allow, source = load_allow()
    try:
        window = find_main_window()
        ready, note = True, ""
        visible = {
            "width": window["width"],
            "height": window["height"],
            "class_name": window["class_name"],
        }
    except ScreenError as exc:
        ready, note, visible = False, str(exc), None
    return _print(
        {
            "ready": ready,
            "note": note,
            "path": "quiet-controls",
            "allow": list(allow),
            "allow_from": source.name,
            "window": visible,
            "clients": clients,
        }
    )


def look():
    import time
    from pathlib import Path

    from momo_wx.observe import briefing, recognize
    from momo_wx.screen import capture, find_main_window, focus

    window = find_main_window()
    focus(window)
    time.sleep(0.4)
    window = find_main_window()
    image = Path(__file__).resolve().parents[1] / "data" / "look" / "latest.png"
    capture(window, image)
    report = briefing(recognize(image), image, window)
    return _print(report)


def send(who, text=None, file=None):
    from momo_wx.policy import load_allow
    from momo_wx.quiet import send_file_quiet, send_quiet

    allow, _ = load_allow()
    if file:
        return _print(send_file_quiet(who, file, allow))
    return _print(send_quiet(who, text, allow))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read the visible WeChat window and send after a title check")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("look")
    send_cmd = sub.add_parser("send")
    send_cmd.add_argument("--who", required=True)
    body = send_cmd.add_mutually_exclusive_group(required=True)
    body.add_argument("--text")
    body.add_argument("--file")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "status":
            return status()
        if args.cmd == "look":
            return look()
        if args.file:
            return send(args.who, file=args.file)
        return send(args.who, args.text)
    except (DesktopError, PolicyError, MediaError, RuntimeError, ScreenError, ObserveError, ActError, QuietError) as exc:
        return _print({"ok": False, "error": str(exc)}, 1)


if __name__ == "__main__":
    sys.exit(main())

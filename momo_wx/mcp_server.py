"""MCP server for the local WeChat window. Speaks MCP over stdin and stdout."""

import json

from mcp.server.mcpserver import MCPServer

from momo_wx.desktop import running_clients
from momo_wx.policy import PolicyError, load_allow
from momo_wx.quiet import QuietError, send_quiet
from momo_wx.screen import ScreenError, find_main_window
from momo_wx.visible import read_open

mcp = MCPServer(
    "momo-wx",
    instructions=(
        "本机已登录的微信。send_text 只发给 config.json 允许的会话，并且只发文字。"
        "read_open 只读当前已经打开的那一屏，不切换会话。"
        "图片和视频没有原文件，链接没有单独的网址，除非字就写在气泡上。"
        "微信窗口要开着，可以放在别的桌面，不要最小化。"
    ),
    log_level=None,
)


def _dump(payload):
    return json.dumps(payload, ensure_ascii=False)


@mcp.tool()
def wechat_status() -> str:
    """查看微信是否开着、版本，以及允许发送的会话。"""
    clients = running_clients()
    allow, source = load_allow()
    try:
        window = find_main_window()
        ready, note = True, ""
        visible = {"width": window["width"], "height": window["height"]}
    except ScreenError as exc:
        ready, note, visible = False, str(exc), None
    return _dump(
        {
            "ready": ready,
            "note": note,
            "window": visible,
            "allow": list(allow),
            "allow_from": source.name,
            "clients": clients,
        }
    )


@mcp.tool()
def wechat_read_open() -> str:
    """读取当前已经打开的会话里，这一屏能看到的文字。不切换会话，不下载图片。"""
    try:
        return _dump({"ok": True, **read_open()})
    except QuietError as exc:
        return _dump({"ok": False, "error": str(exc)})


@mcp.tool()
def wechat_send_text(who: str, text: str) -> str:
    """给允许列表里的会话发文字。窗口留在别的桌面时不会把它拉到前台。群聊还没有实发过。"""
    try:
        allow, _source = load_allow()
        result = send_quiet(who, text, allow)
        return _dump({"ok": True, **result})
    except (QuietError, PolicyError) as exc:
        return _dump({"ok": False, "error": str(exc)})


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

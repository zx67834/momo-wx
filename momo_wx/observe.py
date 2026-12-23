"""Turn one WeChat screenshot into text the assistant can hand to a model."""

import json
import re
import subprocess
from pathlib import Path

URL_RE = re.compile(r"https?://\S+")
STICKER_RE = re.compile(r"\[动画表[情肯]\]|\[图片\]|\[视频\]|\[文件\]")
CJK_GAP = re.compile(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])")
MARK_GAP = re.compile(r"(?<=[\[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff\]])")
MIXED_GAP = re.compile(r"(?<=[A-Za-z0-9])\s+(?=[\u4e00-\u9fff])|(?<=[\u4e00-\u9fff])\s+(?=[A-Za-z0-9])")


class ObserveError(Exception):
    pass


def compact(text):
    body = CJK_GAP.sub("", text or "")
    body = MARK_GAP.sub("", body)
    body = MIXED_GAP.sub("", body)
    return body.strip()


def recognize(image_path):
    image = Path(image_path).resolve()
    out = image.with_suffix(".ocr.json")
    script = Path(__file__).resolve().parent / "windows_ocr.ps1"
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-ImagePath",
            str(image),
            "-OutPath",
            str(out),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise ObserveError(detail or "Windows OCR failed")
    raw = json.loads(out.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = [raw]
    rows = []
    for item in raw:
        text = compact(item.get("text", ""))
        if not text:
            continue
        rows.append(
            {
                "text": text,
                "score": float(item.get("score", 1)),
                "x": int(item["x"]),
                "y": int(item["y"]),
                "w": int(item["w"]),
                "h": int(item["h"]),
            }
        )
    rows.sort(key=lambda row: (row["y"], row["x"]))
    return rows


def find_text(rows, needle, min_x=0, max_x=10**9):
    hits = [
        row
        for row in rows
        if needle in row["text"] and min_x <= row["x"] <= max_x and row["score"] >= 0.4
    ]
    if not hits:
        return None
    return hits[0]


def briefing(rows, image_path, window):
    width = window["width"]
    list_right = int(width * 0.34)
    title_bottom = int(window["height"] * 0.16)
    title = [
        row["text"]
        for row in rows
        if row["x"] > list_right and row["y"] < title_bottom and len(row["text"]) >= 2
    ]
    chat_lines = [
        row["text"]
        for row in rows
        if row["x"] > list_right and row["y"] >= title_bottom and row["text"]
    ]
    sidebar = [row["text"] for row in rows if row["x"] < list_right and row["text"]]
    links = []
    for row in rows:
        links.extend(URL_RE.findall(row["text"]))
    media = [row["text"] for row in rows if STICKER_RE.search(row["text"])]
    return {
        "image": str(Path(image_path)),
        "window": {"width": window["width"], "height": window["height"], "class_name": window["class_name"]},
        "title_guess": title[:3],
        "sidebar": sidebar,
        "chat_lines": chat_lines,
        "links": links,
        "media_marks": media,
        "note": "图片和视频此刻是画面里的内容。文字来自这一屏的 OCR，不是微信控件。",
    }

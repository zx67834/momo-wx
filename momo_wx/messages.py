"""Turn wxauto4 messages and local files into a small agent-facing record."""

from pathlib import Path

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".avi"}
MAX_MEDIA_BYTES = 100 * 1024 * 1024


class MediaError(Exception):
    pass


def media_kind(path):
    file = Path(path)
    if not file.is_file():
        raise MediaError(f"file does not exist: {file}")
    if file.stat().st_size > MAX_MEDIA_BYTES:
        raise MediaError("file is larger than 100MB")
    ext = file.suffix.lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    raise MediaError("only image and video files can be sent")


def describe(msg):
    kind = getattr(msg, "type", "other") or "other"
    content = getattr(msg, "content", "")
    return {
        "type": kind,
        "sender": getattr(msg, "sender", "") or "",
        "content": "" if content is None else str(content),
    }

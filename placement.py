"""Which screen the Morphious window opens on, and how much of it. Plain logic, testable anywhere.

workspace/settings.json:
  "chat_screen": 2          Windows display number; 0 = wherever it was last
  "chat_layout": "full"     full | left | right
  "chat_open_at_start": true
"""
import json

DEFAULTS = {"chat_screen": 2, "chat_layout": "full", "chat_open_at_start": True}


def read(settings_file) -> dict:
    out = dict(DEFAULTS)
    try:
        saved = json.loads(settings_file.read_text(encoding="utf-8-sig"))
        if type(saved.get("chat_screen")) is int:
            out["chat_screen"] = saved["chat_screen"]
        if saved.get("chat_layout") in ("full", "left", "right"):
            out["chat_layout"] = saved["chat_layout"]
        if isinstance(saved.get("chat_open_at_start"), bool):
            out["chat_open_at_start"] = saved["chat_open_at_start"]
    except Exception:
        pass
    return out


def rect(work_areas: dict, screen: int, layout: str):
    """work_areas: {display number: (left, top, right, bottom)} -> (x, y, w, h, maximize) or None."""
    area = work_areas.get(screen)
    if not area:
        return None
    left, top, right, bottom = area
    w, h = right - left, bottom - top
    if layout == "left":
        return left, top, w // 2, h, False
    if layout == "right":
        return left + w - w // 2, top, w // 2, h, False
    return left, top, w, h, True

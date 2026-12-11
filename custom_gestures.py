# -*- coding: utf-8 -*-
"""Recorded ("custom") gestures: hold a pose, save it as a template, give it an action.

The built-in poses are geometry rules in gestures.py. This module is the other
half: a template is the average hand shape (landmark positions relative to the
wrist, scaled by hand size) of a pose the user held in front of the camera, and
matching is the nearest template inside a distance threshold.

Everything here is plain data so it can be tested without a camera.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple

# What a recorded gesture can do. All of these are non-destructive and work in
# both mouse and video mode; the dispatcher owns the actual key/mouse call.
ACTIONS: Dict[str, str] = {
    "left_click": "Left click",
    "right_click": "Right click",
    "double_click": "Double click",
    "scroll_up": "Scroll up",
    "scroll_down": "Scroll down",
    "play_pause": "Play / pause (space)",
    "seek_forward": "Seek forward (right arrow)",
    "seek_back": "Seek back (left arrow)",
    "volume_up": "Volume up",
    "volume_down": "Volume down",
    "fullscreen": "Fullscreen (F)",
    "mute": "Mute",
    "pause_app": "Pause Eidak",
}

DEFAULT_THRESHOLD = 0.15      # mean per-point distance that still counts as the pose
MIN_TEMPLATE_FRAMES = 8       # frames needed before a recording is accepted


def landmark_vector(landmarks: Sequence[Sequence[float]]) -> Optional[List[float]]:
    """Hand shape as 42 numbers: 21 points relative to the wrist, scaled by hand size.

    Position and distance from the camera drop out, so the same pose matches
    whether the hand is close, far, left or right in the frame.
    """
    if not landmarks or len(landmarks) < 21:
        return None
    wx, wy = landmarks[0][0], landmarks[0][1]
    # hand size: wrist to middle-finger knuckle, the same measure classify_hand uses
    size = math.hypot(landmarks[9][0] - wx, landmarks[9][1] - wy)
    if size < 1e-6:
        return None
    out: List[float] = []
    for point in landmarks[:21]:
        out.append((point[0] - wx) / size)
        out.append((point[1] - wy) / size)
    return out


def distance(a: Sequence[float], b: Sequence[float]) -> float:
    """Mean per-point distance between two vectors (0 = identical)."""
    if len(a) != len(b) or not a:
        return float("inf")
    total = 0.0
    for i in range(0, len(a), 2):
        total += math.hypot(a[i] - b[i], a[i + 1] - b[i + 1])
    return total / (len(a) / 2)


def template_from_frames(frames: Sequence[Sequence[Sequence[float]]]) -> Optional[List[float]]:
    """Average several recorded frames into one template."""
    vectors = [v for v in (landmark_vector(f) for f in frames) if v]
    if len(vectors) < MIN_TEMPLATE_FRAMES:
        return None
    count = len(vectors)
    return [sum(v[i] for v in vectors) / count for i in range(len(vectors[0]))]


def best_match(vector: Optional[Sequence[float]], gestures: Sequence[dict],
               threshold: Optional[float] = None) -> Tuple[Optional[dict], float]:
    """Nearest recorded gesture within its threshold, or (None, best distance)."""
    if not vector or not gestures:
        return None, float("inf")
    best = None
    best_distance = float("inf")
    for gesture in gestures:
        template = gesture.get("template")
        if not template:
            continue
        d = distance(vector, template)
        limit = float(gesture.get("threshold", DEFAULT_THRESHOLD)) if threshold is None else threshold
        if d <= limit and d < best_distance:
            best, best_distance = gesture, d
    return best, best_distance


def clean_name(name: str, taken: Sequence[str] = ()) -> str:
    """A name that is non-empty and unique (case-insensitive)."""
    base = " ".join(str(name or "").split()) or "Gesture"
    existing = {str(n).strip().lower() for n in taken}
    if base.lower() not in existing:
        return base
    index = 2
    while f"{base} {index}".lower() in existing:
        index += 1
    return f"{base} {index}"


def load(path: str) -> List[dict]:
    """Read the recorded gestures. A broken file yields an empty list, never a crash."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    items = data.get("gestures") if isinstance(data, dict) else data
    out: List[dict] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        template = item.get("template")
        name = str(item.get("name") or "").strip()
        action = str(item.get("action") or "")
        if not name or action not in ACTIONS or not isinstance(template, list) or len(template) != 42:
            continue
        try:
            template = [float(v) for v in template]
            threshold = float(item.get("threshold", DEFAULT_THRESHOLD))
        except (TypeError, ValueError):
            continue
        out.append({"name": name, "action": action, "template": template,
                    "threshold": threshold})
    return out


def save(path: str, gestures: Sequence[dict]) -> None:
    """Write the recorded gestures atomically (a half-written file must not brick startup)."""
    payload = {"version": 1, "gestures": list(gestures)}
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".custom-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def rename(gestures: List[dict], index: int, new_name: str) -> List[dict]:
    if not 0 <= index < len(gestures):
        raise IndexError("no such gesture")
    out = [dict(g) for g in gestures]
    others = [g["name"] for i, g in enumerate(out) if i != index]
    out[index]["name"] = clean_name(new_name, others)
    return out


def remove(gestures: List[dict], index: int) -> List[dict]:
    if not 0 <= index < len(gestures):
        raise IndexError("no such gesture")
    return [dict(g) for i, g in enumerate(gestures) if i != index]

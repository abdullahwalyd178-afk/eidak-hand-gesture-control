# -*- coding: utf-8 -*-
"""MediaPipe Tasks hand-tracking backend for Eidak.

The app used to depend on the legacy ``mp.solutions.hands`` API, which was
removed from later mediapipe releases and capped Eidak at Python 3.12. This module
wraps the supported Tasks ``HandLandmarker`` API behind the landmark shape the
existing gesture pipeline already consumes:

    lm = backend.process(rgb, timestamp_ms)  # [(x, y, z), ...] or None

The model is a separate ``hand_landmarker.task`` asset. Source installs fetch
it with ``download_model.py`` during setup; release builds bundle it into the
executable. At runtime the backend only reads a local model file.
"""

from __future__ import annotations

import os
import sys
from typing import Iterable, List, Optional, Sequence, Tuple

Point = Tuple[float, float, float]
Landmarks = List[Point]

MODEL_FILENAME = "hand_landmarker.task"
MODEL_ENV_VAR = "EIDAK_HAND_MODEL"

# Standard 21-point MediaPipe hand topology. The Tasks API does not provide
# the legacy drawing helper, so Eidak draws these connections with OpenCV.
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),          # thumb
    (0, 5), (5, 6), (6, 7), (7, 8),          # index
    (5, 9), (9, 10), (10, 11), (11, 12),     # middle
    (9, 13), (13, 14), (14, 15), (15, 16),   # ring
    (13, 17), (17, 18), (18, 19), (19, 20),  # pinky
    (0, 17),                                 # palm base
)


def _candidate_model_paths() -> Iterable[str]:
    """Yield model locations in priority order without duplicates."""
    seen = set()

    def emit(path: Optional[str]):
        if path:
            absolute = os.path.abspath(path)
            if absolute not in seen:
                seen.add(absolute)
                return absolute
        return None

    candidates = [
        os.environ.get(MODEL_ENV_VAR),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), MODEL_FILENAME),
    ]
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        candidates.append(os.path.join(bundle_dir, MODEL_FILENAME))
    if getattr(sys, "frozen", False):
        candidates.append(
            os.path.join(os.path.dirname(os.path.abspath(sys.executable)),
                         MODEL_FILENAME))

    for candidate in candidates:
        path = emit(candidate)
        if path:
            yield path


def find_model_path(explicit_path: Optional[str] = None) -> Optional[str]:
    """Return the first existing model path, or ``None`` if none exists."""
    if explicit_path:
        return os.path.abspath(explicit_path) if os.path.exists(explicit_path) else None
    for path in _candidate_model_paths():
        if os.path.exists(path):
            return path
    return None


# Kept for callers/tests that imported the prototype's constant. Runtime code
# should use find_model_path(), which also handles PyInstaller's bundle dir.
DEFAULT_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), MODEL_FILENAME)


class HandLandmarkerBackend:
    """Tasks HandLandmarker adapter returning Eidak's landmark list shape."""

    def __init__(self, cfg: dict, model_path: Optional[str] = None):
        resolved_model_path = find_model_path(model_path)
        if resolved_model_path is None:
            searched = model_path or ", ".join(_candidate_model_paths())
            raise RuntimeError(
                "HandLandmarker model file not found. Searched: "
                f"{searched}\nRun `python download_model.py` once, or set "
                f"{MODEL_ENV_VAR} to the path of {MODEL_FILENAME}.")

        # Imported here so importing this module stays cheap and headless
        # tests can exercise the adapter with fakes.
        import mediapipe as mp
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        detection_confidence = float(cfg.get("detection_confidence", 0.65))
        presence_confidence = float(
            cfg.get("presence_confidence", detection_confidence))
        options = vision.HandLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(
                model_asset_path=resolved_model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=int(cfg.get("max_num_hands", 1)),
            min_hand_detection_confidence=detection_confidence,
            min_hand_presence_confidence=presence_confidence,
            min_tracking_confidence=float(cfg.get("tracking_confidence", 0.55)),
        )
        self._mp = mp
        self.model_path = resolved_model_path
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_timestamp_ms = -1

    def process(self, rgb_frame, timestamp_ms: int) -> Optional[Landmarks]:
        """Return 21 ``(x, y, z)`` points for the first hand, or ``None``.

        Tasks VIDEO mode requires strictly increasing timestamps. A repeated
        or backwards timestamp is bumped by 1 ms instead of raising, which
        keeps a fast camera loop from failing on clock granularity.
        """
        if self._landmarker is None:
            raise RuntimeError("HandLandmarkerBackend is closed")
        timestamp_ms = int(timestamp_ms)
        if timestamp_ms <= self._last_timestamp_ms:
            timestamp_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp_ms
        mp_image = self._mp.Image(
            image_format=self._mp.ImageFormat.SRGB, data=rgb_frame)
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        if not result.hand_landmarks:
            return None
        return [(float(p.x), float(p.y), float(p.z))
                for p in result.hand_landmarks[0]]

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def __enter__(self) -> "HandLandmarkerBackend":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()


def draw_hand_landmarks(frame, landmarks: Sequence[Point], cv2_module) -> None:
    """Draw the hand skeleton on a BGR OpenCV frame in place."""
    if not landmarks:
        return
    height, width = frame.shape[:2]
    points = [
        (min(width - 1, max(0, int(round(x * width)))),
         min(height - 1, max(0, int(round(y * height)))))
        for x, y, _z in landmarks
    ]
    for start, end in HAND_CONNECTIONS:
        if start < len(points) and end < len(points):
            cv2_module.line(frame, points[start], points[end],
                            (0, 255, 0), 2, cv2_module.LINE_AA)
    for point in points:
        cv2_module.circle(frame, point, 3, (0, 0, 255), -1,
                          cv2_module.LINE_AA)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Eidak | إيدك — Hand Gesture PC Control
=====================================

Control your computer with hand gestures through the webcam:
move the mouse, click, drag and scroll, plus a dedicated mode for
video players (play/pause, seek, volume, speed, fullscreen, close).

Everything runs locally and offline. No video ever leaves the PC.

Tested target: Windows 10/11 with a built-in or USB webcam.
Requires Python 3.9 - 3.12.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import logging.handlers
import os
import sys
import tempfile
import time
from typing import List, Optional

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover - reported nicely at runtime
    cv2 = None

try:
    import mediapipe as mp
except ImportError:  # pragma: no cover
    mp = None

try:
    import pyautogui

    pyautogui.PAUSE = 0.0
    pyautogui.FAILSAFE = True  # slam the mouse to a screen corner to emergency-stop
except Exception:  # headless machines / missing display - handled at runtime
    pyautogui = None

try:  # optional: global quit hotkey (Ctrl+Alt+Q) even when the window is unfocused
    import keyboard  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    keyboard = None


# --------------------------------------------------------------------------
# Module split (step 0): camera handling and gesture logic live in their own
# modules and are re-exported here, so existing imports keep working.
# --------------------------------------------------------------------------
from camera import (
    CameraManager,
    diagnose_cameras,
    detect_settings_cameras,
    list_cameras,
    NO_DEVICE,
    OPENED_NO_FRAMES,
    BLACK_FRAMES,
    STATIC_FRAMES,
    PRIVACY_HINT,
)
import custom_gestures
from gestures import (
    WRIST,
    THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP,
    INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP,
    MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP,
    RING_MCP, RING_PIP, RING_DIP, RING_TIP,
    PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP,
    FINGERS,
    Point,
    Landmarks,
    dist,
    HandState,
    classify_hand,
    GestureEvent,
    GestureEngine,
    HandStabilizer,
    GesturePipeline,
    PyAutoSink,
    NullSink,
    Dispatcher,
    POINTER_PRESETS,
    SWIPE_PRESETS,
    apply_pointer_preset,
    apply_swipe_preset,
    set_event_logger,
)

from settings_window import show_settings


DEFAULT_CONFIG = {
    "camera_index": -1,            # -1 = auto-probe all cameras
    "camera_strict": False,        # True = only try camera_index (--camera)
    "last_camera": None,           # learned: {"index": int, "backend": int}
    "skip_grayscale_cameras": True,  # skip IR/virtual grayscale cameras when probing
    # Virtual cameras (OBS, phone-link apps, driver placeholders) open fine and
    # stream one still image. Reject those during the scan and try the next one.
    "skip_static_cameras": True,
    "static_sample_frames": 8,     # frames compared before calling a camera static
    "static_sample_sec": 0.8,      # ...and how long we wait for them
    "static_max_diff": 0.5,        # mean frame-to-frame difference that still counts as "nothing moved"
    "static_max_changed": 0.005,   # ...and the share of pixels allowed to change
    "static_min_brightness": 20,   # darker than this: the low-light path decides, never this check
    # Every camera index is asked for an explicit FOURCC and resolution before the
    # driver's defaults are left alone: a camera that refuses a plain open often
    # accepts a specific one (Dec 10: the Windows Camera app opened camera 0,
    # OpenCV could not open it on either backend).
    "camera_open_width": 1280,
    "camera_open_height": 720,
    "allow_default_backend": True,   # Windows only: after DSHOW and MSMF, let OpenCV choose
    "camera_probe_budget_sec": 20.0,  # stop walking the ladder after this long
    "mjpg": True,                  # request MJPG compression (USB bandwidth)
    "freeze_reconnect_sec": 4.0,   # identical frames for this long = frozen camera
    "frame_width": 640,            # 640x480 keeps CPU low on modest hardware
    "frame_height": 480,
    "max_num_hands": 1,
    "detection_confidence": 0.65,
    "tracking_confidence": 0.55,
    "smoothing": 0.55,             # 0..1, higher = steadier but laggier cursor
    # Pointer response. `sensitivity` is how far the cursor travels per unit of
    # hand movement, `pointer_deadzone` drops hand jitter smaller than that
    # (normalized frame units; 0.008 is about 8 mm at arm's length), and the two
    # gains shape the response so the middle of the frame can be fine while the
    # edges travel fast. POINTER_PRESETS in gestures.py ships precise/normal/fast.
    # The defaults ARE the `precise` preset: he asked for the pointer to move
    # less by default, with the option to speed it up.
    # Absolute mapping is the default: the index tip position in the frame is
    # the cursor position, so the pointer goes where the hand is however fast it
    # moved. `mapping_inset` shrinks the working rectangle away from the frame
    # edge - the bigger it is, the more hand travel per pixel of cursor travel.
    "mapping_mode": "absolute",    # absolute (touchscreen-style) | relative
    "mapping_inset": 0.0,          # 0.0 = the whole frame is the working rectangle
    "pointer_preset": "precise",   # names the preset these values came from
    "pointer_deadzone": 0.012,     # jitter below this moves nothing
    "pointer_gain_center": 0.85,   # gain multiplier near the middle of the frame
    "pointer_gain_edge": 1.25,     # ...and near the edges
    # Media keys only fire when a window whose title contains one of these
    # tokens is focused (Windows). Empty list = send to any window.
    "media_window_allowlist": ["youtube", "netflix", "vlc", "mpv", "media player",
                               "kodi", "plex", "spotify", "disney", "prime video",
                               "twitch", "dailymotion", "mpc-hc", "kmplayer", "potplayer"],
    "sensitivity": 1.0,            # cursor speed multiplier (precise preset)
    "control_margin": 0.18,        # camera-area margin mapped to full screen
    "click_debounce_sec": 0.12,    # must stay well below double_click_window_sec
    "double_click_window_sec": 0.40,
    "drag_hold_sec": 0.30,
    "scroll_gain": 900,
    # Swipe tuning. A slow deliberate swipe used to fail with no feedback, so the
    # defaults are the `normal` preset: 18% of the frame inside 0.40 s.
    "swipe_preset": "normal",      # slow | normal | fast | custom
    "swipe_window_sec": 0.40,      # the movement must happen inside this window
    "swipe_min_travel": 0.18,      # normalized frame units
    "swipe_axis_ratio": 0.70,      # the other axis must stay under this share of it
    "swipe_span_ratio": 0.60,      # share of the window that must be observed first
    "hold_trigger_sec": 0.50,      # palm / fingers holds
    "fist_hold_sec": 1.00,            # hold time for ONE fist
    "fist_confirm_window_sec": 3.0,  # close needs a SECOND fist within this window
    "gesture_cooldown_sec": 0.80,
    # MOVE needs the point pose to be recognised and held, and a gesture locks
    # the others out briefly so a pose change cannot fire two things at once.
    "pointer_min_index_reach": 1.45,  # index tip must be this far from the wrist (x hand size)
    "pointer_confirm_frames": 3,      # ...for this many frames before the cursor moves
    # Recorded gestures: how many frames a matching template must persist.
    "custom_confirm_frames": 3,
    "gesture_lockout_sec": 0.25,      # silence after any gesture fires
    "pinch_ratio": 0.35,           # pinch distance / hand size
    "camera_reconnect_max_sec": 20,
    "start_mode": "mouse",         # mouse | media
    "show_landmarks": True,
    "low_light_threshold": 35,
    # Keep the pointer this far from every screen edge. It must stay larger than
    # failsafe_zone_px, or the app drives the pointer into its own corner guard.
    "edge_margin_px": 12,
    # Corner guard: the pointer inside this many pixels of a screen corner
    # releases everything and PAUSES (it used to quit the app).
    "failsafe_zone_px": 3,
    # --- stabilizer (anti false-positive layer, see gestures.HandStabilizer) ---
    "stab_window_frames": 5,       # majority vote over the last N frames
    "pinch_release_ratio": 0.50,   # pinch hysteresis: enters at pinch_ratio, leaves above this
    "pinch_confirm_frames": 2,     # a pinch must persist this many frames to count
    "settle_sec": 0.35,            # ignore gestures right after the hand appears
    "lost_grace_sec": 0.15,        # tolerate short tracking dropouts
}

def _app_dir() -> str:
    """Folder the app keeps its own files in.

    When the app is frozen by PyInstaller (`Eidak.exe`), `__file__` points inside
    the temporary extraction folder, so a config or log written next to it would
    disappear when the app exits. Use the folder that holds the executable."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_PATH = os.path.join(_app_dir(), "config.json")
# Recorded ("custom") gestures live beside config.json, in their own file so a
# config reset never throws away a pose the user taught the app.
CUSTOM_PATH = os.path.join(_app_dir(), "custom_gestures.json")

# The preview window's title. Also how a second launch finds the running window
# to bring it back to the front.
WINDOW_TITLE = "Eidak - Hand Gesture PC Control"

_INSTANCE_MUTEX = None      # Windows named mutex handle, kept for the process life
_INSTANCE_LOCK_FD = None    # non-Windows lock-file descriptor
_INSTANCE_HELD = False      # this process already owns the single-instance lock


def _focus_existing_window(title: str = WINDOW_TITLE) -> bool:
    """Bring the already-running Eidak window to the front (Windows only)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return False
        user32.ShowWindow(hwnd, 9)          # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def _single_instance_ok(name: str = "EidakHandGestureControl") -> bool:
    """True when this process is the only Eidak running.

    Clicking the icon again while Eidak is starting (it takes a few seconds to
    find the camera) used to open a second window that could not get the camera
    and showed the driver's "camera not available" placeholder instead - which
    reads as a crash. A second launch now just focuses the first window.
    """
    global _INSTANCE_MUTEX, _INSTANCE_LOCK_FD, _INSTANCE_HELD
    if _INSTANCE_HELD:      # already the running instance (re-entrant, e.g. in tests)
        return True
    if os.name == "nt":
        try:
            import ctypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.CreateMutexW(None, True, name)
            if not handle:
                return True                    # cannot tell: never block the user
            if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
                kernel32.CloseHandle(handle)
                return False
            _INSTANCE_MUTEX = handle           # released when the process exits
            _INSTANCE_HELD = True
            return True
        except Exception:
            return True
    try:
        import fcntl
        import tempfile
        path = os.path.join(tempfile.gettempdir(), "eidak-instance.lock")
        fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        _INSTANCE_LOCK_FD = fd
        _INSTANCE_HELD = True
        return True
    except Exception:
        return True


@contextlib.contextmanager
def _quiet_native_stderr():
    """Hide MediaPipe's native stderr chatter while it starts up.

    The C++ layer prints "Created TensorFlow Lite XNNPACK delegate" and
    "Feedback manager requires a model with a single signature inference.
    Disabling support for feedback tensors." - both harmless, and both look like
    an error to anyone reading the console (review item). Python-level failures
    still raise and are logged, and stderr is restored on the way out.
    """
    try:
        sys.stderr.flush()
        saved = os.dup(2)
    except Exception:
        yield
        return
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, 2)
        os.close(devnull)
        yield
    finally:
        try:
            os.dup2(saved, 2)
        finally:
            os.close(saved)


def _log_fallback_dir() -> str:
    """A writable folder for the log when the app's own folder is read-only
    (the exe sitting in Program Files, for example)."""
    candidates = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(os.path.join(local, "Eidak"))
    candidates.append(os.path.join(os.path.expanduser("~"), ".eidak"))
    try:
        import tempfile
        candidates.append(os.path.join(tempfile.gettempdir(), "Eidak"))
    except Exception:
        pass
    for folder in candidates:
        try:
            os.makedirs(folder, exist_ok=True)
            return folder
        except Exception:
            continue
    return ""

# Sane ranges for numeric config keys (inclusive). A merged user value
# outside its range is rejected by validate_config, not silently trusted.
_CONFIG_RANGES = {
    "camera_index": (-1, 16),
    "freeze_reconnect_sec": (0.1, 120.0),
    "frame_width": (160, 3840),
    "frame_height": (120, 2160),
    "max_num_hands": (1, 4),
    "detection_confidence": (0.0, 1.0),
    "tracking_confidence": (0.0, 1.0),
    "smoothing": (0.0, 1.0),
    "pointer_deadzone": (0.0, 0.2),
    "pointer_gain_center": (0.2, 3.0),
    "pointer_gain_edge": (0.2, 3.0),
    "mapping_inset": (0.0, 0.45),
    "pointer_min_index_reach": (1.0, 3.0),
    "pointer_confirm_frames": (1, 30),
    "custom_confirm_frames": (1, 30),
    "gesture_lockout_sec": (0.0, 2.0),
    "swipe_axis_ratio": (0.1, 1.0),
    "swipe_span_ratio": (0.1, 1.0),
    "sensitivity": (0.1, 10.0),
    "control_margin": (0.0, 0.49),
    "click_debounce_sec": (0.0, 2.0),
    "double_click_window_sec": (0.05, 3.0),
    "drag_hold_sec": (0.0, 3.0),
    "scroll_gain": (10, 10000),
    "swipe_window_sec": (0.05, 3.0),
    "swipe_min_travel": (0.01, 1.0),
    "hold_trigger_sec": (0.05, 5.0),
    "fist_hold_sec": (0.1, 5.0),
    "fist_confirm_window_sec": (0.1, 30.0),
    "gesture_cooldown_sec": (0.0, 5.0),
    "pinch_ratio": (0.0, 1.0),
    "camera_reconnect_max_sec": (1, 300),
    "low_light_threshold": (0, 255),
    "static_sample_frames": (3, 60),
    "static_sample_sec": (0.1, 10.0),
    "static_max_diff": (0.0, 20.0),
    "static_max_changed": (0.0, 1.0),
    "static_min_brightness": (0, 255),
    "camera_open_width": (160, 3840),
    "camera_open_height": (120, 2160),
    "camera_probe_budget_sec": (5.0, 120.0),
    "edge_margin_px": (12, 100),
    "failsafe_zone_px": (1, 20),
    "stab_window_frames": (1, 30),
    "pinch_release_ratio": (0.0, 1.0),
    "pinch_confirm_frames": (1, 10),
    "settle_sec": (0.0, 3.0),
    "lost_grace_sec": (0.0, 3.0),
}

# Keys whose values must be whole numbers (a float is accepted only when it
# is integral, e.g. 640.0 from a hand-edited JSON file).
_CONFIG_INT_KEYS = {
    "camera_index", "frame_width", "frame_height", "max_num_hands",
    "low_light_threshold", "edge_margin_px", "stab_window_frames",
    "pinch_confirm_frames", "failsafe_zone_px", "static_sample_frames",
    "static_min_brightness", "camera_open_width", "camera_open_height",
}

_CONFIG_CHOICES = {
    "start_mode": ("mouse", "media"),
    "pointer_preset": ("precise", "normal", "fast", "custom"),
    "swipe_preset": ("slow", "normal", "fast", "custom"),
    "mapping_mode": ("absolute", "relative"),
}


def _valid_config_value(key: str, value) -> bool:
    """True when `value` is a sane value for the known config `key`."""
    default = DEFAULT_CONFIG[key]
    if key == "last_camera":
        if value is None:
            return True
        return (isinstance(value, dict)
                and isinstance(value.get("index"), int)
                and not isinstance(value.get("index"), bool)
                and value.get("index", -1) >= 0
                and isinstance(value.get("backend"), int)
                and not isinstance(value.get("backend"), bool))
    if isinstance(default, bool):
        return isinstance(value, bool)
    if key in _CONFIG_RANGES:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        if key in _CONFIG_INT_KEYS and isinstance(value, float) and not value.is_integer():
            return False
        low, high = _CONFIG_RANGES[key]
        return low <= value <= high
    if isinstance(default, str):
        if not isinstance(value, str):
            return False
        choices = _CONFIG_CHOICES.get(key)
        return choices is None or value in choices
    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(v, str) and bool(v.strip()) for v in value)
    return True


def validate_config(cfg: dict) -> dict:
    """Return `cfg` with every invalid known-key value replaced by its
    default (with a warning naming the key). Unknown keys are left alone,
    and valid values are kept exactly as given."""
    cfg = dict(cfg)
    for key, default in DEFAULT_CONFIG.items():
        if key not in cfg:
            cfg[key] = default
            continue
        if not _valid_config_value(key, cfg[key]):
            print(f"[config] invalid value for '{key}' ({cfg[key]!r}); "
                  f"using default {default!r}")
            cfg[key] = default
    return cfg


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                user_cfg = json.load(fh)
            if isinstance(user_cfg, dict):
                # A saved pointer preset sets the base; a hand-tuned value in
                # the same file still wins over it.
                cfg = apply_pointer_preset(cfg, user_cfg.get("pointer_preset"))
                cfg = apply_swipe_preset(cfg, user_cfg.get("swipe_preset"))
                cfg.update(user_cfg)
    except Exception as exc:  # corrupt config should never kill the app
        print(f"[config] could not read config.json ({exc}); using defaults")
    return validate_config(cfg)


def save_config(cfg: dict, *, strict: bool = False) -> None:
    """Atomically write values that differ from the preset-adjusted defaults."""
    base = apply_pointer_preset(DEFAULT_CONFIG, cfg.get("pointer_preset"))
    base = apply_swipe_preset(base, cfg.get("swipe_preset"))
    diff = {k: v for k, v in cfg.items() if k not in base or base[k] != v}
    tmp = None
    try:
        if strict or diff or os.path.exists(CONFIG_PATH):
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                             dir=os.path.dirname(os.path.abspath(CONFIG_PATH)),
                                             prefix=".eidak-config-") as fh:
                tmp = fh.name
                json.dump(diff, fh, indent=2, ensure_ascii=False)
                fh.write("\n")
            os.replace(tmp, CONFIG_PATH)
            tmp = None
    except (OSError, ValueError, TypeError) as exc:
        if strict:
            raise OSError(f"Could not write config.json: {exc}") from exc
        print(f"[config] could not save config.json ({exc})")
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


# --------------------------------------------------------------------------
# HUD drawing
# --------------------------------------------------------------------------
def draw_hud(frame, mode: str, paused: bool, gesture: str, fps: float, status: str,
             low_light: bool, hand_found: bool, active_window: str = "",
             pose: str = "", mapping: str = "") -> None:
    h, w = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 92), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

    mode_txt = "MOUSE MODE" if mode == "mouse" else "VIDEO MODE"
    if mapping:
        mode_txt += "  |  %s POINTER" % mapping.upper()
    if mode != "mouse" and active_window:
        mode_txt += f"  |  {active_window[:38]}"
    color = (0, 220, 120) if mode == "mouse" else (255, 170, 40)
    cv2.putText(frame, mode_txt, (14, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

    info = f"FPS {fps:4.0f}"
    cv2.putText(frame, info, (w - 120, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

    if paused:
        cv2.putText(frame, "PAUSED (open palm to resume)", (w // 2 - 190, 32),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 90, 255), 2)
    elif gesture:
        cv2.putText(frame, gesture, (w // 2 - 80, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (0, 255, 255), 2)

    if pose:
        # What the app thinks the hand is doing, so a gesture that does not fire
        # can be told apart from one that is not recognised at all.
        cv2.putText(frame, "HAND: " + pose, (w - 330, 66),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)

    line = status
    if not line:
        if not hand_found:
            line = "Show your hand to the camera"
        elif low_light:
            line = "Low light - gestures may be unreliable, add lighting"
    if line:
        cv2.putText(frame, line, (14, 66), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (80, 200, 255), 1)

    hint = "S settings | M mode | P pause | +/- speed | Q quit"
    cv2.putText(frame, hint, (14, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (160, 160, 160), 1)




# --------------------------------------------------------------------------
# Main application
# --------------------------------------------------------------------------
LOG_PATH = os.path.join(_app_dir(), "eidak.log")


def _setup_logging() -> logging.Logger:
    """Rotating log file (item 16): recurring problems become diagnosable after
    the fact instead of living only in a closed console window.

    A read-only install folder (Program Files) used to make this raise
    PermissionError and kill startup before the camera was even tried (review
    item), so a failing log file now falls back to a per-user folder and finally
    to a no-op handler: logging must never be the reason the app will not open."""
    logger = logging.getLogger("eidak")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for folder in (_app_dir(), _log_fallback_dir()):
        if not folder:
            continue
        path = os.path.join(folder, "eidak.log")
        try:
            handler = logging.handlers.RotatingFileHandler(
                path, maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
        except Exception:
            continue
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.log_path = path
        return logger
    logger.addHandler(logging.NullHandler())
    logger.log_path = ""
    return logger


def _report_fatal(message: str, log: Optional[logging.Logger] = None) -> None:
    """Surface a startup/runtime failure where the user can actually see it.

    A double-clicked Eidak.exe owns a console window that disappears the moment
    the process exits, so the old `print()`-and-return left him with "the program
    does not open" and no reason (review item). Log it, print it, and on Windows
    show a message box that stays on screen until it is dismissed."""
    text = str(message).strip() or "Eidak stopped: unknown error"
    if log is not None:
        try:
            log.error(text.replace("\n", " | "))
        except Exception:
            pass
    print(text)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, "Eidak - error", 0x10)
        except Exception:
            pass
    if getattr(sys, "frozen", False):
        try:
            if sys.stdin is not None and sys.stdin.isatty():
                input("Press Enter to close this window...")
        except Exception:
            pass


class CornerGuard:
    """Latch for the corner fail-safe: fires once per entry into the zone.

    Without the latch, a pointer parked in a corner re-fired the guard on every
    frame and printed the same message thirty times a second.

    The guard also starts disarmed, and only arms once the pointer has been seen
    outside the zone. A launch with the physical mouse already parked in a corner
    used to pause Eidak before a single frame was processed - the Dec 10 log
    shows "Paused: the mouse is in a screen corner." with no gesture behind it.
    A real corner slam always leaves the zone first, so it still fires."""

    def __init__(self) -> None:
        self._latched = False
        self._armed = False

    def check(self, in_zone: bool) -> bool:
        """True exactly once for each fresh entry into the corner zone."""
        if not in_zone:
            self._armed = True
            self._latched = False
            return False
        if not self._armed or self._latched:
            return False
        self._latched = True
        return True


def _failsafe_corner_hit(zone_px: int = 3) -> bool:
    """pyautogui's FAILSAFE only fires on its own calls; a user slamming the mouse
    into a corner between calls would not trip it. Check once per frame (item 3a)."""
    try:
        x, y = pyautogui.position()
        w, h = pyautogui.size()
        margin = max(1, int(zone_px))  # corner zone in px
        return (x <= margin and y <= margin) or (x >= w - 1 - margin and y <= margin) \
            or (x <= margin and y >= h - 1 - margin) or (x >= w - 1 - margin and y >= h - 1 - margin)
    except Exception:
        return False


def _config_to_save(cfg: dict, persist_skip: Optional[dict] = None) -> dict:
    """The config as it should be written to config.json.

    `--camera`, `--mode` and `--sensitivity` are one-off overrides: they used to
    be saved as if the user had chosen them, so a single `--camera 2` test run
    pinned the app to camera 2 for every later launch with no way back (review
    item). `persist_skip` maps each overridden key to the value it had before."""
    saved = dict(cfg)
    for key, original in (persist_skip or {}).items():
        saved[key] = original
    return saved


def apply_live_settings(cfg, edits, persist_skip, camera, log):
    """Save and apply one validated transaction; keep working settings on failure."""
    if any(key in (persist_skip or {}) or not _valid_config_value(key, val)
           for key, val in edits.items()):
        raise ValueError("One or more settings are invalid or locked by the command line.")
    updated = {**cfg, **edits}
    replacement = None
    try:
        if {"camera_index", "camera_strict"} & edits.keys():
            # Explicit choices are strict; Automatic runs the normal scan.
            # Clear the old hint so Automatic really does look for a camera.
            updated["last_camera"] = None
            replacement = CameraManager(updated)
            camera.release()
            if not replacement.open():
                for line in replacement.attempt_summary():
                    log.info("settings camera probe: %s", line)
                raise ValueError("That camera could not be opened. Your settings were not changed.")
        save_config(_config_to_save(updated, persist_skip), strict=True)
    except (OSError, ValueError):
        if replacement is not None:
            replacement.release()
            # Preserve the selected camera and its settings. If the camera is
            # unavailable now, CameraManager.read() will keep trying it.
            if not camera.open():
                log.warning("Could not reopen previous camera after settings change")
        raise
    cfg.update(updated)
    if replacement is not None:
        replacement.cfg = cfg
    return replacement if replacement is not None else camera


def camera_failure_lines(camera) -> List[str]:
    """The message shown when no usable camera could be opened.

    Every hint here has to work for a packaged Eidak.exe on a machine with no
    Python, so it names the exe and never `python hand_gesture_control.py`.
    The per-camera summary matters most: a real camera that fails to open used
    to be skipped in silence for a virtual one that did (Dec 10 review)."""
    lines = ["Could not open a usable camera."]
    if camera.failure_kind == STATIC_FRAMES:
        lines += [
            "A camera opened but only ever sends the same still image - that is a",
            "virtual camera (OBS, a phone-link app, or a driver placeholder), not the",
            "laptop's own camera. It cannot see your hand, so Eidak skips it now.",
            "  - close the app behind that virtual camera, or",
            "  - start Eidak on the real camera (see the list below)",
        ]
    elif camera.failure_kind == OPENED_NO_FRAMES:
        lines += [
            "A camera was found but delivered no frames.",
            "  - close other apps that use the camera (Zoom/Teams/Camera app)",
            "  - " + PRIVACY_HINT,
        ]
    elif camera.failure_kind == BLACK_FRAMES:
        lines += [
            "The camera only sends black or grayscale frames - check the lens cover;",
            "an IR-only camera (e.g. Windows Hello) cannot be used for hand tracking.",
        ]
    else:
        lines += [
            "No usable camera was detected - check the cable / drivers, that no other",
            "app is using the webcam, and the Windows camera privacy settings.",
        ]
    summary = camera.index_summary()
    if summary:
        lines.append("What was tried:")
        lines += ["  " + line for line in summary]
        if any("did not open" in line for line in summary):
            # cv2 only reports that a camera would not open, never why, so name
            # the usual causes instead of leaving the line bare.
            lines.append('  ("did not open" = in use by another app, blocked in Windows'
                         ' camera privacy settings, or no driver)')
        lines.append("Every backend, format and resolution tried is in eidak.log.")
    lines.append("List the cameras and pick one:  Eidak.exe --list-cameras")
    lines.append("Run  Eidak.exe --diagnose  for a full camera report.")
    return lines


def run(cfg: dict, persist_skip: Optional[dict] = None) -> int:
    log = _setup_logging()
    missing = []
    if cv2 is None:
        missing.append("opencv-python")
    if mp is None:
        missing.append("mediapipe")
    if missing:
        _report_fatal("Missing packages: " + ", ".join(missing)
                      + "\nInstall them with:  pip install -r requirements.txt", log)
        return 1
    if pyautogui is None:
        _report_fatal("pyautogui could not start (no display?). The app needs a desktop session.",
                      log)
        return 1

    log.info("pointer: mapping=%s inset=%.2f preset=%s sensitivity=%.2f "
             "smoothing=%.2f deadzone=%.3f gain_center=%.2f gain_edge=%.2f",
             cfg.get("mapping_mode", "absolute"),
             float(cfg.get("mapping_inset", 0.0)),
             cfg.get("pointer_preset", "custom"), float(cfg["sensitivity"]),
             float(cfg["smoothing"]), float(cfg.get("pointer_deadzone", 0.0)),
             float(cfg.get("pointer_gain_center", 1.0)),
             float(cfg.get("pointer_gain_edge", 1.0)))
    print("Pointer: %s mapping, inset %.2f, preset %s - sensitivity %.2f, "
          "smoothing %.2f, deadzone %.3f, gain %.2f/%.2f" % (
              cfg.get("mapping_mode", "absolute"),
              float(cfg.get("mapping_inset", 0.0)),
              cfg.get("pointer_preset", "custom"), float(cfg["sensitivity"]),
              float(cfg["smoothing"]), float(cfg.get("pointer_deadzone", 0.0)),
              float(cfg.get("pointer_gain_center", 1.0)),
              float(cfg.get("pointer_gain_edge", 1.0))))

    log.info("swipe: preset=%s travel=%.2f window=%.2fs axis=%.2f span=%.2f "
             "lockout=%.2fs",
             cfg.get("swipe_preset", "custom"), float(cfg["swipe_min_travel"]),
             float(cfg["swipe_window_sec"]), float(cfg.get("swipe_axis_ratio", 0.7)),
             float(cfg.get("swipe_span_ratio", 0.6)),
             float(cfg.get("gesture_lockout_sec", 0.25)))
    print("Swipe: %s - %d%% of the frame in %.2fs" % (
        cfg.get("swipe_preset", "custom"),
        round(100 * float(cfg["swipe_min_travel"])), float(cfg["swipe_window_sec"])))

    def _log_gesture(kind, fields):
        log.info("gesture %s %s", kind,
                 " ".join("%s=%s" % (k, v) for k, v in fields.items()))

    set_event_logger(_log_gesture)

    camera = CameraManager(cfg)
    print("Looking for a working camera...")
    if not camera.open(progress=lambda msg: print("  " + msg)):
        log.warning("camera open failed: %s (%s)", camera.failure_kind or NO_DEVICE,
                    camera.last_error)
        for line in camera.attempt_summary():
            log.warning("camera probe: %s", line)
        _report_fatal("\n".join(camera_failure_lines(camera)), log)
        return 1
    print(f"Camera {camera.active_index} via {camera.backend_name} "
          f"({camera.rung_name or 'driver defaults'}) is running.")
    for line in camera.attempt_summary():
        log.info("camera probe: %s", line)

    # Camera is already open. Guard every later initialization so a failure
    # (PyAutoGUI screen lookup, MediaPipe model creation, or window creation)
    # cannot leave the camera handle locked until the process exits.
    hands = None
    try:
        sink = PyAutoSink()
        recorded = custom_gestures.load(CUSTOM_PATH)
        if recorded:
            log.info("recorded gestures: %s",
                     ", ".join("%s -> %s" % (g["name"], g["action"]) for g in recorded))
            print("Recorded gestures: %d" % len(recorded))
        pipeline = GesturePipeline(cfg, recorded)
        dispatcher = Dispatcher(sink, cfg)
        with _quiet_native_stderr():
            hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=int(cfg["max_num_hands"]),
                min_detection_confidence=float(cfg["detection_confidence"]),
                min_tracking_confidence=float(cfg["tracking_confidence"]),
                model_complexity=0,  # lighter model: roughly halves CPU per frame (item 15)
            )
            # MediaPipe loads its models on the FIRST frame, and that is where the
            # TFLite/absl chatter comes from. One throwaway frame here keeps the
            # console clean and moves the model load off the user's first frame.
            hands.process(np.zeros((480, 640, 3), dtype=np.uint8))
        drawing = mp.solutions.drawing_utils
        styles = mp.solutions.drawing_styles
        window = WINDOW_TITLE
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    except Exception as exc:
        log.exception("startup initialization failed")
        if hands is not None:
            try:
                hands.close()
            except Exception:
                log.exception("failed to close MediaPipe during startup cleanup")
        try:
            camera.release()
        except Exception:
            log.exception("failed to release camera during startup cleanup")
        try:
            cv2.destroyAllWindows()
        except Exception:
            log.exception("failed to destroy OpenCV windows during startup cleanup")
        _report_fatal(f"Could not initialize Eidak:\n{type(exc).__name__}: {exc}", log)
        return 1

    hotkey_registered = False
    if keyboard is not None:
        try:
            quit_flag = {"quit": False}
            keyboard.add_hotkey("ctrl+alt+q", lambda: quit_flag.__setitem__("quit", True))
            hotkey_registered = True
            print("Global quit hotkey: Ctrl+Alt+Q")
        except Exception as exc:
            quit_flag = {"quit": False}
            log.info("keyboard hotkey unavailable: %s", exc)
    else:
        quit_flag = {"quit": False}

    def _capture_landmarks():
        """One frame -> hand landmarks, for recording a pose in the settings window."""
        try:
            ok, frame, _status = camera.read()
            if not ok or frame is None:
                return None
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = hands.process(rgb)
            if not results.multi_hand_landmarks:
                return None
            return [(p.x, p.y, p.z) for p in results.multi_hand_landmarks[0].landmark]
        except Exception:
            log.exception("could not read a frame while recording a gesture")
            return None

    def _save_custom(items) -> None:
        nonlocal recorded
        custom_gestures.save(CUSTOM_PATH, items)
        recorded = list(items)
        pipeline.set_custom(recorded)
        log.info("recorded gestures saved: %s",
                 ", ".join("%s -> %s" % (g["name"], g["action"]) for g in recorded) or "none")

    def _open_settings() -> None:
        nonlocal pipeline, camera, idle_since, idle_frame, prev_t, recorded

        def save(edits):
            nonlocal camera
            camera = apply_live_settings(cfg, edits, persist_skip, camera, log)
            log.info("settings saved: %s", ", ".join(sorted(edits)))

        # Return to the previous pause/mode state afterward, but discard any
        # held button, armed close, or buffered gesture before opening the UI.
        try:
            dispatcher.release_all(force=True)
            active_camera = ((camera.active_index, *camera.current_resolution())
                             if camera.active_index is not None else None)
            scan_cfg = dict(cfg)
            active_index = camera.active_index
            saved = show_settings(dict(cfg), DEFAULT_CONFIG, set(persist_skip or {}),
                                  _CONFIG_RANGES, active_camera,
                                  lambda cancelled: detect_settings_cameras(scan_cfg, active_index, cancelled),
                                  save, lambda: quit_flag["quit"],
                                  capture=_capture_landmarks,
                                  custom_gestures=recorded,
                                  save_custom=_save_custom)
            if saved:
                dispatcher.notice = "Settings saved"
        except Exception as exc:
            log.exception("settings window could not open")
            dispatcher.notice = "Settings unavailable - see eidak.log"
            print(f"Settings could not open: {exc}")
        finally:
            pipeline = GesturePipeline(cfg, recorded)
            idle_since = None
            idle_frame = 0
            prev_t = time.time()

    def _preview_key(key: int) -> bool:
        if key in (ord("q"), ord("Q")) or _window_closed(window):
            return False
        if key in (ord("s"), ord("S")):
            _open_settings()
        elif key in (ord("m"), ord("M")):
            print("Mode:", dispatcher.toggle_mode())
        elif key in (ord("p"), ord("P")):
            dispatcher.paused = not dispatcher.paused
        elif key in (ord("+"), ord("=")):
            cfg["sensitivity"] = round(min(3.0, float(cfg["sensitivity"]) + 0.1), 2)
            print("Sensitivity:", cfg["sensitivity"])
        elif key == ord("-"):
            cfg["sensitivity"] = round(max(0.4, float(cfg["sensitivity"]) - 0.1), 2)
            print("Sensitivity:", cfg["sensitivity"])
        return True

    def _emergency_stop(reason: str) -> None:
        try:
            dispatcher.release_all(force=True)
        except Exception:
            pass
        print(reason)
        log.warning("emergency stop: %s", reason)

    def _pause_for_corner(reason: str) -> None:
        """The pointer reached a screen corner. That used to quit the program, so
        reaching for a window's X or the Start button closed Eidak (review item).
        Release whatever is held and pause instead: the user resumes with an open
        palm or by pressing P."""
        try:
            dispatcher.release_all(force=True)
        except Exception:
            pass
        dispatcher.paused = True          # the setter clears notice, so set it after
        dispatcher.notice = "PAUSED - pointer hit a screen corner (open palm or P to resume)"
        print(reason)
        log.warning("corner fail-safe: %s", reason)

    corner_guard = CornerGuard()
    corner_zone = int(cfg.get("failsafe_zone_px", 3))

    prev_t = time.time()
    fps = 0.0
    frame_errors = 0          # consecutive per-frame failures (item 16)
    idle_since = None         # last time a hand was seen; idle = slow down (item 15)
    idle_frame = 0
    print("Running. S opens settings, Q quits, M switches mouse/video mode, P pauses.")
    log.info("run started (camera %s via %s)", camera.active_index, camera.backend_name)
    try:
        while True:
            if quit_flag["quit"]:
                print("Quit hotkey pressed.")
                break
            try:
                ok, frame, status = camera.read()
            except Exception:
                frame_errors += 1
                log.exception("camera read error #%d", frame_errors)
                if frame_errors >= 30:
                    _emergency_stop(f"Too many camera errors ({frame_errors}); stopping.")
                    return 1
                time.sleep(0.05)
                continue
            if not ok:
                canvas = np.zeros((480, 800, 3), dtype=np.uint8)
                draw_hud(canvas, dispatcher.mode, dispatcher.paused, "", fps,
                         dispatcher.notice or status or "Camera problem", False, False)
                cv2.imshow(window, canvas)
                if not _preview_key(cv2.waitKey(30) & 0xFF):
                    break
                continue

            frame = cv2.flip(frame, 1)  # selfie view: hand right = cursor right

            # When no hand has been around for a while, process every 3rd frame:
            # hand tracking is the expensive part (item 15).
            idle = idle_since is not None and (time.time() - idle_since) > 5.0
            if idle:
                idle_frame += 1
                if idle_frame % 3 != 0:
                    draw_hud(frame, dispatcher.mode, dispatcher.paused, "", fps,
                             dispatcher.notice or status, camera.low_light, False)
                    cv2.imshow(window, frame)
                    if not _preview_key(cv2.waitKey(10) & 0xFF):
                        break
                    continue

            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                results = hands.process(rgb)

                lm = None
                if results.multi_hand_landmarks:
                    lm = [(p.x, p.y, p.z) for p in results.multi_hand_landmarks[0].landmark]
                    if cfg.get("show_landmarks", True):
                        drawing.draw_landmarks(
                            frame,
                            results.multi_hand_landmarks[0],
                            mp.solutions.hands.HAND_CONNECTIONS,
                            styles.get_default_hand_landmarks_style(),
                            styles.get_default_hand_connections_style(),
                        )

                now = time.time()
                state, events = pipeline.process(lm, now)
                if state.found:
                    idle_since = now
                    idle_frame = 0
                elif idle_since is None:
                    idle_since = now
                # Corner fail-safe, checked BEFORE pyautogui is asked to move the
                # cursor (item 3a). Two reasons it comes first: pyautogui refuses
                # the move while the physical mouse sits in a corner, and a pointer
                # parked there at launch is not a gesture, so it must not pause
                # Eidak before it has processed a single frame (Dec 10 log).
                if _failsafe_corner_hit(corner_zone):
                    if corner_guard.check(True):
                        _pause_for_corner("Paused: the mouse is in a screen corner.")
                else:
                    corner_guard.check(False)
                    try:
                        dispatcher.handle(events, state)
                    except pyautogui.FailSafeException:
                        # The physical mouse reached a corner between the check and
                        # the move. Never leave a held button behind, and never quit:
                        # pause once per fresh entry (review item).
                        if corner_guard.check(True):
                            _pause_for_corner("Paused: the mouse is in a screen corner.")
                frame_errors = 0
            except pyautogui.FailSafeException:
                if corner_guard.check(True):
                    _pause_for_corner("Paused: the mouse is in a screen corner.")
                continue
            except Exception:
                frame_errors += 1
                log.exception("frame processing error #%d", frame_errors)
                if frame_errors >= 30:
                    _emergency_stop(f"Too many processing errors ({frame_errors}); stopping.")
                    return 1
                continue

            dt = now - prev_t
            prev_t = now
            if dt > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / dt)

            dispatcher.pose_label = pipeline.engine.pose_label
            draw_hud(frame, dispatcher.mode, dispatcher.paused, pipeline.last_gesture,
                     fps, dispatcher.notice or status, camera.low_light, state.found,
                     active_window=dispatcher.active_window,
                     pose=pipeline.engine.pose_label,
                     mapping=str(cfg.get("mapping_mode", "absolute")))
            cv2.imshow(window, frame)

            if not _preview_key(cv2.waitKey(1 if not idle else 10) & 0xFF):
                break
    except KeyboardInterrupt:
        pass
    finally:
        if hotkey_registered and keyboard is not None:
            try:
                keyboard.unhook_all_hotkeys()
            except Exception:
                pass
        try:
            dispatcher.release_all(force=True)  # never leave a mouse button held down
        except Exception:
            pass
        save_config(_config_to_save(cfg, persist_skip))
        # Cleanup each resource independently: one failing close must not
        # prevent the camera or OpenCV windows from being released.
        if hands is not None:
            try:
                hands.close()
            except Exception:
                log.exception("failed to close MediaPipe")
        try:
            camera.release()
        except Exception:
            log.exception("failed to release camera")
        try:
            cv2.destroyAllWindows()
        except Exception:
            log.exception("failed to destroy OpenCV windows")
        log.info("run stopped")
    print("Stopped.")
    return 0


def _window_closed(window: str) -> bool:
    """True when the user clicked the window's X (item 4)."""
    try:
        return cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1
    except Exception:
        return False


def selftest() -> int:
    """--selftest: prove this build can load MediaPipe's hand model and process a
    frame, without a camera, a display or a mouse.

    CI used to run only `Eidak.exe --help` on the packaged build, and --help
    never touches MediaPipe: a build that shipped without MediaPipe's model data
    passed the smoke test and then failed on the first real frame (review item).
    """
    if mp is None:
        print("SELFTEST FAILED: mediapipe is not importable")
        return 1
    if cv2 is None:
        print("SELFTEST FAILED: opencv is not importable")
        return 1
    try:
        with _quiet_native_stderr():
            hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
                model_complexity=0,
            )
        try:
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
            for _ in range(3):
                with _quiet_native_stderr():
                    results = hands.process(frame)
            _ = results.multi_hand_landmarks  # attribute must exist on a real result
            # The overlay runs on every frame, and it pulls in MediaPipe's
            # drawing_utils (and matplotlib underneath): draw once so a build
            # that lost those files fails HERE and not on the user's screen.
            from mediapipe.framework.formats import landmark_pb2
            landmarks = landmark_pb2.NormalizedLandmarkList()
            for i in range(21):
                landmarks.landmark.add(x=0.3 + 0.02 * i, y=0.4 + 0.01 * i, z=0.0)
            canvas = np.zeros((480, 640, 3), dtype=np.uint8)
            mp.solutions.drawing_utils.draw_landmarks(
                canvas,
                landmarks,
                mp.solutions.hands.HAND_CONNECTIONS,
                mp.solutions.drawing_styles.get_default_hand_landmarks_style(),
                mp.solutions.drawing_styles.get_default_hand_connections_style(),
            )
        finally:
            hands.close()
        if getattr(sys, "frozen", False) and sys.platform == "win32":
            # Verify the frozen app has both Tk's extension and Tcl/Tk data
            # without opening a window on the CI runner.
            import tkinter as tk

            tk.Tcl().eval("info patchlevel")
            if not os.path.isfile(os.path.join(os.environ.get("TK_LIBRARY", ""), "tk.tcl")):
                raise RuntimeError("packaged Tk library is missing")
    except Exception as exc:
        print(f"SELFTEST FAILED: {type(exc).__name__}: {exc}")
        return 1
    # The log is part of startup: a read-only folder must not stop the app.
    log = _setup_logging()
    log.info("selftest passed")
    print(f"SELFTEST OK: MediaPipe Hands loaded and processed a frame. "
          f"Log: {getattr(log, 'log_path', '') or 'unavailable (no-op handler)'}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Eidak - hand gesture PC control")
    parser.add_argument("--mode", choices=["mouse", "media"], help="starting mode")
    parser.add_argument("--camera", type=int, help="force a camera index (strict: no fallback)")
    parser.add_argument("--list-cameras", action="store_true", help="list detected cameras and exit")
    parser.add_argument("--sensitivity", type=float, help="cursor sensitivity 0.1 - 10.0")
    parser.add_argument("--preset", choices=sorted(POINTER_PRESETS),
                        help="pointer response preset (precise, normal, fast)")
    parser.add_argument("--smoothing", type=float,
                        help="cursor smoothing 0.0 - 0.95 (higher = steadier, laggier)")
    parser.add_argument("--deadzone", type=float,
                        help="ignore hand jitter smaller than this, 0.0 - 0.2")
    parser.add_argument("--swipe-preset", choices=sorted(SWIPE_PRESETS),
                        help="swipe sensitivity preset (slow, normal, fast)")
    parser.add_argument("--diagnose", action="store_true", help="camera diagnostics and exit")
    parser.add_argument("--selftest", action="store_true",
                        help="load MediaPipe and process a frame, then exit (used by CI)")
    parser.add_argument("--reset-config", action="store_true",
                        help="delete config.json and start from the defaults")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.reset_config:
        try:
            os.remove(CONFIG_PATH)
            print(f"Removed {CONFIG_PATH}")
        except FileNotFoundError:
            print(f"No config.json to remove ({CONFIG_PATH})")
        except Exception as exc:
            print(f"Could not remove {CONFIG_PATH}: {exc}")

    cfg = load_config()
    # Command-line choices are one-off: remember what they replaced, so saving on
    # exit cannot turn `--camera 2` into a permanent setting.
    persist_skip: dict = {}
    if args.mode:
        persist_skip["start_mode"] = cfg["start_mode"]
        cfg["start_mode"] = args.mode
    if args.camera is not None:
        if not 0 <= args.camera <= 16:
            parser.error("--camera must be between 0 and 16")
        persist_skip["camera_index"] = cfg["camera_index"]
        persist_skip["camera_strict"] = cfg["camera_strict"]
        cfg["camera_index"] = args.camera
        cfg["camera_strict"] = True  # --camera means THIS camera, not a hint (item 12)
    if args.sensitivity is not None:
        if not 0.1 <= args.sensitivity <= 10.0:
            parser.error("--sensitivity must be between 0.1 and 10.0")
        persist_skip["sensitivity"] = cfg["sensitivity"]
        cfg["sensitivity"] = args.sensitivity
    if args.preset:
        # A preset is a one-off too: keep every value it sets out of config.json,
        # or one fast run would quietly become the new default.
        for _key in POINTER_PRESETS[args.preset]:
            persist_skip.setdefault(_key, cfg[_key])
        persist_skip["pointer_preset"] = cfg["pointer_preset"]
        cfg = apply_pointer_preset(cfg, args.preset)
        cfg["pointer_preset"] = args.preset
    if args.smoothing is not None:
        if not 0.0 <= args.smoothing <= 0.95:
            parser.error("--smoothing must be between 0.0 and 0.95")
        persist_skip.setdefault("smoothing", cfg["smoothing"])
        cfg["smoothing"] = args.smoothing
    if args.deadzone is not None:
        if not 0.0 <= args.deadzone <= 0.2:
            parser.error("--deadzone must be between 0.0 and 0.2")
        persist_skip.setdefault("pointer_deadzone", cfg["pointer_deadzone"])
        cfg["pointer_deadzone"] = args.deadzone
    if args.swipe_preset:
        for _key in SWIPE_PRESETS[args.swipe_preset]:
            persist_skip.setdefault(_key, cfg[_key])
        persist_skip["swipe_preset"] = cfg["swipe_preset"]
        cfg = apply_swipe_preset(cfg, args.swipe_preset)
        cfg["swipe_preset"] = args.swipe_preset

    if args.list_cameras:
        return list_cameras(cfg)
    if args.diagnose:
        return diagnose_cameras(cfg)
    if not _single_instance_ok():
        if _focus_existing_window():
            print("Eidak is already running - brought its window to the front.")
        else:
            print("Eidak is already running. Close that window first, or use its own")
            print("window; a second copy cannot share the camera.")
        return 0
    try:
        return run(cfg, persist_skip=persist_skip)
    except KeyboardInterrupt:
        return 0
    except Exception as exc:  # last line of defence: never die silently
        log = _setup_logging()
        log.exception("unhandled error")
        _report_fatal(f"Eidak stopped unexpectedly:\n{type(exc).__name__}: {exc}\n"
                      f"Details: {getattr(log, 'log_path', '') or LOG_PATH}", log)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

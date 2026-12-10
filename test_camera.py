#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless tests for Eidak's camera module and install-time helpers.

No real camera is needed: classification, grayscale detection, backend
ordering and config diff-saving are all pure logic.

Run:  python test_camera.py
"""
import json
import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import camera as cam
import hand_gesture_control as hgc


def check(name, cond):
    if not cond:
        raise AssertionError(name)
    print(f"  ok  {name}")


def test_classify_attempt():
    check("no device", cam.classify_attempt(False, False, 0.0) == cam.NO_DEVICE)
    check("opened no frames", cam.classify_attempt(True, False, 0.0) == cam.OPENED_NO_FRAMES)
    check("black frames", cam.classify_attempt(True, True, 2.0) == cam.BLACK_FRAMES)
    check("ok", cam.classify_attempt(True, True, 50.0) == cam.OK)
    check("threshold boundary", cam.classify_attempt(True, True, 5.0) == cam.OK)


def test_looks_grayscale():
    gray = np.full((64, 64, 3), 128, np.uint8)
    color = gray.copy()
    color[:, :, 2] = 220  # strong red channel
    check("gray frame is grayscale", cam.looks_grayscale(gray) is True)
    check("color frame is not", cam.looks_grayscale(color) is False)
    check("none frame is grayscale", cam.looks_grayscale(None) is True)
    check("2d frame is grayscale", cam.looks_grayscale(np.zeros((8, 8), np.uint8)) is True)


def test_backends_no_cap_any_on_windows():
    if cam.cv2 is None:
        print("  skip backends test (no cv2)")
        return
    m = cam.CameraManager(dict(hgc.DEFAULT_CONFIG))
    backends = m._backends()
    system = __import__("platform").system()
    if system == "Windows":
        check("no CAP_ANY on Windows",
              all(b != cam.cv2.CAP_ANY for b, _ in backends))
        check("DSHOW first on Windows",
              backends[0][0] == cam.cv2.CAP_DSHOW)
    else:
        check("backends listed", len(backends) >= 1)


def test_probe_plan_last_camera_first():
    backends = cam.CameraManager(dict(hgc.DEFAULT_CONFIG))._backends()
    if not backends:
        print("  skip probe-plan last-camera test (no cv2 / no camera backends)")
        return
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg["last_camera"] = {"index": 2, "backend": backends[0][0]}
    m = cam.CameraManager(cfg)
    plan = m._probe_plan()
    check("last working camera probed first",
          plan[0]["index"] == 2 and plan[0]["backend"] == cfg["last_camera"]["backend"])
    check("no duplicate of the last-working pair",
          not any(p["index"] == plan[0]["index"] and p["backend"] == plan[0]["backend"]
                  and p["fourcc"] == plan[0]["fourcc"] for p in plan[1:]))


def test_probe_plan_strict():
    if not cam.CameraManager(dict(hgc.DEFAULT_CONFIG))._backends():
        print("  skip probe-plan strict test (no cv2 / no camera backends)")
        return
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg["camera_index"] = 1
    cfg["camera_strict"] = True
    m = cam.CameraManager(cfg)
    plan = m._probe_plan()
    check("strict mode only tries the chosen index",
          all(p["index"] == 1 for p in plan))


def test_save_config_diff_only(tmp_path=None):
    original_config_path = hgc.CONFIG_PATH
    import tempfile

    # Keep every test write inside its own temporary directory. Never touch or
    # delete the user's real config.json, even when this suite runs locally.
    with tempfile.TemporaryDirectory(prefix="eidak-config-test-") as tmpdir:
        try:
            hgc.CONFIG_PATH = os.path.join(tmpdir, "config.json")
            cfg = dict(hgc.DEFAULT_CONFIG)
            cfg["sensitivity"] = 2.0
            cfg["last_camera"] = {"index": 1, "backend": 700}
            hgc.save_config(cfg)
            with open(hgc.CONFIG_PATH, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            check("changed keys saved",
                  saved.get("sensitivity") == 2.0 and saved.get("last_camera", {}).get("index") == 1)
            check("default keys not saved", "frame_width" not in saved and "pinch_ratio" not in saved)
            cfg2 = hgc.load_config()
            check("round-trip sensitivity", cfg2["sensitivity"] == 2.0)
            check("round-trip defaults intact", cfg2["frame_width"] == hgc.DEFAULT_CONFIG["frame_width"])
            hgc.save_config(dict(hgc.DEFAULT_CONFIG))
            with open(hgc.CONFIG_PATH, "r", encoding="utf-8") as fh:
                check("all-default saves empty diff", json.load(fh) == {})
        finally:
            hgc.CONFIG_PATH = original_config_path



def test_config_test_preserves_existing_config():
    import tempfile

    original_config_path = hgc.CONFIG_PATH
    with tempfile.TemporaryDirectory(prefix="eidak-preserve-test-") as tmpdir:
        sentinel = os.path.join(tmpdir, "real-config.json")
        with open(sentinel, "w", encoding="utf-8") as fh:
            fh.write('{"user_setting": "keep-me"}')
        hgc.CONFIG_PATH = sentinel
        try:
            test_save_config_diff_only()
        finally:
            hgc.CONFIG_PATH = original_config_path
        with open(sentinel, "r", encoding="utf-8") as fh:
            check("existing config survives config test", json.load(fh) == {"user_setting": "keep-me"})


def test_freeze_detection():
    # A frozen camera feeds identical frames; read() must flag it after the
    # configured window. We fake VideoCapture at the manager level.
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg["freeze_reconnect_sec"] = 0.05
    m = cam.CameraManager(cfg)

    frozen = np.full((480, 640, 3), 100, np.uint8)

    class FakeCap:
        def read(self):
            return True, frozen.copy()

    m.cap = FakeCap()
    m.active_index = 0
    m.active_backend = 0

    ok1, _, _ = m.read()
    check("first frozen frame passes", ok1 is True)
    # second identical frame starts the freeze clock
    ok2, _, _ = m.read()
    check("second frozen frame passes (clock starts)", ok2 is True)
    # pretend the clock has been running longer than the freeze window
    import time
    m._same_since = time.time() - 1.0
    ok3, _, status3 = m.read()
    check("frozen stream detected", ok3 is False and "froze" in status3)
    check("frozen camera handle is dropped, not kept", m.cap is None)

    # a frozen stream must actually go through the reopen path: with a working
    # cv2 it reopens the same camera, and the frozen handle is released first
    # (it used to stay open forever and keep returning the frozen picture).
    if cam.cv2 is not None:
        m3 = cam.CameraManager(dict(cfg))
        released = {"n": 0}

        class FrozenCap2:
            def read(self):
                return True, frozen.copy()

            def release(self):
                released["n"] += 1

        m3.cap = FrozenCap2()
        m3.active_index = 0
        m3.active_backend = 0
        m3.read()
        m3.read()
        m3._same_since = time.time() - 1.0
        ok5, _, status5 = m3.read()
        check("frozen stream reports a reconnect", ok5 is False and "froze" in status5)
        check("frozen handle released before the reopen", released["n"] == 1)

    # a changing picture must NOT trigger freeze detection
    m2 = cam.CameraManager(dict(cfg))
    frames = {"i": 0}

    class LiveCap:
        def read(self):
            frames["i"] += 1
            f = np.full((480, 640, 3), frames["i"] % 250, np.uint8)
            return True, f

    m2.cap = LiveCap()
    for _ in range(5):
        ok4, _, _ = m2.read()
    check("changing frames never freeze", ok4 is True)


def test_failed_reopen_releases_old_handle():
    """When the quick reopen fails, the OLD camera handle must be released
    first: single-connection Windows cameras block every retry otherwise."""
    if cam.cv2 is None:
        print("  skip failed-reopen test (no cv2)")
        return
    cfg = dict(hgc.DEFAULT_CONFIG)
    m = cam.CameraManager(cfg)
    released = {"old": False}

    class OldCap:
        def read(self):
            return False, None
        def release(self):
            released["old"] = True

    class FailCap:
        def __init__(self, *a, **k):
            pass
        def isOpened(self):
            return False
        def release(self):
            pass

    m.cap = OldCap()
    m.active_index, m.active_backend = 0, 0
    m._last_reconnect_attempt = -100.0  # force an immediate reconnect attempt
    orig = cam.cv2.VideoCapture
    cam.cv2.VideoCapture = lambda *a, **k: FailCap()
    try:
        for _ in range(15):
            m.read()
        check("old handle released after failed reopen", released["old"] is True)
        check("cap cleared after failed reopen", m.cap is None)
        # a cap-less read must RETRY the reopen on backoff, not give up
        m._last_reconnect_attempt = -100.0
        ok2, _, status2 = m.read()
        check("cap-less read keeps reconnecting", ok2 is False and "Reconnecting" in status2)
    finally:
        cam.cv2.VideoCapture = orig


def test_successful_reopen_swaps_handle():
    """A successful quick reopen replaces the handle and resets the backoff."""
    if cam.cv2 is None:
        print("  skip successful-reopen test (no cv2)")
        return
    cfg = dict(hgc.DEFAULT_CONFIG)
    m = cam.CameraManager(cfg)
    released = {"old": False}
    bright = np.full((480, 640, 3), 100, np.uint8)

    class OldCap:
        def read(self):
            return False, None
        def release(self):
            released["old"] = True

    class GoodCap:
        def isOpened(self):
            return True
        def set(self, *a):
            return True
        def read(self):
            return True, bright.copy()
        def release(self):
            pass

    m.cap = OldCap()
    m.active_index, m.active_backend = 0, 0
    m._reconnect_delay = 8.0
    orig = cam.cv2.VideoCapture
    cam.cv2.VideoCapture = lambda *a, **k: GoodCap()
    try:
        for _ in range(15):
            m.read()
        m.read()
        check("old handle released on failure path", released["old"] is True)
        check("new handle installed", isinstance(m.cap, GoodCap))
        check("backoff reset after success", m._reconnect_delay == 1.0)
        # stream reads again from the new handle
        ok2, frame2, _ = m.read()
        check("reads resume after reconnect", ok2 is True and frame2 is not None)
    finally:
        cam.cv2.VideoCapture = orig


def test_probe_plan_strict_ignores_different_last_camera():
    backends = cam.CameraManager(dict(hgc.DEFAULT_CONFIG))._backends()
    if not backends:
        print("  skip strict last-camera test (no cv2 / no camera backends)")
        return
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg["camera_index"] = 1
    cfg["camera_strict"] = True
    cfg["last_camera"] = {"index": 2, "backend": backends[0][0]}
    plan = cam.CameraManager(cfg)._probe_plan()
    check("strict mode never probes remembered different camera",
          bool(plan) and all(p["index"] == 1 for p in plan))


def test_diagnostics_reports_grayscale_camera_as_skipped():
    import contextlib
    import io

    if cam.cv2 is None:
        print("  skip grayscale diagnostics test (OpenCV unavailable)")
        return

    class FakeCap:
        # A real IR camera delivers a LIVE grayscale picture, so the frames have to
        # change from one to the next: a flat, unchanging frame is now reported as
        # a still image (a virtual camera) before the grayscale rule sees it.
        def __init__(self):
            self.rng = hgc.np.random.default_rng(11)

        def isOpened(self):
            return True

        def read(self):
            return True, self.rng.integers(90, 111, (40, 40), dtype=hgc.np.uint8)

        def get(self, prop):
            if prop == cam.cv2.CAP_PROP_FRAME_WIDTH:
                return 40
            if prop == cam.cv2.CAP_PROP_FRAME_HEIGHT:
                return 40
            return 0

        def release(self):
            pass

    original_indices = cam.CameraManager._indices
    original_backends = cam.CameraManager._backends
    original_capture = cam.cv2.VideoCapture
    original_report = cam._write_report
    try:
        cam.CameraManager._indices = lambda self: [0]
        cam.CameraManager._backends = lambda self: [(700, "Fake")]
        cam.cv2.VideoCapture = lambda index, backend: FakeCap()
        cam._write_report = lambda lines: None
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = cam.diagnose_cameras(dict(hgc.DEFAULT_CONFIG))
        text = output.getvalue()
        check("grayscale-only camera is reported as skipped",
              "grayscale/IR" in text and "skipped by app" in text)
        check("diagnostics does not claim skipped camera works",
              result == 1 and "At least one camera works" not in text)
    finally:
        cam.CameraManager._indices = original_indices
        cam.CameraManager._backends = original_backends
        cam.cv2.VideoCapture = original_capture
        cam._write_report = original_report


def test_report_goes_next_to_the_executable_when_frozen():
    """A frozen build must not write camera-report.txt into PyInstaller's
    temporary folder, which is deleted the moment the app exits (review item)."""
    import sys as _sys
    had_frozen = hasattr(_sys, "frozen")
    original_executable = _sys.executable
    original_dir = cam._app_dir()
    fake_exe = os.path.join(os.sep, "fake", "app", "Eidak.exe")
    expected = os.path.dirname(os.path.abspath(fake_exe))
    try:
        _sys.frozen = True
        _sys.executable = fake_exe
        check("frozen report dir follows the executable", cam._app_dir() == expected)
    finally:
        _sys.executable = original_executable
        if not had_frozen:
            del _sys.frozen
    check("source report dir is the script folder", cam._app_dir() == original_dir)


def test_report_falls_back_when_the_app_folder_is_read_only():
    """Program Files is not writable: the report must land somewhere, not vanish."""
    import tempfile
    original_app_dir = cam._app_dir
    original_gettempdir = cam.tempfile.gettempdir
    home = os.path.expanduser("~")
    stray = os.path.join(home, "camera-report.txt")
    had_stray = os.path.exists(stray)
    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            cam._app_dir = lambda: os.path.join(tmpdir, "program files", "eidak")
            cam.tempfile.gettempdir = lambda: tmpdir
            cam._write_report(["line one", "line two"])
        finally:
            cam._app_dir = original_app_dir
            cam.tempfile.gettempdir = original_gettempdir
        written = os.path.join(tmpdir, "camera-report.txt")
        check("unwritable app folder falls back to a writable one",
              os.path.exists(written))
        if os.path.exists(written):
            with open(written, "r", encoding="utf-8") as fh:
                check("fallback report has the full text", "line two" in fh.read())
    if not had_stray and os.path.exists(stray):
        os.remove(stray)


# --------------------------------------------------------------------------
# Virtual cameras: a still image is not a working camera (Dec 10 review)
# --------------------------------------------------------------------------
def _still_frame(b=100, g=120, r=140):
    """A flat, coloured frame: what a virtual camera's placeholder looks like.

    Coloured on purpose, so the grayscale rule does not claim it first and these
    tests really exercise the still-image rule."""
    frame = np.zeros((120, 160, 3), np.uint8)
    frame[:, :, 0] = b
    frame[:, :, 1] = g
    frame[:, :, 2] = r
    return frame


def _live_frames(n, level=120, seed=0, noise=6):
    """Frames from a real sensor: every pixel jitters a little, every frame."""
    rng = np.random.default_rng(seed)
    base = np.zeros((120, 160, 3), np.float32)
    base[:, :, 0] = level - 20
    base[:, :, 1] = level
    base[:, :, 2] = level + 20
    frames = []
    for _ in range(n):
        frames.append(np.clip(base + rng.normal(0, noise, base.shape), 0, 255).astype(np.uint8))
    return frames


class FakeCapture:
    """cv2.VideoCapture stand-in that hands back a fixed run of frames."""

    def __init__(self, frames, opened=True, stall_after=None, fps=0.0):
        self.frames = list(frames)
        self.opened = opened
        self.stall_after = stall_after
        self.fps = fps
        self.i = 0
        self.released = False

    def isOpened(self):
        return self.opened

    def read(self):
        if self.stall_after is not None and self.i >= self.stall_after:
            return False, None
        if not self.frames:
            return False, None
        frame = self.frames[min(self.i, len(self.frames) - 1)]
        self.i += 1
        return True, frame.copy()

    def get(self, prop):
        if prop == cam.cv2.CAP_PROP_FPS:
            return self.fps
        if prop == cam.cv2.CAP_PROP_FRAME_WIDTH:
            return 160
        if prop == cam.cv2.CAP_PROP_FRAME_HEIGHT:
            return 120
        return 0

    def set(self, prop, value):
        return True

    def release(self):
        self.released = True


class PickyCapture(FakeCapture):
    """A camera that only delivers frames once asked for one specific FOURCC.

    Some built-in cameras behave exactly like this: a plain open succeeds and
    then nothing arrives until the pixel format is set explicitly (Dec 10: the
    Windows Camera app opened camera 0 while OpenCV could not).
    """

    def __init__(self, frames, want_fourcc):
        super().__init__(frames)
        self.want = want_fourcc
        self.fourcc = None

    def set(self, prop, value):
        if prop == cam.cv2.CAP_PROP_FOURCC:
            self.fourcc = int(value)
        return True

    def read(self):
        if self.want and self.fourcc != cam.cv2.VideoWriter_fourcc(*self.want):
            return False, None
        return super().read()


def _probe(indices, make_cap, overrides=None):
    """Run CameraManager.open() over fake cameras, one backend, fast sampling."""
    original_indices = cam.CameraManager._indices
    original_backends = cam.CameraManager._backends
    original_capture = cam.cv2.VideoCapture
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg["static_sample_sec"] = 0.15
    cfg["allow_default_backend"] = False  # one backend keeps these tests OS-neutral
    cfg.update(overrides or {})
    manager = cam.CameraManager(cfg)
    made = {}

    def fake_capture(index, backend):
        made[index] = make_cap(index)
        return made[index]

    try:
        cam.CameraManager._indices = lambda self: list(indices)
        cam.CameraManager._backends = lambda self: [(700, "Fake")]
        cam.cv2.VideoCapture = fake_capture
        ok = manager.open()
    finally:
        cam.CameraManager._indices = original_indices
        cam.CameraManager._backends = original_backends
        cam.cv2.VideoCapture = original_capture
    return manager, ok, made


def test_frame_comparison_helpers():
    a = _still_frame()
    check("identical frames have zero difference", cam.frame_difference(a, a.copy()) == 0.0)
    check("identical frames change no pixels", cam.frame_changed_ratio(a, a.copy()) == 0.0)
    live = _live_frames(2, seed=1)
    check("live frames differ", cam.frame_difference(live[0], live[1]) > 0.5)
    check("live frames change pixels", cam.frame_changed_ratio(live[0], live[1]) > 0.005)
    check("different sizes are never identical",
          cam.frame_difference(a, np.full((60, 80, 3), 120, np.uint8)) == float("inf"))
    check("different sizes count as fully changed",
          cam.frame_changed_ratio(a, np.full((60, 80, 3), 120, np.uint8)) == 1.0)


def test_frames_are_static():
    still = [_still_frame() for _ in range(6)]
    check("a repeated still image is static", cam.frames_are_static(still) is True)
    check("one frame is not evidence", cam.frames_are_static(still[:1]) is False)
    check("no frames is not evidence", cam.frames_are_static([]) is False)
    check("live frames are not static", cam.frames_are_static(_live_frames(6, seed=3)) is False)
    drift = [np.full((120, 160, 3), 100 + i * 4, np.uint8) for i in range(6)]
    check("a changing picture is not static", cam.frames_are_static(drift) is False)


def test_static_virtual_camera_is_skipped():
    """The Dec 10 case: the scan must walk past a still-image camera."""
    if cam.cv2 is None:
        print("  skip static-camera probe test (no cv2)")
        return

    def make_cap(index):
        if index == 0:
            return FakeCapture([_still_frame()])  # the "not available" placeholder
        return FakeCapture(_live_frames(12, seed=2))

    manager, ok, made = _probe([0, 1], make_cap)
    check("the scan skips the still-image camera", ok is True)
    check("it lands on the live camera", manager.active_index == 1)
    check("the skipped camera is remembered", any(i == 0 for i, _ in manager.static_skipped))
    check("the rejected camera handle is released", made[0].released is True)
    summary = manager.attempt_summary()
    check("the summary says why camera 0 was skipped",
          any("camera 0" in line and "still image" in line for line in summary))
    check("the summary says which camera is used",
          any("camera 1" in line and "using it" in line for line in summary))


def test_static_camera_only_reports_static_failure():
    if cam.cv2 is None:
        print("  skip static-only failure test (no cv2)")
        return
    manager, ok, _ = _probe([0], lambda index: FakeCapture([_still_frame()]))
    check("a still image is not a working camera", ok is False)
    check("the failure is reported as a still image",
          manager.failure_kind == cam.STATIC_FRAMES)


def test_dark_live_camera_is_kept():
    """A genuinely dark camera belongs to the low-light path, not this check."""
    if cam.cv2 is None:
        print("  skip dark-camera test (no cv2)")
        return
    dark = _live_frames(12, level=12, seed=4)
    manager, ok, _ = _probe([0], lambda index: FakeCapture(dark))
    check("a dark but live camera is kept", ok is True and manager.active_index == 0)
    check("a dark camera is not called a virtual camera", manager.static_skipped == [])


def test_dark_still_camera_is_not_rejected():
    """Below static_min_brightness we do not judge: denoising hides the difference."""
    if cam.cv2 is None:
        print("  skip dark-still test (no cv2)")
        return
    dark_still = [np.full((120, 160, 3), 12, np.uint8) for _ in range(8)]
    dark_still = [f + np.array([0, 0, 20], np.uint8) for f in dark_still]
    manager, ok, _ = _probe([0], lambda index: FakeCapture(dark_still))
    check("a dark frame is left to the low-light path", ok is True)
    check("it is not counted as a virtual camera", manager.static_skipped == [])


def test_static_check_can_be_switched_off():
    if cam.cv2 is None:
        print("  skip static-switch test (no cv2)")
        return
    manager, ok, _ = _probe([0], lambda index: FakeCapture([_still_frame()]),
                            {"skip_static_cameras": False})
    check("skip_static_cameras=False keeps the old behaviour",
          ok is True and manager.active_index == 0)


def test_static_check_does_not_guess_from_too_few_frames():
    """A camera that delivers a few frames then stalls is not a virtual camera."""
    if cam.cv2 is None:
        print("  skip too-few-frames test (no cv2)")
        return
    manager, ok, _ = _probe([0], lambda index: FakeCapture([_still_frame()], stall_after=3))
    check("too few frames never rejects a camera", ok is True and manager.active_index == 0)
    check("nothing was recorded as a virtual camera", manager.static_skipped == [])


def test_list_cameras_marks_a_virtual_camera():
    import contextlib
    import io

    if cam.cv2 is None:
        print("  skip list-cameras test (no cv2)")
        return
    original_indices = cam.CameraManager._indices
    original_backends = cam.CameraManager._backends
    original_capture = cam.cv2.VideoCapture
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg["static_sample_sec"] = 0.15

    def fake_capture(index, backend):
        if index == 0:
            return FakeCapture([_still_frame()])
        return FakeCapture(_live_frames(12, seed=5))

    try:
        cam.CameraManager._indices = lambda self: [0, 1]
        cam.CameraManager._backends = lambda self: [(700, "Fake")]
        cam.cv2.VideoCapture = fake_capture
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cam.list_cameras(cfg)
        text = output.getvalue()
    finally:
        cam.CameraManager._indices = original_indices
        cam.CameraManager._backends = original_backends
        cam.cv2.VideoCapture = original_capture
    check("the virtual camera is named as such", "still image (virtual camera)" in text)
    check("the real camera is offered as usable", "color - usable" in text)
    check("the list says how to pick one", "Eidak.exe --camera 1" in text)
    check("a usable camera means success", code == 0)


def test_corner_guard_does_not_fire_at_launch():
    """Dec 10 log: a pointer parked in a corner paused the app on startup."""
    guard = hgc.CornerGuard()
    check("a corner at launch does not pause", guard.check(True) is False)
    check("still parked, still no pause", guard.check(True) is False)
    check("leaving the zone arms it", guard.check(False) is False)
    check("a real corner entry pauses once", guard.check(True) is True)
    check("staying in the corner does not pause again", guard.check(True) is False)
    check("leaving and returning pauses again",
          guard.check(False) is False and guard.check(True) is True)


def test_camera_failure_message_names_the_exe():
    """A packaged Eidak.exe has no Python: the hints must be runnable."""
    cfg = dict(hgc.DEFAULT_CONFIG)
    camera = cam.CameraManager(cfg)
    camera.failure_kind = cam.STATIC_FRAMES
    rung = "MJPG 1280x720"
    camera._note({"index": 0, "name": "DirectShow", "rung": rung}, "did not open")
    camera._note({"index": 1, "name": "DirectShow", "rung": rung},
                 "still image (virtual camera) - skipped")
    text = "\n".join(hgc.camera_failure_lines(camera))
    check("the still-image case is explained", "virtual camera" in text)
    check("camera 0 is reported as not opening",
          "camera 0: did not open on any backend or setting" in text)
    check("camera 1 is reported as a virtual camera",
          "camera 1: only a still image" in text)
    check("the hint names Eidak.exe --list-cameras", "Eidak.exe --list-cameras" in text)
    check("the hint names Eidak.exe --diagnose", "Eidak.exe --diagnose" in text)
    check("the log is named as the place with the details", "eidak.log" in text)
    check("no hint tells a packaged user to run python", "python hand_gesture_control.py" not in text)


def test_static_sampling_is_paced_to_the_camera():
    """Polled faster than it produces, a driver repeats its buffered frame - and a
    real camera would then look like a still image. Reads have to be paced."""
    if cam.cv2 is None:
        print("  skip sampling-pace test (no cv2)")
        return
    import time as _time
    cap = FakeCapture(_live_frames(20, seed=6), fps=20.0)  # 50 ms per frame
    manager = cam.CameraManager(dict(hgc.DEFAULT_CONFIG))
    started = _time.time()
    frames = manager._sample(cap, want=5, budget_sec=2.0)
    elapsed = _time.time() - started
    check("the sampler collects the frames it asks for", len(frames) == 5)
    check("sampling waits for the camera instead of hammering it", elapsed >= 0.15)


def test_open_rungs_ladder_shape():
    """A plain open is not always enough: the ladder asks for a real format first."""
    cfg = dict(hgc.DEFAULT_CONFIG)
    rungs = cam.open_rungs(cfg)
    check("three rungs", len(rungs) == 3)
    check("MJPG with a concrete size comes first",
          rungs[0][1] == "MJPG" and rungs[0][2] == 1280 and rungs[0][3] == 720)
    check("YUY2 second", rungs[1][1] == "YUY2")
    check("driver defaults last", rungs[2][1] is None and rungs[2][2] is None)
    custom = cam.open_rungs({**cfg, "camera_open_width": 640, "camera_open_height": 480})
    check("the size comes from config", custom[0][2] == 640 and custom[0][3] == 480)
    check("a rung has a readable label", cam.rung_label("MJPG", 1280, 720) == "MJPG 1280x720")
    check("the defaults rung has a label too", cam.rung_label(None, None, None) == "driver defaults")


def test_open_ladder_finds_the_format_that_works():
    """A camera that only opens on YUY2 must still be found, and remembered."""
    if cam.cv2 is None:
        print("  skip open-ladder test (no cv2)")
        return
    manager, ok, made = _probe(
        [0], lambda index: PickyCapture(_live_frames(20, seed=8), "YUY2"))
    check("a camera that needs YUY2 is still found", ok is True and manager.active_index == 0)
    check("the format that worked is remembered", manager.active_rung.get("fourcc") == "YUY2")
    check("the running format is reported", "YUY2" in manager.rung_name)
    check("the winning combination is saved for next time",
          manager.cfg["last_camera"].get("fourcc") == "YUY2")
    tried = [a["rung"] for a in manager.attempts]
    check("the ladder was walked in order",
          tried[0].startswith("MJPG") and "YUY2" in tried[1])


def test_attempts_after_the_time_budget_are_reported():
    """A probe that runs out of time says what it never got to."""
    manager = cam.CameraManager(dict(hgc.DEFAULT_CONFIG))
    manager._note_skipped([{"index": 3, "name": "DirectShow", "rung": "MJPG 1280x720"}])
    check("an untried combination is named, not hidden",
          "not tried (probe time budget)" in manager.attempt_summary()[0])


def test_index_summary_reports_one_line_per_camera():
    manager = cam.CameraManager(dict(hgc.DEFAULT_CONFIG))
    rung = "MJPG 1280x720"
    for name in ("DirectShow", "MediaFoundation"):
        manager._note({"index": 0, "name": name, "rung": rung}, "did not open")
    manager._note({"index": 1, "name": "DirectShow", "rung": rung},
                  "still image (virtual camera) - skipped")
    manager._note({"index": 2, "name": "DirectShow", "rung": rung}, "opened, using it")
    lines = manager.index_summary()
    check("one line per camera index", len(lines) == 3)
    check("a camera that never opened is named as such",
          lines[0] == "camera 0: did not open on any backend or setting")
    check("a virtual camera is called one", "still image" in lines[1])
    check("the camera in use is called out", lines[2] == "camera 2: using it")


def test_settings_camera_inventory_leaves_active_camera_open():
    cfg = {**hgc.DEFAULT_CONFIG, "camera_index": 6, "camera_strict": True}
    events = []

    def open_mock(self, cancelled=None):
        index = self.cfg["camera_index"]
        events.append(("open", index))
        assert self.cfg["camera_strict"] and self.cfg["last_camera"] is None
        return index == 2

    def release_mock(self):
        events.append(("release", self.cfg["camera_index"]))

    with patch.object(cam.CameraManager, "open", open_mock), patch.object(
            cam.CameraManager, "release", release_mock), patch.object(
            cam.CameraManager, "current_resolution", return_value=(1920, 1080)):
        found = cam.detect_settings_cameras(cfg, active_index=6)
        check("only usable cameras and their measured resolution are listed",
              found == [(2, 1920, 1080)])
        check("every alternate camera is released and active index is not opened again",
              events == [(action, index) for index in range(5) for action in ("open", "release")])
        events.clear()
        check("camera discovery respects cancellation", not cam.detect_settings_cameras(
            cfg, active_index=6, cancelled=lambda: True) and not events)


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
    print(f"{len(tests)} camera tests passed")


if __name__ == "__main__":
    main()



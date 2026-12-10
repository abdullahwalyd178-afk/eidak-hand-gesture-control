# -*- coding: utf-8 -*-
"""Camera management and diagnostics for Eidak.

Split out of hand_gesture_control.py (step 0, mechanical - no behavior change).
fix/camera-install adds: startup progress + last-working-camera memory (item 10),
failure classification (item 11), strict selection + IR/virtual camera skip
(item 12), non-blocking reconnect (item 13), freeze detection + MJPG (item 14).
"""

from __future__ import annotations

import os
import platform
import sys
import tempfile
import time
from typing import Callable, List, Optional, Tuple

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover - reported nicely at runtime
    cv2 = None

# Failure classes for camera opening (item 11): each gets its own user guidance.
OK = "OK"
NO_DEVICE = "NO_DEVICE"                  # nothing opened at all: absent / busy / driver
OPENED_NO_FRAMES = "OPENED_NO_FRAMES"    # opened but delivered nothing: usually privacy block or a busy app
BLACK_FRAMES = "BLACK_FRAMES"            # frames arrive but are black: covered lens / IR-only camera
STATIC_FRAMES = "STATIC_FRAMES"          # frames arrive but never change: a still image, not video

PRIVACY_HINT = "Windows Settings > Privacy & security > Camera: allow desktop apps (ms-settings:privacy-webcam)"


def classify_attempt(opened: bool, got_frames: bool, mean_brightness: float,
                     black_threshold: float = 5.0) -> str:
    """Pure classification of one open attempt (item 11)."""
    if not opened:
        return NO_DEVICE
    if not got_frames:
        return OPENED_NO_FRAMES
    if mean_brightness < black_threshold:
        return BLACK_FRAMES
    return OK


def looks_grayscale(frame: np.ndarray, channel_spread: float = 4.0) -> bool:
    """Heuristic [untested on real IR hardware]: IR / Windows Hello cameras deliver
    R~G~B frames. Real color cameras almost never do. (item 12)"""
    if frame is None or frame.size == 0 or frame.ndim < 3 or frame.shape[2] < 3:
        return True
    b = frame[:, :, 0].astype(np.float32)
    g = frame[:, :, 1].astype(np.float32)
    r = frame[:, :, 2].astype(np.float32)
    spread = float(np.mean(np.abs(r - b)) + np.mean(np.abs(g - b)))
    return spread < channel_spread


def frame_signature(frame: np.ndarray, step: int = 8) -> Optional[np.ndarray]:
    """A small, cheap copy of a frame, for comparing one frame with the next.

    640x480 becomes 80x60: enough to notice that a picture changed, cheap enough
    to run on every probe."""
    if frame is None or frame.size == 0:
        return None
    return frame[::step, ::step].astype(np.int16)


def frame_difference(a: np.ndarray, b: np.ndarray) -> float:
    """Mean absolute difference between two frames (0.0 = identical pixels).

    Two frames of different sizes cannot be compared: reported as `inf` so the
    caller never mistakes a shape mismatch for a still image."""
    sa, sb = frame_signature(a), frame_signature(b)
    if sa is None or sb is None or sa.shape != sb.shape:
        return float("inf")
    return float(np.mean(np.abs(sa - sb)))


def frame_changed_ratio(a: np.ndarray, b: np.ndarray, pixel_delta: int = 1) -> float:
    """Fraction of sampled pixels that moved by more than `pixel_delta` levels.

    0.0 means every sampled pixel is unchanged. A live sensor always jitters a
    little, so this stays well above zero for real video even in a dark room."""
    sa, sb = frame_signature(a), frame_signature(b)
    if sa is None or sb is None or sa.shape != sb.shape:
        return 1.0
    return float(np.mean(np.abs(sa - sb) > pixel_delta))


def frames_are_static(frames: List[np.ndarray], max_diff: float = 0.5,
                      max_changed: float = 0.005) -> bool:
    """True when consecutive frames are effectively identical.

    A virtual camera (OBS, a phone-link app, a driver placeholder) opens happily
    and returns perfectly valid frames, but the frames are one still picture.
    That is the "This camera is not available" image: the probe used to accept
    it as a working camera and stopped there (Dec 10 review).

    A real camera never repeats a frame exactly - sensor noise alone keeps every
    pixel moving a little - so both tests have to say "nothing is happening"
    before a camera is called static. Two frames are the minimum; with fewer
    there is nothing to compare and the answer is False (never reject on a guess).
    """
    usable = [f for f in frames if f is not None and f.size > 0]
    if len(usable) < 2:
        return False
    diffs = []
    changed = []
    for i in range(len(usable) - 1):
        diffs.append(frame_difference(usable[i], usable[i + 1]))
        changed.append(frame_changed_ratio(usable[i], usable[i + 1]))
    return max(diffs) <= max_diff and max(changed) <= max_changed


# --------------------------------------------------------------------------
# Camera manager: the part that treats the camera as unreliable hardware
# --------------------------------------------------------------------------
class CameraManager:
    """Opens the camera defensively and recovers when frames stop flowing.

    - Probes several camera indices and several OS backends.
    - Verifies real, non-black, non-grayscale frames before accepting a camera.
    - Remembers the last working (index, backend) and tries it first (item 10).
    - Detects mid-run freezes/disconnects and reconnects in short, non-blocking
      attempts pinned to the camera the user already chose (items 12, 13, 14).
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.cap = None
        self.active_index: Optional[int] = None
        self.active_backend: Optional[int] = None
        self.backend_name = ""
        self._fail_frames = 0
        self._last_reconnect_attempt = 0.0
        self._reconnect_delay = 1.0
        self.last_error = ""
        self.failure_kind = ""            # one of the classify_attempt codes
        self.attempts: List[dict] = []    # one record per camera/backend tried
        self.static_skipped: List[Tuple[int, str]] = []  # still-image cameras
        self.low_light = False
        self._last_sig: Optional[np.ndarray] = None
        self._same_since: Optional[float] = None

    # -- probing ------------------------------------------------------------
    def _backends(self) -> List[Tuple[int, str]]:
        system = platform.system()
        if cv2 is None:
            return []
        if system == "Windows":
            # CAP_ANY on Windows just retries DSHOW/MSMF with extra latency (item 10)
            return [(cv2.CAP_DSHOW, "DirectShow"), (cv2.CAP_MSMF, "MediaFoundation")]
        if system == "Darwin":
            return [(cv2.CAP_AVFOUNDATION, "AVFoundation"), (cv2.CAP_ANY, "Auto")]
        return [(cv2.CAP_V4L2, "V4L2"), (cv2.CAP_ANY, "Auto")]

    def _indices(self) -> List[int]:
        preferred = self.cfg.get("camera_index", -1)
        order = list(range(0, 5))
        if isinstance(preferred, int) and preferred >= 0:
            order = [preferred] + [i for i in order if i != preferred]
        return order

    def _probe_plan(self) -> List[Tuple[int, int, str]]:
        """(index, backend, name) attempts, best-known first (item 10)."""
        backends = self._backends()
        plan: List[Tuple[int, int, str]] = []
        strict = bool(self.cfg.get("camera_strict")) and isinstance(self.cfg.get("camera_index"), int) \
            and self.cfg.get("camera_index", -1) >= 0
        last = self.cfg.get("last_camera") or {}
        li, lb = last.get("index"), last.get("backend")
        name_of = {b: n for b, n in backends}
        # A remembered camera is only a hint in auto mode. In strict mode
        # (--camera), never probe a different index before the requested one.
        if (isinstance(li, int) and isinstance(lb, int) and lb in name_of
                and (not strict or li == self.cfg.get("camera_index"))):
            plan.append((li, lb, name_of[lb] + " (last working)"))
        indices = [self.cfg["camera_index"]] if strict else self._indices()
        for index in indices:
            for backend, name in backends:
                if plan and index == plan[0][0] and backend == plan[0][1]:
                    continue
                plan.append((index, backend, name))
        return plan

    def _configure(self, cap) -> None:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg["frame_width"])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg["frame_height"])
        cap.set(cv2.CAP_PROP_FPS, 30)
        if self.cfg.get("mjpg", True):
            # USB cameras at 720p need MJPG or the link starves (item 14)
            try:
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            except Exception:
                pass
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # deliver the freshest frame (item 14)
        except Exception:
            pass

    def _validate(self, cap, budget_sec: float = 2.5, need: int = 3) -> Tuple[str, Optional[np.ndarray]]:
        """Require several real, non-black frames before trusting a camera.
        Returns (classification, last_frame)."""
        deadline = time.time() + budget_sec
        got = 0
        last = None
        while time.time() < deadline and got < need:
            ok, frame = cap.read()
            if ok and frame is not None and frame.size > 0:
                last = frame
                if float(np.mean(frame)) > 5.0:
                    got += 1
            else:
                time.sleep(0.05)
        # OK only when we actually collected `need` good frames: one lucky
        # bright frame is not proof of a healthy stream (advisor review fix).
        if got >= need and last is not None:
            return classify_attempt(True, True, float(np.mean(last))), last
        if last is not None and float(np.mean(last)) <= 5.0:
            return classify_attempt(True, True, float(np.mean(last))), last  # black frames
        return classify_attempt(True, False, 0.0), None

    def _sample(self, cap, want: int = 8, budget_sec: float = 0.8) -> List[np.ndarray]:
        """Read up to `want` frames, giving up after `budget_sec`.

        Reads are paced to the camera's own frame rate. Polled faster than it
        produces, a driver hands back the same buffered frame again - and a real
        camera would then look like a still image. The budget only stops the probe
        from waiting on a camera that has nothing to give."""
        frames: List[np.ndarray] = []
        deadline = time.time() + max(0.0, float(budget_sec))
        interval = 1.0 / 30.0
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS))
            if 1.0 <= fps <= 240.0:
                interval = 1.0 / fps
        except Exception:
            pass
        while len(frames) < max(2, int(want)) and time.time() < deadline:
            try:
                ok, frame = cap.read()
            except Exception:
                break
            if ok and frame is not None and frame.size > 0:
                frames.append(frame)
                if len(frames) < int(want):
                    time.sleep(interval)
            else:
                time.sleep(0.02)
        return frames

    def _rejects_static(self, cap, index: int, name: str,
                        say: Callable[[str], None]) -> bool:
        """True when this camera is showing a still image instead of video.

        Virtual cameras (OBS, phone-link apps, driver placeholders) open fine and
        deliver valid frames, so the probe used to accept them: the user then sat
        in front of a frozen "This camera is not available" picture that looked
        like a working camera. Skipping them lets the scan move on to a real one.

        A genuinely dark camera is left alone: below `static_min_brightness` the
        low-light path owns the decision, because heavy denoising in a dark room
        can make real frames look almost identical."""
        if not self.cfg.get("skip_static_cameras", True):
            return False
        frames = self._sample(
            cap,
            want=int(self.cfg.get("static_sample_frames", 8)),
            budget_sec=float(self.cfg.get("static_sample_sec", 0.8)),
        )
        if not self.is_static(frames):
            return False
        say(f"Camera {index} via {name} shows a still image (virtual camera) - skipping")
        self.last_error = f"camera {index} via {name}: {STATIC_FRAMES}"
        self.static_skipped.append((index, name))
        return True

    def is_static(self, frames: List[np.ndarray]) -> bool:
        """True when these sampled frames are one still picture, not video.

        A genuinely dark camera is left alone: below `static_min_brightness` the
        low-light path owns the decision, because heavy denoising in a dark room
        can make real frames look almost identical."""
        usable = [f for f in frames if f is not None and f.size > 0]
        if len(usable) < 3:
            return False
        if float(np.mean(usable[-1])) < float(self.cfg.get("static_min_brightness", 20)):
            return False
        return frames_are_static(
            usable,
            max_diff=float(self.cfg.get("static_max_diff", 0.5)),
            max_changed=float(self.cfg.get("static_max_changed", 0.005)),
        )

    # -- attempt bookkeeping ------------------------------------------------
    def _note(self, index: int, name: str, result: str) -> None:
        """Record what happened to one camera/backend attempt."""
        self.attempts.append({"index": index, "name": name, "result": result})

    @staticmethod
    def _describe(verdict: str) -> str:
        return {
            OPENED_NO_FRAMES: "opened but delivered no frames",
            BLACK_FRAMES: "only black frames",
            STATIC_FRAMES: "still image (virtual camera)",
            NO_DEVICE: "did not open",
            OK: "opened",
        }.get(verdict, verdict)

    def attempt_summary(self) -> List[str]:
        """One short line per camera/backend tried, in probe order.

        The Dec 10 run moved from camera 0 to camera 1 without saying why, which
        left the user with no way to tell that his real camera had failed."""
        return [f"camera {a['index']} via {a['name']}: {a['result']}" for a in self.attempts]

    # -- open / close ---------------------------------------------------------
    def open(self, progress: Optional[Callable[[str], None]] = None) -> bool:
        """Full probe. Prints progress as it goes (item 10)."""
        self.release()
        say = progress or (lambda msg: None)
        attempts = self._probe_plan()
        total = len(attempts)
        self.attempts = []
        self.static_skipped = []
        saw_opened_no_frames = False
        saw_black = False
        saw_static = False
        for n, (index, backend, name) in enumerate(attempts, start=1):
            say(f"Trying camera {index} via {name} ({n}/{total})...")
            cap = None
            try:
                cap = cv2.VideoCapture(index, backend)
                if not cap.isOpened():
                    cap.release()
                    self._note(index, name, "did not open")
                    continue
                self._configure(cap)
                verdict, frame = self._validate(cap)
                if verdict == OK and frame is not None and self._rejects_static(cap, index, name, say):
                    cap.release()
                    self._note(index, name, "still image (virtual camera) - skipped")
                    saw_static = True
                    continue
                if verdict == OK and frame is not None and self.cfg.get("skip_grayscale_cameras", True) \
                        and looks_grayscale(frame):
                    # IR / virtual cameras open fine but are useless for hand tracking (item 12)
                    say(f"Camera {index} via {name} looks grayscale/IR - skipping")
                    cap.release()
                    self._note(index, name, "grayscale/IR - skipped")
                    saw_black = True
                    continue
                if verdict == OK:
                    self.cap = cap
                    self.active_index = index
                    self.active_backend = backend
                    self.backend_name = name.replace(" (last working)", "")
                    self._fail_frames = 0
                    self._reconnect_delay = 1.0
                    self.last_error = ""
                    self.failure_kind = ""
                    self._last_sig = None
                    self._same_since = None
                    self.cfg["last_camera"] = {"index": index, "backend": backend}
                    self._note(index, name, "opened, using it")
                    return True
                saw_opened_no_frames = saw_opened_no_frames or verdict == OPENED_NO_FRAMES
                saw_black = saw_black or verdict == BLACK_FRAMES
                self.last_error = f"camera {index} via {name}: {verdict}"
                self._note(index, name, self._describe(verdict))
                cap.release()
            except Exception as exc:
                self.last_error = str(exc)
                self._note(index, name, f"error: {exc}")
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
        # Classify the overall failure so run() can say something useful (item 11).
        # A still-image camera is named first: it is the one case that used to look
        # like success, so it is the case the user most needs explained.
        if saw_static:
            self.failure_kind = STATIC_FRAMES
        elif saw_opened_no_frames:
            self.failure_kind = OPENED_NO_FRAMES
        elif saw_black:
            self.failure_kind = BLACK_FRAMES
        else:
            self.failure_kind = NO_DEVICE
        self.last_error = self.last_error or "No working camera found"
        return False

    def _quick_reopen(self) -> bool:
        """One short attempt on the SAME camera (<1s budget), so the UI thread
        never freezes for tens of seconds during reconnect (items 12, 13)."""
        if self.active_index is None or self.active_backend is None:
            return False
        cap = None
        try:
            cap = cv2.VideoCapture(self.active_index, self.active_backend)
            if not cap.isOpened():
                cap.release()
                return False
            self._configure(cap)
            verdict, _ = self._validate(cap, budget_sec=0.8, need=2)
            if verdict == OK:
                old = self.cap
                self.cap = cap
                if old is not None:
                    try:
                        old.release()
                    except Exception:
                        pass
                self._fail_frames = 0
                self._reconnect_delay = 1.0
                self._last_sig = None
                self._same_since = None
                return True
            cap.release()
        except Exception as exc:
            self.last_error = str(exc)
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
        return False

    # -- reading ---------------------------------------------------------------
    @staticmethod
    def _signature(frame: np.ndarray) -> np.ndarray:
        return frame[::16, ::16].astype(np.int16)

    def read(self) -> Tuple[bool, Optional[np.ndarray], str]:
        """Returns (ok, frame, status_message). Reconnects automatically in
        short non-blocking attempts (item 13)."""
        if self.cap is None:
            # The old handle was released after a failure; retry the quick
            # reopen on the same backoff instead of giving up entirely.
            if self.active_index is None or self.active_backend is None:
                return False, None, "Camera is not open"
            now = time.time()
            if now - self._last_reconnect_attempt >= self._reconnect_delay:
                self._last_reconnect_attempt = now
                if self._quick_reopen():
                    return False, None, "Camera reconnected"
                self._reconnect_delay = min(self._reconnect_delay * 2, float(self.cfg["camera_reconnect_max_sec"]))
            return False, None, "Reconnecting camera... check the cable or close other camera apps"
        try:
            ok, frame = self.cap.read()
        except Exception as exc:
            ok, frame = False, None
            self.last_error = str(exc)
        if ok and frame is not None and frame.size > 0:
            self._fail_frames = 0
            brightness = float(np.mean(frame))
            self.low_light = brightness < float(self.cfg.get("low_light_threshold", 35))
            # A frozen driver keeps delivering the SAME frame: detect and recover (item 14)
            sig = self._signature(frame)
            now = time.time()
            if self._last_sig is not None and float(np.mean(np.abs(sig - self._last_sig))) < 0.5:
                if self._same_since is None:
                    self._same_since = now
                elif now - self._same_since > float(self.cfg.get("freeze_reconnect_sec", 4.0)):
                    # A frozen driver keeps handing back the same picture forever:
                    # the frame counter never fails, so the reconnect path below
                    # never ran and the frozen image stayed on screen (review
                    # item). Drop the handle and reopen the same camera now.
                    self._same_since = None
                    self._last_sig = None
                    self._last_reconnect_attempt = now
                    self._release_handle()
                    if self._quick_reopen():
                        return False, None, "Camera reconnected"
                    self._reconnect_delay = min(
                        self._reconnect_delay * 2, float(self.cfg["camera_reconnect_max_sec"]))
                    return False, None, "Camera picture froze - reconnecting..."
            else:
                self._same_since = None
            self._last_sig = sig
            return True, frame, ""
        self._fail_frames += 1
        if self._fail_frames < 15:
            return False, None, "Camera frame dropped..."
        # The camera froze or was unplugged: try to bring it back, briefly (item 13)
        now = time.time()
        if now - self._last_reconnect_attempt >= self._reconnect_delay:
            self._last_reconnect_attempt = now
            # Release the OLD handle BEFORE retrying: many Windows cameras allow
            # only one connection, so keeping the broken handle open makes every
            # later reopen attempt fail (advisor review fix).
            self._release_handle()
            if self._quick_reopen():
                return False, None, "Camera reconnected"
            self._reconnect_delay = min(self._reconnect_delay * 2, float(self.cfg["camera_reconnect_max_sec"]))
        return False, None, "Reconnecting camera... check the cable or close other camera apps"

    def _release_handle(self) -> None:
        old = self.cap
        self.cap = None
        if old is not None:
            try:
                old.release()
            except Exception:
                pass

    def release(self) -> None:
        self._release_handle()


# --------------------------------------------------------------------------
# Camera listing / diagnostics (for the "the camera does not work" moments)
# --------------------------------------------------------------------------
def list_cameras(cfg: dict) -> int:
    """--list-cameras: show every camera this PC offers, with its resolution.

    So the user can pick one deliberately with `--camera N` instead of letting
    the automatic scan choose for him (Dec 10 review: the scan picked a virtual
    camera that only had a still image to give)."""
    if cv2 is None:
        print("OpenCV is not installed. Run:  pip install -r requirements.txt")
        return 1
    probe = CameraManager({**cfg, "skip_grayscale_cameras": False})
    want = int(cfg.get("static_sample_frames", 8))
    budget = float(cfg.get("static_sample_sec", 0.8))
    print("Cameras found on this PC:")
    print(f"  {'index':<7}{'backend':<19}{'size':<12}kind")
    usable: List[int] = []
    silent: List[int] = []
    for index in probe._indices():
        answered = False
        for backend, name in probe._backends():
            cap = None
            try:
                cap = cv2.VideoCapture(index, backend)
                if not cap.isOpened():
                    continue
                answered = True
                frames = probe._sample(cap, want=want, budget_sec=budget)
                if not frames:
                    print(f"  {index:<7}{name:<19}{'-':<12}opens but delivers no frames")
                    break
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                size = f"{w}x{h}"
                if probe.is_static(frames):
                    print(f"  {index:<7}{name:<19}{size:<12}still image (virtual camera) - no video")
                elif looks_grayscale(frames[-1]):
                    print(f"  {index:<7}{name:<19}{size:<12}grayscale/IR - skipped by the app")
                else:
                    print(f"  {index:<7}{name:<19}{size:<12}color - usable")
                    usable.append(index)
                break  # one row per camera index is enough to choose from
            except Exception:
                pass
            finally:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
        if not answered:
            silent.append(index)
    print()
    if silent:
        # Answers the question a user actually asks: "where is my laptop camera?"
        print("No camera answered at index: " + ", ".join(str(i) for i in silent))
    if usable:
        best = usable[0]
        print(f"Start Eidak on one of them:   Eidak.exe --camera {best}")
        print("Without --camera the app picks the first usable camera itself.")
        return 0
    print("No usable camera found. Check that:")
    print("  - no other app (Zoom/Teams/Camera) is using the webcam")
    print("  - " + PRIVACY_HINT)
    print("  - the USB camera is plugged in firmly")
    print("  - a virtual camera (OBS, phone link) is not the only one that opens")
    return 1


def diagnose_cameras(cfg: dict) -> int:
    lines: List[str] = []

    def out(msg: str) -> None:
        print(msg)
        lines.append(msg)

    out("Eidak camera diagnostics")
    out("=" * 40)
    if cv2 is None:
        out("OpenCV is not installed. Run:  pip install -r requirements.txt")
        _write_report(lines)
        return 1
    manager = CameraManager(cfg)
    found_any = False
    for index in manager._indices():
        for backend, name in manager._backends():
            cap = None
            try:
                cap = cv2.VideoCapture(index, backend)
                if not cap.isOpened():
                    out(f"camera {index} via {name:<16} : not available ({NO_DEVICE})")
                    continue
                verdict, frame = manager._validate(cap)
                if verdict == OK:
                    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    still = manager.is_static(manager._sample(
                        cap,
                        want=int(cfg.get("static_sample_frames", 8)),
                        budget_sec=float(cfg.get("static_sample_sec", 0.8)),
                    ))
                    if still:
                        out(f"camera {index} via {name:<16} : still image, virtual camera "
                            f"({w}x{h}) - skipped by app, use --camera to pick another")
                        continue
                    is_gray = frame is not None and looks_grayscale(frame)
                    if is_gray and cfg.get("skip_grayscale_cameras", True):
                        out(f"camera {index} via {name:<16} : grayscale/IR ({w}x{h}) - skipped by app")
                        continue
                    kind = "grayscale/IR" if is_gray else "color"
                    out(f"camera {index} via {name:<16} : WORKING ({w}x{h}, {kind})")
                    found_any = True
                elif verdict == OPENED_NO_FRAMES:
                    out(f"camera {index} via {name:<16} : opens but delivers no frames "
                        f"({OPENED_NO_FRAMES}) - usually privacy settings or another app using it")
                else:
                    out(f"camera {index} via {name:<16} : only black frames ({verdict}) - lens covered or IR-only")
            except Exception as exc:
                out(f"camera {index} via {name:<16} : error {exc}")
            finally:
                if cap is not None:
                    cap.release()
    out("=" * 40)
    if not found_any:
        out("No working camera found. Check that:")
        out("  - no other app (Zoom/Teams/Camera) is using the webcam")
        out("  - " + PRIVACY_HINT)
        out("  - the USB camera is plugged in firmly")
        _write_report(lines)
        return 1
    out("At least one camera works. The app will pick it automatically.")
    _write_report(lines)
    return 0


def _app_dir() -> str:
    """Folder the diagnostics report belongs in.

    A frozen `Eidak.exe` runs from a temporary extraction folder that is deleted
    when the app exits, so a report written next to `__file__` vanished before
    anyone could send it (review item). Use the executable's own folder instead."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _write_report(lines: List[str]) -> None:
    """Diagnose-Camera.bat attaches this file to support requests (item 19).

    Tries the app folder first, then a writable fallback, because the exe may
    sit in a read-only place such as Program Files."""
    text = "\n".join(lines) + "\n"
    candidates = [os.path.join(_app_dir(), "camera-report.txt")]
    try:
        candidates.append(os.path.join(tempfile.gettempdir(), "camera-report.txt"))
    except Exception:
        pass
    try:
        candidates.append(os.path.join(os.path.expanduser("~"), "camera-report.txt"))
    except Exception:
        pass
    for path in candidates:
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except Exception:
            continue
        print(f"(report saved to {path})")
        return
    print("(could not save the report to a file - the text above is the full report)")

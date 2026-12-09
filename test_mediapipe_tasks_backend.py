#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless tests for the MediaPipe Tasks backend adapter.

These tests inject fake MediaPipe modules, so they need no camera, model file,
display, or native MediaPipe library. They verify the contract Eidak relies on:
config mapping, landmark conversion, strictly increasing VIDEO timestamps,
model lookup, overlay drawing, and idempotent close.

Run:  python test_mediapipe_tasks_backend.py
"""
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mediapipe_tasks_backend as backend_module
from mediapipe_tasks_backend import (
    HAND_CONNECTIONS,
    HandLandmarkerBackend,
    draw_hand_landmarks,
    find_model_path,
)


def check(name, cond):
    if not cond:
        raise AssertionError(name)
    print(f"  ok  {name}")


class FakePoint:
    def __init__(self, x, y, z):
        self.x = x
        self.y = y
        self.z = z


class FakeResult:
    def __init__(self, hand_landmarks):
        self.hand_landmarks = hand_landmarks


class FakeLandmarker:
    instances = []

    def __init__(self, options):
        self.options = options
        self.calls = []
        self.closed = False
        self.next_result = FakeResult([])
        FakeLandmarker.instances.append(self)

    @classmethod
    def create_from_options(cls, options):
        return cls(options)

    def detect_for_video(self, image, timestamp_ms):
        self.calls.append((image, timestamp_ms))
        return self.next_result

    def close(self):
        self.closed = True


class FakeImage:
    def __init__(self, image_format, data):
        self.image_format = image_format
        self.data = data


def install_fake_mediapipe():
    """Install fake mediapipe modules and return a restore function."""
    names = [
        "mediapipe",
        "mediapipe.tasks",
        "mediapipe.tasks.python",
        "mediapipe.tasks.python.vision",
    ]
    saved = {name: sys.modules.get(name) for name in names}

    mp = types.ModuleType("mediapipe")
    mp.Image = FakeImage
    mp.ImageFormat = types.SimpleNamespace(SRGB="SRGB")

    tasks = types.ModuleType("mediapipe.tasks")
    tasks_python = types.ModuleType("mediapipe.tasks.python")
    vision = types.ModuleType("mediapipe.tasks.python.vision")

    class BaseOptions:
        def __init__(self, model_asset_path):
            self.model_asset_path = model_asset_path

    class HandLandmarkerOptions:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    tasks_python.BaseOptions = BaseOptions
    vision.HandLandmarkerOptions = HandLandmarkerOptions
    vision.HandLandmarker = FakeLandmarker
    vision.RunningMode = types.SimpleNamespace(VIDEO="VIDEO")
    tasks.python = tasks_python
    tasks_python.vision = vision
    mp.tasks = tasks

    sys.modules.update({
        "mediapipe": mp,
        "mediapipe.tasks": tasks,
        "mediapipe.tasks.python": tasks_python,
        "mediapipe.tasks.python.vision": vision,
    })

    def restore():
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    return restore


def test_backend_contract(tmpdir):
    model_path = os.path.join(tmpdir, "hand_landmarker.task")
    with open(model_path, "wb") as handle:
        handle.write(b"fake model")

    restore = install_fake_mediapipe()
    try:
        cfg = {
            "max_num_hands": 2,
            "detection_confidence": 0.7,
            "presence_confidence": 0.6,
            "tracking_confidence": 0.5,
        }
        backend = HandLandmarkerBackend(cfg, model_path=model_path)
        fake = FakeLandmarker.instances[-1]
        options = fake.options
        check("model path reaches BaseOptions",
              options.base_options.model_asset_path == os.path.abspath(model_path))
        check("VIDEO running mode selected", options.running_mode == "VIDEO")
        check("num_hands mapped", options.num_hands == 2)
        check("detection confidence mapped",
              options.min_hand_detection_confidence == 0.7)
        check("presence confidence mapped",
              options.min_hand_presence_confidence == 0.6)
        check("tracking confidence mapped",
              options.min_tracking_confidence == 0.5)

        frame = object()
        check("no hand returns None", backend.process(frame, 1000) is None)
        check("first timestamp passed through", fake.calls[-1][1] == 1000)
        check("RGB image wrapper receives frame",
              fake.calls[-1][0].data is frame
              and fake.calls[-1][0].image_format == "SRGB")

        fake.next_result = FakeResult([[
            FakePoint(i / 100, i / 50, -i / 100) for i in range(21)
        ]])
        landmarks = backend.process(frame, 1000)
        check("repeated timestamp is bumped", fake.calls[-1][1] == 1001)
        check("21 landmarks converted to tuples",
              len(landmarks) == 21
              and landmarks[3] == (0.03, 0.06, -0.03))
        backend.process(frame, 900)
        check("backwards timestamp is bumped", fake.calls[-1][1] == 1002)

        backend.close()
        backend.close()
        check("close is idempotent", fake.closed)
        try:
            backend.process(frame, 2000)
        except RuntimeError:
            check("closed backend rejects frames", True)
        else:
            raise AssertionError("closed backend rejects frames")
    finally:
        restore()


def test_missing_model_is_clear(tmpdir):
    missing = os.path.join(tmpdir, "missing.task")
    check("missing explicit model returns None",
          find_model_path(missing) is None)
    try:
        HandLandmarkerBackend({}, model_path=missing)
    except RuntimeError as exc:
        check("missing model error names download step",
              "download_model.py" in str(exc))
    else:
        raise AssertionError("missing model error names download step")


def test_model_env_lookup(tmpdir):
    model_path = os.path.join(tmpdir, "env-model.task")
    with open(model_path, "wb") as handle:
        handle.write(b"fake model")
    old = os.environ.get(backend_module.MODEL_ENV_VAR)
    os.environ[backend_module.MODEL_ENV_VAR] = model_path
    try:
        check("environment model path is found",
              find_model_path() == os.path.abspath(model_path))
    finally:
        if old is None:
            os.environ.pop(backend_module.MODEL_ENV_VAR, None)
        else:
            os.environ[backend_module.MODEL_ENV_VAR] = old


class FakeFrame:
    shape = (100, 200, 3)


class FakeCv2:
    LINE_AA = 16

    def __init__(self):
        self.lines = []
        self.circles = []

    def line(self, frame, start, end, color, thickness, line_type):
        self.lines.append((start, end, color, thickness, line_type))

    def circle(self, frame, point, radius, color, thickness, line_type):
        self.circles.append((point, radius, color, thickness, line_type))


def test_overlay_drawing():
    landmarks = [(i / 20, i / 20, 0.0) for i in range(21)]
    fake_cv2 = FakeCv2()
    draw_hand_landmarks(FakeFrame(), landmarks, fake_cv2)
    check("overlay draws every hand connection",
          len(fake_cv2.lines) == len(HAND_CONNECTIONS))
    check("overlay draws every landmark", len(fake_cv2.circles) == 21)
    check("overlay clamps edge points",
          fake_cv2.circles[-1][0] == (199, 99))


def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_backend_contract(tmpdir)
        test_missing_model_is_clear(tmpdir)
        test_model_env_lookup(tmpdir)
    test_overlay_drawing()
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()

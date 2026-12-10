#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless tests for Eidak's config validation (hand_gesture_control).

No camera, display or real config.json is needed: validation is pure logic
and load_config is pointed at a temporary file.

Run:  python test_config.py
"""
import json
import logging
import os
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hand_gesture_control as hgc
from settings_window import changed_settings


def check(name, cond):
    if not cond:
        raise AssertionError(name)
    print(f"  ok  {name}")


def validated(**overrides):
    cfg = dict(hgc.DEFAULT_CONFIG)
    cfg.update(overrides)
    return hgc.validate_config(cfg)


def test_wrong_type_falls_back():
    out = validated(sensitivity="fast")
    check("string sensitivity falls back", out["sensitivity"] == hgc.DEFAULT_CONFIG["sensitivity"])
    out = validated(show_landmarks="yes")
    check("string bool falls back", out["show_landmarks"] == hgc.DEFAULT_CONFIG["show_landmarks"])
    out = validated(media_window_allowlist="youtube")
    check("string allowlist falls back",
          out["media_window_allowlist"] == hgc.DEFAULT_CONFIG["media_window_allowlist"])
    out = validated(media_window_allowlist=["vlc", 3])
    check("allowlist with non-string falls back",
          out["media_window_allowlist"] == hgc.DEFAULT_CONFIG["media_window_allowlist"])
    out = validated(media_window_allowlist=[""])
    check("blank allowlist token falls back",
          out["media_window_allowlist"] == hgc.DEFAULT_CONFIG["media_window_allowlist"])
    out = validated(last_camera={"index": "front", "backend": 700})
    check("last_camera with string index falls back", out["last_camera"] is None)


def test_out_of_range_falls_back():
    out = validated(sensitivity=999)
    check("huge sensitivity falls back", out["sensitivity"] == hgc.DEFAULT_CONFIG["sensitivity"])
    out = validated(camera_index=-5)
    check("camera_index below -1 falls back", out["camera_index"] == -1)
    out = validated(detection_confidence=2.0)
    check("confidence above 1 falls back",
          out["detection_confidence"] == hgc.DEFAULT_CONFIG["detection_confidence"])
    out = validated(frame_width=10)
    check("tiny frame_width falls back", out["frame_width"] == hgc.DEFAULT_CONFIG["frame_width"])
    out = validated(control_margin=0.75)
    check("degenerate control margin falls back",
          out["control_margin"] == hgc.DEFAULT_CONFIG["control_margin"])
    out = validated(start_mode="cinema")
    check("unknown start_mode falls back", out["start_mode"] == hgc.DEFAULT_CONFIG["start_mode"])


def test_valid_custom_values_kept():
    out = validated(sensitivity=2.0, camera_index=2, start_mode="media",
                    show_landmarks=False, frame_width=1280,
                    media_window_allowlist=["vlc"], last_camera={"index": 1, "backend": 700})
    check("valid sensitivity kept", out["sensitivity"] == 2.0)
    check("valid camera_index kept", out["camera_index"] == 2)
    check("valid start_mode kept", out["start_mode"] == "media")
    check("valid bool kept", out["show_landmarks"] is False)
    check("valid frame_width kept", out["frame_width"] == 1280)
    check("valid allowlist kept", out["media_window_allowlist"] == ["vlc"])
    check("valid last_camera kept", out["last_camera"] == {"index": 1, "backend": 700})
    out = validated(media_window_allowlist=[])
    check("empty allowlist remains explicit opt-out", out["media_window_allowlist"] == [])
    out = validated()
    check("all defaults pass validation untouched", out == hgc.DEFAULT_CONFIG)


def test_load_config_files(tmpdir):
    path = hgc.CONFIG_PATH
    tmp = os.path.join(tmpdir, "eidak-test-config.json")
    try:
        hgc.CONFIG_PATH = tmp
        # valid file: custom values survive the round trip through load_config
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"sensitivity": 2.5, "camera_index": 1}, fh)
        cfg = hgc.load_config()
        check("load_config keeps valid file values",
              cfg["sensitivity"] == 2.5 and cfg["camera_index"] == 1)
        # invalid values in a real file are replaced, not trusted
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"sensitivity": "fast", "smoothing": 42}, fh)
        cfg = hgc.load_config()
        check("load_config replaces invalid file values",
              cfg["sensitivity"] == hgc.DEFAULT_CONFIG["sensitivity"]
              and cfg["smoothing"] == hgc.DEFAULT_CONFIG["smoothing"])
        # corrupt JSON: never crash, always the defaults
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        cfg = hgc.load_config()
        check("corrupt JSON falls back to defaults", cfg == hgc.DEFAULT_CONFIG)
        # missing file: defaults
        os.remove(tmp)
        check("missing file falls back to defaults", hgc.load_config() == hgc.DEFAULT_CONFIG)
    finally:
        hgc.CONFIG_PATH = path
        if os.path.exists(tmp):
            os.remove(tmp)


def test_cli_rejects_invalid_overrides():
    original_path = hgc.CONFIG_PATH
    original_run = hgc.run
    calls = []
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            hgc.CONFIG_PATH = os.path.join(tmpdir, "config.json")
            hgc.run = lambda cfg, persist_skip=None: calls.append(
                (dict(cfg), dict(persist_skip or {}))) or 0
            invalid = [
                (["--camera", "-1"], "negative camera index rejected"),
                (["--camera", "17"], "camera index above range rejected"),
                (["--sensitivity", "0"], "zero sensitivity rejected"),
                (["--sensitivity", "11"], "excessive sensitivity rejected"),
                (["--sensitivity", "nan"], "NaN sensitivity rejected"),
            ]
            for argv, label in invalid:
                try:
                    hgc.main(argv)
                except SystemExit as exc:
                    check(label, exc.code == 2)
                else:
                    raise AssertionError(label)
            hgc.main(["--camera", "2", "--sensitivity", "2.0"])
            got, skip = calls[-1]
            check("valid CLI overrides reach run",
                  got["camera_index"] == 2 and got["camera_strict"]
                  and got["sensitivity"] == 2.0)
            check("CLI overrides are flagged as one-off",
                  set(skip) == {"camera_index", "camera_strict", "sensitivity"}
                  and skip["camera_index"] == hgc.DEFAULT_CONFIG["camera_index"]
                  and skip["camera_strict"] is False)
    finally:
        hgc.CONFIG_PATH = original_path
        hgc.run = original_run


def test_cli_overrides_are_not_written_to_config():
    """`--camera 2` used to be saved as a permanent setting with no way back
    (review item): a one-off flag must not rewrite config.json."""
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "config.json")
        original_path = hgc.CONFIG_PATH
        original_run = hgc.run
        try:
            hgc.CONFIG_PATH = path
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"sensitivity": 1.9, "start_mode": "media"}, fh)
            captured = {}

            def fake_run(cfg, persist_skip=None):
                captured["cfg"] = dict(cfg)
                captured["skip"] = dict(persist_skip or {})
                # what run() does in its finally block
                hgc.save_config(hgc._config_to_save(cfg, persist_skip))
                return 0

            hgc.run = fake_run
            hgc.main(["--camera", "2", "--mode", "mouse", "--sensitivity", "2.5"])
            with open(path, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            check("one-off flags still take effect for the run",
                  captured["cfg"]["camera_index"] == 2
                  and captured["cfg"]["start_mode"] == "mouse"
                  and captured["cfg"]["sensitivity"] == 2.5)
            check("camera index from the CLI is not persisted", "camera_index" not in saved)
            check("camera_strict from the CLI is not persisted", "camera_strict" not in saved)
            check("mode from the CLI does not overwrite the saved mode",
                  saved.get("start_mode") == "media")
            check("sensitivity from the CLI keeps the saved value",
                  saved.get("sensitivity") == 1.9)
        finally:
            hgc.CONFIG_PATH = original_path
            hgc.run = original_run


def test_a_one_off_preset_is_not_persisted():
    """`--preset fast` is for one run: it must not quietly become the saved
    defaults, or the next plain launch is fast too and nobody knows why."""
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "config.json")
        original_path = hgc.CONFIG_PATH
        original_run = hgc.run
        try:
            hgc.CONFIG_PATH = path
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"sensitivity": 1.9}, fh)
            captured = {}

            def fake_run(cfg, persist_skip=None):
                captured["cfg"] = dict(cfg)
                hgc.save_config(hgc._config_to_save(cfg, persist_skip))
                return 0

            hgc.run = fake_run
            hgc.main(["--preset", "fast"])
            fast = hgc.POINTER_PRESETS["fast"]
            check("the preset takes effect for the run",
                  captured["cfg"]["sensitivity"] == fast["sensitivity"]
                  and captured["cfg"]["smoothing"] == fast["smoothing"])
            with open(path, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            check("the preset's values are not written to config.json",
                  saved.get("sensitivity") == 1.9
                  and "pointer_preset" not in saved
                  and "smoothing" not in saved
                  and "pointer_deadzone" not in saved)
        finally:
            hgc.CONFIG_PATH = original_path
            hgc.run = original_run


def test_reset_config_removes_the_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "config.json")
        original_path = hgc.CONFIG_PATH
        original_run = hgc.run
        try:
            hgc.CONFIG_PATH = path
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"camera_index": 3}, fh)
            hgc.run = lambda cfg, persist_skip=None: 0
            hgc.main(["--reset-config"])
            check("--reset-config deletes config.json", not os.path.exists(path))
            hgc.main(["--reset-config"])  # no file: must not crash
            check("--reset-config with no file is harmless", True)
        finally:
            hgc.CONFIG_PATH = original_path
            hgc.run = original_run


def test_main_exits_quietly_when_eidak_is_already_running():
    """A repeated launch focuses the running window and returns 0 - it must not
    start a second camera loop."""
    original_guard = hgc._single_instance_ok
    original_focus = hgc._focus_existing_window
    original_run = hgc.run
    ran = []
    try:
        hgc._single_instance_ok = lambda: False
        hgc._focus_existing_window = lambda: True
        hgc.run = lambda cfg, persist_skip=None: ran.append(1) or 0
        code = hgc.main([])
        check("second launch returns 0", code == 0)
        check("second launch never starts the camera loop", ran == [])
        hgc._focus_existing_window = lambda: False
        check("second launch without a window to focus still exits quietly",
              hgc.main([]) == 0 and ran == [])
    finally:
        hgc._single_instance_ok = original_guard
        hgc._focus_existing_window = original_focus
        hgc.run = original_run


def test_edge_margin_cannot_be_smaller_than_the_corner_zone():
    """A config saved by an older version carries edge_margin_px 4, which put the
    pointer inside the corner zone the app treats as a fail-safe hit."""
    check("old 4 px edge margin is replaced by the new default",
          validated(edge_margin_px=4)["edge_margin_px"] == hgc.DEFAULT_CONFIG["edge_margin_px"])
    check("default edge margin stays outside the corner zone",
          hgc.DEFAULT_CONFIG["edge_margin_px"] > hgc.DEFAULT_CONFIG["failsafe_zone_px"])
    check("sane edge margin is kept", validated(edge_margin_px=20)["edge_margin_px"] == 20)
    check("corner zone is an integer pixel count",
          validated(failsafe_zone_px=2.5)["failsafe_zone_px"]
          == hgc.DEFAULT_CONFIG["failsafe_zone_px"])


def test_settings_diff_respects_locks_and_editable_scope():
    active = {**hgc.DEFAULT_CONFIG, **hgc.POINTER_PRESETS["fast"], "pointer_preset": "fast",
              "camera_index": 2, "camera_strict": True}
    proposed = {**active, "mapping_mode": "relative", "smoothing": 0.4,
                "camera_index": 1, "show_landmarks": False}
    edits = changed_settings(active, proposed, {"smoothing", "camera_index", "camera_strict"})
    check("diff keeps only deliberate unlocked settings edits", edits == {"mapping_mode": "relative"})


def test_settings_roundtrip_and_combined_cli_overrides():
    with tempfile.TemporaryDirectory() as tmpdir, patch.object(
            hgc, "CONFIG_PATH", os.path.join(tmpdir, "config.json")):
        with open(hgc.CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump({"pointer_preset": "fast", "smoothing": 0.55, "camera_index": 1,
                       "future_key": "preserved"}, fh)
        before = hgc.load_config()
        calls = []

        def fake_run(cfg, persist_skip):
            camera = object()
            edits = {"mapping_mode": "relative", "swipe_preset": "fast",
                     **hgc.SWIPE_PRESETS["fast"], "mapping_inset": 0.15}
            returned = hgc.apply_live_settings(cfg, edits, persist_skip, camera, logging.getLogger())
            calls.append(dict(cfg))
            check("pointer and swipe settings take effect without reopening camera",
                  returned is camera and all(cfg[k] == v for k, v in edits.items()))
            return 0

        with patch.object(hgc, "run", fake_run), patch.object(hgc, "_single_instance_ok", return_value=True):
            hgc.main(["--camera", "2", "--preset", "normal", "--smoothing", "0.6",
                      "--deadzone", "0.03", "--sensitivity", "3.0"])
        check("combined CLI flags still override for this run",
              calls[0]["camera_index"] == 2 and calls[0]["smoothing"] == 0.6
              and calls[0]["pointer_deadzone"] == 0.03)
        actual = hgc.load_config()
        check("settings round-trip preserves overrides equal to built-in defaults",
              actual["smoothing"] == 0.55 and actual["camera_index"] == 1)
        check("CLI preset and tuning do not leak into saved settings",
              all(actual[key] == before[key] for key in hgc.POINTER_PRESETS["fast"]))
        check("new choices survive reload alongside unknown keys",
              actual["mapping_inset"] == 0.15 and actual["mapping_mode"] == "relative"
              and actual["swipe_preset"] == "fast" and actual["future_key"] == "preserved")
        check("swipe preset thresholds survive reload",
              all(actual[key] == val for key, val in hgc.SWIPE_PRESETS["fast"].items()))


def test_settings_camera_switch_and_rollback():
    class Camera:
        def __init__(self, cfg, available=True):
            self.cfg = cfg
            self.available = available
            self.opened = False

        def open(self):
            self.opened = self.available
            return self.opened

        def release(self):
            self.opened = False

        def attempt_summary(self):
            return []

    cfg = dict(hgc.DEFAULT_CONFIG)
    old = Camera(cfg)
    old.open()
    log = logging.getLogger()
    edits = {"camera_index": 2, "camera_strict": True}
    with patch.object(hgc, "CameraManager", lambda cfg: Camera(cfg, available=False)), patch.object(
            hgc, "save_config") as save:
        try:
            hgc.apply_live_settings(cfg, edits, {}, old, log)
        except ValueError:
            check("failed camera switch restores the old camera without saving",
                  old.opened and cfg == hgc.DEFAULT_CONFIG and not save.called)
        else:
            raise AssertionError("unavailable camera was accepted")
    with patch.object(hgc, "CameraManager", Camera), patch.object(hgc, "save_config",
                                                                   side_effect=OSError("read-only")):
        try:
            hgc.apply_live_settings(cfg, edits, {}, old, log)
        except OSError:
            check("failed disk write rolls back camera and values", old.opened and cfg == hgc.DEFAULT_CONFIG)
        else:
            raise AssertionError("settings reported success after a disk write error")
    with patch.object(hgc, "CameraManager", Camera), patch.object(hgc, "save_config") as save:
        current = hgc.apply_live_settings(cfg, edits, {}, old, log)
        check("successful switch uses a strict camera and saves immediately",
              current.opened and not old.opened and current.cfg is cfg
              and cfg["camera_index"] == 2 and cfg["camera_strict"] and save.called)
    with patch.object(hgc, "save_config") as save:
        try:
            hgc.apply_live_settings(cfg, {"mapping_inset": float("nan")}, {}, current, log)
        except ValueError:
            check("invalid settings never reach the writer", not save.called)
        else:
            raise AssertionError("non-finite setting was accepted")


def main():
    test_wrong_type_falls_back()
    test_out_of_range_falls_back()
    test_valid_custom_values_kept()
    with tempfile.TemporaryDirectory() as tmpdir:
        test_load_config_files(tmpdir)
    test_cli_rejects_invalid_overrides()
    test_cli_overrides_are_not_written_to_config()
    test_a_one_off_preset_is_not_persisted()
    test_reset_config_removes_the_file()
    test_main_exits_quietly_when_eidak_is_already_running()
    test_edge_margin_cannot_be_smaller_than_the_corner_zone()
    test_settings_diff_respects_locks_and_editable_scope()
    test_settings_roundtrip_and_combined_cli_overrides()
    test_settings_camera_switch_and_rollback()
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()

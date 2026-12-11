#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Headless tests for recorded ("custom") gestures.

No camera and no display: templates are built from synthetic landmarks.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import custom_gestures as cg
from hand_gesture_control import (
    GestureEngine,
    Dispatcher,
    NullSink,
    HandState,
    GestureEvent,
    DEFAULT_CONFIG,
    CUSTOM_PATH,
)
from test_gestures import make_landmarks, cfg, feed, names


def check(label, condition):
    if not condition:
        raise AssertionError(label)
    print("  ok  " + label)


def pose(**kwargs):
    """Landmarks of one held pose, as the camera would deliver them."""
    return make_landmarks(**kwargs)


def test_vector_is_position_and_size_invariant():
    lm = pose(up=("index", "middle"))
    vector = cg.landmark_vector(lm)
    check("a pose becomes 42 numbers", len(vector) == 42)
    check("identical poses are distance 0", cg.distance(vector, vector) == 0.0)

    moved = [(x + 0.12, y - 0.07, z) for (x, y, z) in lm]
    check("moving the hand does not change the vector",
          cg.distance(vector, cg.landmark_vector(moved)) < 1e-9)

    bigger = [(0.5 + (x - 0.5) * 1.6, 0.9 + (y - 0.9) * 1.6, z) for (x, y, z) in lm]
    check("a hand closer to the camera does not change the vector",
          cg.distance(vector, cg.landmark_vector(bigger)) < 1e-9)

    check("too few landmarks is no vector", cg.landmark_vector(lm[:5]) is None)
    flat = [(0.5, 0.5, 0.0)] * 21
    check("a degenerate hand is no vector", cg.landmark_vector(flat) is None)


def test_template_needs_enough_frames():
    good = [pose(up=("ring",)) for _ in range(cg.MIN_TEMPLATE_FRAMES)]
    template = cg.template_from_frames(good)
    check("a held pose becomes a template", template is not None and len(template) == 42)
    check("too few frames is no template",
          cg.template_from_frames(good[:cg.MIN_TEMPLATE_FRAMES - 1]) is None)
    check("frames with no hand are ignored",
          cg.template_from_frames([None] * 20 + good) is not None)


def test_matching_picks_the_nearest_within_threshold():
    a = cg.template_from_frames([pose(up=("ring",)) for _ in range(10)])
    b = cg.template_from_frames([pose(up=("ring", "pinky")) for _ in range(10)])
    gestures = [{"name": "a", "action": "left_click", "template": a, "threshold": 0.05},
                {"name": "b", "action": "right_click", "template": b, "threshold": 0.05}]
    best, gap = cg.best_match(cg.landmark_vector(pose(up=("ring",))), gestures)
    check("the nearest template wins", best is not None and best["name"] == "a")
    best, _ = cg.best_match(cg.landmark_vector(pose(up=("ring", "pinky"))), gestures)
    check("the other pose matches its own template", best is not None and best["name"] == "b")
    best, gap = cg.best_match(cg.landmark_vector(pose()), gestures)
    check("a pose nothing resembles matches nothing", best is None)
    check("no gestures means no match", cg.best_match([0.0] * 42, [])[0] is None)


def test_names_are_unique():
    check("a blank name still gets one", cg.clean_name("   ") == "Gesture")
    check("a taken name is numbered",
          cg.clean_name("Wave", ["wave"]) == "Wave 2")
    check("numbering skips names already used",
          cg.clean_name("Wave", ["Wave", "wave 2"]) == "Wave 3")


def test_storage_round_trip_and_bad_files():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "custom_gestures.json")
        template = cg.template_from_frames([pose(up=("ring",)) for _ in range(10)])
        items = [{"name": "Wave", "action": "play_pause", "template": template,
                  "threshold": 0.12}]
        cg.save(path, items)
        loaded = cg.load(path)
        check("a saved gesture loads back",
              len(loaded) == 1 and loaded[0]["name"] == "Wave"
              and loaded[0]["action"] == "play_pause")
        check("the template survives the round trip",
              cg.distance(loaded[0]["template"], template) < 1e-9)

        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("a broken file loads as empty", cg.load(path) == [])

        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"gestures": [
                {"name": "ok", "action": "mute", "template": template},
                {"name": "no action", "action": "explode", "template": template},
                {"name": "short", "action": "mute", "template": [1, 2, 3]},
                "not a dict",
            ]}, fh)
        loaded = cg.load(path)
        check("only valid entries are kept", len(loaded) == 1 and loaded[0]["name"] == "ok")
        check("a missing file loads as empty", cg.load(os.path.join(tmp, "nope.json")) == [])


def test_rename_and_delete():
    template = cg.template_from_frames([pose(up=("ring",)) for _ in range(10)])
    items = [{"name": "One", "action": "mute", "template": template, "threshold": 0.1},
             {"name": "Two", "action": "mute", "template": template, "threshold": 0.1}]
    renamed = cg.rename(items, 0, "Two")
    check("renaming onto a taken name numbers it", renamed[0]["name"] == "Two 2")
    check("renaming leaves the other gesture alone", renamed[1]["name"] == "Two")
    check("the original list is untouched", items[0]["name"] == "One")
    check("delete removes one", [g["name"] for g in cg.remove(items, 1)] == ["One"])
    for bad in (-1, 5):
        try:
            cg.remove(items, bad)
        except IndexError:
            pass
        else:
            raise AssertionError("deleting a missing gesture must raise")


def test_engine_fires_a_recorded_gesture_once_and_moves_nothing():
    held = pose(up=("ring", "pinky"))
    template = cg.template_from_frames([held for _ in range(10)])
    gestures = [{"name": "Two", "action": "play_pause", "template": template,
                 "threshold": 0.05}]

    eng = GestureEngine(cfg(custom_confirm_frames=3), gestures)
    events = names(feed(eng, held, 100.0, frames=8))
    check("the recorded gesture fires", "CUSTOM:play_pause" in events)
    check("holding it fires it once", events.count("CUSTOM:play_pause") == 1)
    check("a recorded gesture never moves the cursor", "MOVE" not in events)
    check("the HUD can name what it saw", eng.pose_label == "RECORDED: Two")

    # release and hold again: it fires again
    eng.update(HandState(), 101.0)
    again = names(feed(eng, held, 102.0, frames=8))
    check("it fires again after the pose is released",
          again.count("CUSTOM:play_pause") == 1)

    other = GestureEngine(cfg(custom_confirm_frames=3), gestures)
    check("an unrelated pose does not fire it",
          "CUSTOM:play_pause" not in names(feed(other, pose(), 100.0, frames=8)))


def test_dispatcher_runs_the_assigned_action():
    sink = NullSink()
    disp = Dispatcher(sink, cfg())
    check("left click runs", disp.perform_recorded("left_click")
          and any(c[0] == "left_click" for c in sink.calls))
    check("scroll down runs", disp.perform_recorded("scroll_down")
          and any(c[0] == "scroll" and c[1][0] < 0 for c in sink.calls))
    check("space runs", disp.perform_recorded("play_pause")
          and ("press", ("space",)) in sink.calls)
    check("an unknown action is refused", disp.perform_recorded("explode") is False)

    sink2 = NullSink()
    disp2 = Dispatcher(sink2, cfg(start_mode="media"))
    disp2.handle([GestureEvent("CUSTOM:volume_up")], HandState(found=True))
    check("a recorded gesture works in video mode too",
          ("press", ("volumeup",)) in sink2.calls)


def test_defaults_and_path():
    check("the confirm-frame default exists", DEFAULT_CONFIG["custom_confirm_frames"] == 3)
    check("recorded gestures live beside config.json",
          os.path.basename(CUSTOM_PATH) == "custom_gestures.json")
    check("every action has a label", all(cg.ACTIONS.values()))


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("ALL CUSTOM GESTURE TESTS PASSED")


if __name__ == "__main__":
    main()

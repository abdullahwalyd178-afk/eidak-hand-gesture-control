# MediaPipe Tasks migration | هجرة MediaPipe Tasks

Status: **integrated** — Eidak now uses the supported MediaPipe Tasks
`HandLandmarker` API in the main app. The legacy `mp.solutions.hands` path and
the legacy mediapipe 0.10.x pin are gone.

Real-camera validation on Windows is still required before a release. The
adapter, model loading, blank-frame inference, overlay drawing, and headless
test suites can be verified without a camera; gesture feel, landmark jitter,
latency, and CPU use cannot.

## What changed

- `mediapipe_tasks_backend.HandLandmarkerBackend` wraps
  `vision.HandLandmarker` in VIDEO mode and returns the same
  `[(x, y, z), ...] | None` landmark shape `GesturePipeline` already consumed,
  so gesture classification, stabilization, mouse control, and media control
  did not need to change.
- `hand_gesture_control.run()` constructs the Tasks backend, passes a
  millisecond timestamp for every processed frame, and draws the skeleton with
  OpenCV using the standard 21-point hand connections.
- Config gained `presence_confidence` for the Tasks-only
  `min_hand_presence_confidence` option. Existing `max_num_hands`,
  `detection_confidence`, and `tracking_confidence` keys keep their meaning.
- `requirements.txt` and `pyproject.toml` now allow `mediapipe>=1.0,<2` and
  Python 3.9–3.14.
- CI tests Python 3.9–3.14 on Windows and Linux, plus a dedicated headless
  backend-adapter suite.

## Model asset

Tasks needs a separate `hand_landmarker.task` model; it is not bundled in the
mediapipe wheel.

- `download_model.py` downloads Google's official float16 model from
  `storage.googleapis.com/mediapipe-models`, verifies SHA-256
  `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`, and
  atomically writes `hand_landmarker.task` next to the app.
- `Install-And-Run.bat` runs the downloader when the model is missing. After
  setup, the app itself remains local and offline.
- Release and package CI download the same verified model and bundle it into
  `Eidak.exe` with PyInstaller's `--add-data`.
- At runtime the backend searches `EIDAK_HAND_MODEL`, the app folder,
  PyInstaller's bundle folder, and the executable folder, in that order.
- The downloaded model is git-ignored rather than committed as a binary blob.

## API mapping

| Legacy (`mp.solutions`) | Tasks (`mediapipe.tasks.python.vision`) |
|---|---|
| Bundled model | Separate verified `hand_landmarker.task` asset |
| `Hands(static_image_mode=False, max_num_hands, min_detection_confidence, min_tracking_confidence, model_complexity=0)` | `HandLandmarker.create_from_options(HandLandmarkerOptions(BaseOptions(model_asset_path=...), running_mode=VIDEO, num_hands, min_hand_detection_confidence, min_hand_presence_confidence, min_tracking_confidence))` |
| `hands.process(rgb_array)` | `detect_for_video(mp_image, timestamp_ms)` with strictly increasing timestamps |
| `results.multi_hand_landmarks[0].landmark` | `result.hand_landmarks[0]` |
| `mp.solutions.drawing_utils` | OpenCV lines/circles over `HAND_CONNECTIONS` |
| `model_complexity=0` | Official float16 HandLandmarker model |

## Remaining validation

- 👤 Run the packaged executable and the source install on a real Windows PC
  with a real webcam.
- 👤 Walk through every mouse-mode and video-mode gesture and compare feel
  against the legacy build: cursor stability, pinch thresholds, scroll,
  swipes, holds, false positives, and recovery after the hand leaves frame.
- 👤 Record approximate FPS/CPU on a modest machine.
- Retune thresholds only if real-camera evidence shows the Tasks landmarks
  behave differently; do not retune from synthetic tests alone.

# Changelog | سجل التغييرات

All notable changes to Eidak are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- **S** opens an in-app settings window for pointer mapping, sensitivity, smoothing,
  deadzone, pointer and swipe presets, and camera choice with detected resolution.
  Gestures pause while the window is open. Save applies changes immediately, and
  one-run CLI overrides remain separate from saved preferences.

## [Unreleased]

### Added
- **Record your own gesture.** The settings window (`S` in the preview) has a
  Recorded gestures box: name a pose, pick an action, press Record 3 s and hold
  the hand in front of the camera. Templates are matched on hand shape only
  (wrist-relative and scaled by hand size), so distance and position in the frame
  do not matter; a matching recorded pose wins over every built-in gesture and
  never moves the cursor. List, rename and delete them in the same box; they are
  stored in `custom_gestures.json` beside `config.json` and are not touched by
  `--reset-config`.

## [0.3.0] - 2026-12-10

The pointer mapping changed default: it is now absolute (the index tip position
in the frame is the cursor position). That is a behaviour change, hence the
minor version bump; `"mapping_mode": "relative"` restores the old mapping.

Follow-up to v0.2.1 from Abdullah's own run on his laptop, where the built-in
camera would not open in Eidak while the Windows Camera app opened it fine.

### Fixed
- **Every camera index is tried several ways before it is given up on.** A plain
  `VideoCapture` open is not always enough: the scan now asks each index for
  **MJPG 1280x720**, then **YUY2 1280x720**, then the driver's defaults, on
  DirectShow, MediaFoundation and (on Windows) the default backend, and stops at
  the first combination that delivers a live frame. The winning combination is
  saved in `last_camera` and tried first next time. A probe time budget
  (`camera_probe_budget_sec`) keeps the ladder from making startup slow.
- **A virtual camera is no longer mistaken for a working one.** OBS, a phone-link
  app and driver placeholders open like a real camera and then serve a single still
  image (the "This camera is not available" picture). The scan now samples several
  frames from each camera that opens and rejects the ones where nothing ever moves,
  so it moves on to the real camera instead of stopping on a dead picture. A dark
  but live camera is left alone (`static_min_brightness`), and `skip_static_cameras`
  turns the check off entirely.
- **The scan says what each camera gave.** Every backend/format/resolution attempt
  is logged with its outcome (`camera 0 via DirectShow (MJPG 1280x720): did not
  open`), and the failure message lists one line per camera index. A real camera
  that could not open used to be skipped in silence, which left no way to tell why.
- **A launch no longer starts paused when the mouse is parked in a corner.** The
  corner fail-safe now arms only after the pointer has been seen outside the corner
  zone, so a pointer sitting there at startup is not treated as a gesture.

### Added
- **The pointer is absolute by default.** `mapping_mode: "absolute"` maps the
  index tip's position in the frame straight onto the screen (top of the frame
  is the top of the screen, bottom is the bottom) however fast the hand moves;
  `mapping_inset` shrinks the working rectangle and is the control when it still
  moves too much. Smoothing and the deadzone still apply, sensitivity and the
  gains do not. `"relative"` keeps the old mapping and its presets. The active
  mode is printed at startup, written to `eidak.log`, and shown in the HUD.
- **Scroll is logged and verified.** Two fingers up is SCROLL and can never be
  swallowed by the MOVE state (MOVE needs the index alone); hand-down scrolls
  down, and every scroll step is logged with its direction and pending amount.
- **Swipes are tunable, and every gesture decision is logged.** Swipe thresholds
  (`swipe_min_travel`, `swipe_window_sec`, `swipe_axis_ratio`,
  `swipe_span_ratio`) are config, with `slow` / `normal` / `fast` presets on
  `--swipe-preset`; the defaults are gentler than before (18% of the frame
  inside 0.40 s, was 22% inside 0.30 s). Every recognised gesture, and every
  swipe that was rejected with its travel and reason, is written to `eidak.log`
  at INFO.
- **The cursor only moves on a deliberate point.** MOVE now needs the index
  clearly extended (`pointer_min_index_reach`) and held for
  `pointer_confirm_frames` frames; an ambiguous or unrecognised pose moves
  nothing. A `gesture_lockout_sec` pause after any gesture keeps one pose from
  bleeding into the next, and the HUD shows what pose the app thinks it sees.
- **The default pointer is slower.** The shipped defaults are now the `precise`
  preset (sensitivity 1.0, smoothing 0.55, deadzone 0.012, gain 0.85/1.25) after
  he asked for less movement by default; `+` / `-` in the preview window and
  `--preset normal|fast` move it the other way, and the active values are in the
  startup line and `eidak.log`.
- **Pointer response is tunable, with presets.** `sensitivity`, `smoothing` and a
  new `pointer_deadzone` (hand jitter below it moves nothing) control the cursor,
  and `pointer_gain_center` / `pointer_gain_edge` shape it so the middle of the
  frame is fine while the edges travel fast. Three named presets ship -
  `precise`, `normal`, `fast` - usable with `--preset`, and `--smoothing` /
  `--deadzone` override one value. A preset saved as `pointer_preset` in
  `config.json` sticks, and a hand-tuned value there still wins over it. The
  active values are logged at startup and printed, so tuning starts from a
  number instead of a guess.
- **`--list-cameras`** prints every camera index with its resolution and whether it
  is usable, a still image (virtual camera) or grayscale/IR, and the `--camera N`
  command to start on the one you pick. It also names the indexes where no camera
  answers at all.
- **`--camera N`** documented as the one-off override: it applies to that run only
  and is never saved into `config.json`.

### Changed
- Camera-failure hints name `Eidak.exe --list-cameras` / `Eidak.exe --diagnose`;
  the `python hand_gesture_control.py` form now appears only in the developer docs,
  where a packaged user would not look for it.

## [0.2.1] - 2026-12-10

Fixes from the code review Abdullah forwarded on Dec 10 2026.

### Fixed
- **Reaching a screen corner no longer closes the app.** The cursor was mapped
  4 px from the edge while the corner fail-safe fired inside the last 10 px, so
  aiming at a window's X or the Start button quit Eidak. The cursor now stays at
  least 12 px inside the screen (`edge_margin_px`), the corner zone is 3 px
  (`failsafe_zone_px`), and a corner hit **pauses** (releasing any held mouse
  button) instead of exiting. A config.json saved by an older version with
  `edge_margin_px: 4` is corrected automatically.
- **Startup failures are visible.** Errors used to print to a console that closed
  with the process, which looked like "the program does not open". They now go to
  `eidak.log` and to a Windows message box that stays until dismissed.
- **A read-only install folder no longer stops startup.** When the log cannot be
  written next to the exe (Program Files), Eidak logs to
  `%LOCALAPPDATA%\Eidak` and keeps running.
- **A frozen camera recovers.** Identical frames used to be reported once and
  then accepted again forever, so a frozen driver never reconnected. The handle
  is now released and the camera reopened.
- **`--camera`, `--mode` and `--sensitivity` are one-off.** They were saved into
  `config.json` as if the user had chosen them, with no way back. New
  `--reset-config` deletes `config.json` and starts from the defaults.
- **Video mode no longer freezes the cursor** when the focused window is not a
  known video player, which left no way to click the player into focus. Only the
  media keys stay gated.
- **One open hand does one thing.** A palm held for 1.5 s pressed play/pause and
  then also paused the app. The long-palm pause gesture is gone; the palm fires
  once and **P** pauses.
- **A second launch no longer opens a second window.** Clicking the icon again
  while Eidak was starting opened another window that could not get the camera
  and showed the driver's "camera not available" placeholder, which reads as a
  crash. A second launch now restores and focuses the running window and exits.
- **MediaPipe's startup banner is hidden.** "Created TensorFlow Lite XNNPACK
  delegate" and "Feedback manager requires a model with a single signature
  inference" are harmless, but they read as errors. Eidak now silences that
  native stderr chatter around MediaPipe startup and keeps its own messages.
- **Slow scrolling works.** The per-frame delta was truncated to an integer, so
  a slow two-finger scroll moved nothing. Fractions now accumulate into whole
  wheel steps.
- **Finger detection no longer depends on how high the fingertip is on screen.**
  A tilted open hand read as a fist (and a tilted fist as an open hand).
  Extension is measured from the wrist, so rotation does not matter.
- **`--diagnose` keeps its report.** It was written inside PyInstaller's
  temporary folder, which is deleted on exit; it now goes next to the exe, with a
  writable fallback.
- `docs/MEDIAPIPE_MIGRATION.md` said `0.10.14` was the last release with
  `mp.solutions.hands`. It is `0.10.21` (0.10.14 is no longer on PyPI and 0.10.30
  dropped the API).

### Changed
- The Windows build is now **onedir** instead of a single 240 MB exe: it starts
  without unpacking itself into a temp folder on every launch. The release ships
  `Eidak-windows-x64.zip` (extract it, then run `Eidak\Eidak.exe`) plus a
  `.sha256` file next to it.
- `jax`, `jaxlib` and `scipy` are excluded from the build. `matplotlib` is not:
  MediaPipe's `drawing_utils` imports it for the overlay.

### Added
- **`--selftest`**: loads the MediaPipe Hands solution, processes a frame and
  draws the overlay, then exits. CI runs it on the packaged exe on Windows, so a
  build that shipped without MediaPipe's model files fails there instead of on
  the user's machine. `--help` never loads MediaPipe and could not catch that.
- **`--reset-config`**: delete `config.json` and start from the defaults.
- The Windows package job now builds with `--collect-all mediapipe`, like the
  release job does.

## [0.2.0] - 2026-12-09

### Added
- **Ready-to-run Windows executable** — `Eidak.exe` is built on `windows-latest`
  with PyInstaller in CI and attached to every release, so the app runs with a
  double-click and no Python install. The build is smoke-tested
  (`Eidak.exe --help`) before it ships.
- **One-page gesture cheat sheet** — `docs/Eidak-Gestures-AR-EN.html`
  (Arabic + English) covering every gesture in both modes, the keyboard keys,
  pause and the emergency stop.
- The Release workflow can also be started manually (`workflow_dispatch`) and
  uploads the executable as a workflow artifact, so a build can be inspected
  before a tag is cut.
- GitHub Actions CI running the headless test suites on Windows and Linux.
- Config validation: invalid `config.json` values fall back to defaults with a warning.
- `pyproject.toml` project metadata and a Ruff lint configuration.

### Fixed
- MediaPipe is pinned to `0.10.21`: `0.10.14` is no longer on PyPI, and `0.10.30`
  and later dropped the `mp.solutions.hands` API this app is built on.
- Frozen builds (`Eidak.exe`) keep `config.json` and `eidak.log` next to the
  executable instead of inside PyInstaller's temporary extraction folder, so
  settings survive a restart.

## [1.0.0] - 2026-11-24

First public release.

### Added
- **Mouse mode** — move the cursor with the index finger; pinch thumb+index
  for left click (hold to drag); pinch thumb+middle for right click; two
  quick pinches for double click; index+middle swipe up/down to scroll;
  hold an open palm to pause/resume.
- **Video mode** (press `M` to switch) — open palm play/pause; swipe
  right/left to seek; swipe up/down for volume; fist twice to close the
  video/tab (first fist arms, second confirms); hold 3 fingers to speed up;
  hold 4 fingers (no thumb) to slow down; hold thumb up for fullscreen.
- **Keyboard controls** — `Q` quit, `M` switch mouse/video mode, `P` pause,
  `+` / `-` cursor sensitivity.
- **Camera reliability** — auto-probing of camera indices 0–4 and every
  Windows driver path (DirectShow, MediaFoundation); frame validation
  (black/empty frames are rejected); auto-reconnect with backoff if the
  camera freezes or is unplugged; on-screen low-light warning;
  `Diagnose-Camera.bat` standalone camera report.
- **Safety** — PyAutoGUI fail-safe: slam the real mouse into any screen
  corner for an emergency stop.
- **Settings** in `config.json` (camera index, sensitivity, speeds, …),
  written after the first run.
- **Privacy by design** — everything runs locally and offline; the camera
  feed is never recorded, uploaded or sent anywhere.
- **Guides** — full user manuals in Arabic (`UserGuide-AR.pdf`) and English
  (`UserGuide-EN.pdf`).
- **Windows installer** — `Install-And-Run.bat` installs dependencies on the
  first run and starts the app afterwards.
- MIT license.

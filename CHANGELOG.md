# Changelog | سجل التغييرات

All notable changes to Eidak are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- **MediaPipe Tasks migration** — hand tracking now uses the supported
  `HandLandmarker` Tasks API instead of the removed legacy
  `mp.solutions.hands` API. Eidak is no longer pinned to the legacy mediapipe 0.10.x line
  or capped at Python 3.12; Python 3.9–3.14 is supported. The official
  `hand_landmarker.task` model is checksum-verified during source setup and
  bundled into the Windows executable. Gesture logic and thresholds are
  unchanged, but real-camera validation on Windows is still required before
  release.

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

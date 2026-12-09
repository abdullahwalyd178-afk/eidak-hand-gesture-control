# Eidak | إيدك — Hand Gesture PC Control

[![Tests](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/actions/workflows/tests.yml/badge.svg)](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/abdullahwalyd178-afk/eidak-hand-gesture-control)](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%E2%80%933.14-blue.svg)](https://www.python.org/)

Control your computer with your hand through the webcam: move the mouse,
click, drag, scroll — plus a dedicated mode for video players
(play/pause, seek, volume, speed, fullscreen, close).

Everything runs **locally and offline**. No video or image ever leaves your PC.

---

## ⬇️ النسخة الجاهزة (مفيش Python) | Ready-to-run build (no Python)

**[نزّل `Eidak.exe` من صفحة الإصدارات](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/releases/latest)** —
دوس عليه ضغطتين وخلاص. لو ويندوز طلع تحذير SmartScreen: **More info ← Run anyway**.

Download `Eidak.exe` from the **[latest release](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/releases/latest)**
and double-click it. Windows 10/11 x64 + a webcam. SmartScreen warning? **More info → Run anyway**.

📄 كل الإيماءات في صورة واحدة / every gesture on one page:
[`docs/Eidak-Gestures-AR-EN.html`](docs/Eidak-Gestures-AR-EN.html)

---

## التثبيت (بالعربي)

1. نزّل الأداة: من صفحة المشروع اضغط **Code ← Download ZIP** وفك الضغط في أي مكان (يفضّل بارتيشن D).
2. لو Python مش متسطب عندك: نزّل **Python 3.12** من [python.org/downloads](https://www.python.org/downloads/) وحدّد خيار **"Add python.exe to PATH"** أثناء التثبيت.
3. افتح ملف **`Install-And-Run.bat`** بضغطتين. أول مرة هيجهّز كل حاجة لوحده، وبعدها هيشغّل الأداة على طول.
4. لو الكاميرا مشتغلتش: افتح **`Diagnose-Camera.bat`** وهو هيطبع تقرير كامل عن حالة كل كاميرا.

📖 **الدليل الكامل بالصور والجداول:** ملف `UserGuide-AR.pdf` جوه المشروع.

## Installation (English)

1. Download this project (**Code → Download ZIP**) and extract it anywhere.
2. Install **Python 3.9–3.14** (3.12 recommended) from [python.org](https://www.python.org/downloads/) — tick **"Add python.exe to PATH"**.
3. Double-click **`Install-And-Run.bat`**. The first run installs dependencies; then the app starts.
4. Camera trouble? Run **`Diagnose-Camera.bat`** for a full camera report.

📖 Full manual: `UserGuide-EN.pdf` (English) and `UserGuide-AR.pdf` (العربية).

## Gestures — Mouse mode | وضع الماوس

| Gesture | الإشارة | Action |
|---|---|---|
| ☝️ Index finger up | صباع السبابة بس مرفوع | Move the cursor / تحريك الماوس |
| 🤏 Pinch thumb + index | قرصة الإبهام مع السبابة | Left click (hold = drag) / كليك شمال (استمرار = سحب) |
| 🤏 Pinch thumb + middle | قرصة الإبهام مع الوسطاني | Right click / كليك يمين |
| 🤏🤏 Two quick pinches | قرصتين ورا بعض | Double click / دبل كليك |
| ✌️ Index + middle, move up/down | صباعين وحرّك إيدك فوق/تحت | Scroll / سكرول |
| ✋ Open palm (hold) | كف مفتوح (ثبّته) | Pause / resume / إيقاف مؤقت واستئناف |

## Gestures — Video mode | وضع الفيديو

Press **M** to switch. | اضغط حرف **M** للتبديل.

| Gesture | الإشارة | Action |
|---|---|---|
| ✋ Open palm (hold) | كف مفتوح | Play / pause / تشغيل وإيقاف |
| 👉 Swipe right | مسح يمين | Seek forward / تقديم (الخطوة حسب المشغّل) |
| 👈 Swipe left | مسح شمال | Seek back / ترجيع (الخطوة حسب المشغّل) |
| ⬆️ Swipe up | مسح فوق | Volume up / تعلية الصوت |
| ⬇️ Swipe down | مسح تحت | Volume down / وطية الصوت |
| ✊✊ Fist twice (1s each) | قبضة مرتين ورا بعض (كل مرة ثانية) | Close video/tab / قفل الفيديو (الأولى تجهّز والتانية تؤكد) |
| 🤟 3 fingers (hold) | 3 صوابع | Speed up / تسريع |
| 🖖 4 fingers no thumb (hold) | 4 صوابع من غير الإبهام | Speed down / تبطئة |
| 👍 Thumb up (hold) | إبهام لفوق | Fullscreen / ملء الشاشة |

## Keyboard | لوحة المفاتيح

**Q** quit · **M** switch mouse/video mode · **P** pause · **+ / −** cursor sensitivity

## Camera reliability | معالجة مشاكل الكاميرا

Built specifically to survive flaky cameras:

- **Auto-probing** of camera indices 0–4 and every Windows driver path (DirectShow, MediaFoundation) — it finds the working one itself.
- **Frame validation** — a camera that opens but sends black/empty frames is rejected.
- **Auto-reconnect** with backoff if the camera freezes or is unplugged mid-run; the app recovers alone when it comes back.
- **Low-light warning** on screen when the room is too dark for reliable tracking.
- **`Diagnose-Camera.bat`** — standalone report of every camera and driver, for troubleshooting.
- Settings (camera index, sensitivity, speeds…) live in `config.json` after the first run.

Emergency stop: slam the **real** mouse into any screen corner (PyAutoGUI fail-safe). The hand-driven cursor stays a few pixels away from the corners, so it never triggers this by itself.

## Requirements | المتطلبات

- Windows 10/11 (the code also runs on Linux/macOS, but `Install-And-Run.bat` is Windows-only and macOS needs Accessibility permission for PyAutoGUI) · Python 3.9–3.14 · any webcam
- `pip install -r requirements.txt` (done automatically by the .bat)
- Hand tracking uses the supported MediaPipe Tasks `HandLandmarker` API. Source setup downloads Google’s official `hand_landmarker.task` model once and verifies its checksum; the Windows executable bundles the model.

## Privacy | الخصوصية

All processing happens on your device. The camera feed is never recorded,
uploaded or sent anywhere. No account, no internet needed after installation.

## Development

```bash
python test_gestures.py     # headless gesture-logic tests (no camera needed)
python test_mediapipe_tasks_backend.py  # headless MediaPipe Tasks adapter tests
python hand_gesture_control.py --diagnose
python hand_gesture_control.py --mode media --camera 1 --sensitivity 1.6
```

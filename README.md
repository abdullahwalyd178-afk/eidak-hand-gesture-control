# Eidak | إيدك — Hand Gesture PC Control

[![Tests](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/actions/workflows/tests.yml/badge.svg)](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/abdullahwalyd178-afk/eidak-hand-gesture-control)](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%E2%80%933.12-blue.svg)](https://www.python.org/)

Control your computer with your hand through the webcam: move the mouse,
click, drag, scroll — plus a dedicated mode for video players
(play/pause, seek, volume, speed, fullscreen, close).

Everything runs **locally and offline**. No video or image ever leaves your PC.

---

## ⬇️ النسخة الجاهزة (مفيش Python) | Ready-to-run build (no Python)

**[نزّل `Eidak-windows-x64.zip` من صفحة الإصدارات](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/releases/latest)** —
فك الضغط في أي مكان، وبعدين دوس ضغطتين على `Eidak.exe` اللي جوه الفولدر. سيب الفولدر كله زي ما هو: الملفات اللي جانبه لازم تفضل معاه.
جانب الزيب ملف `.sha256` لو عايز تتأكد إن التحميل سليم. لو ويندوز طلع تحذير SmartScreen: **More info ← Run anyway**.

Download **`Eidak-windows-x64.zip`** from the **[latest release](https://github.com/abdullahwalyd178-afk/eidak-hand-gesture-control/releases/latest)**,
extract it anywhere and double-click **`Eidak.exe`** inside the `Eidak` folder. Keep
that folder together — the app needs the files next to the exe. A `.sha256` file
sits next to the zip if you want to check the download. Windows 10/11 x64 + a
webcam. SmartScreen warning? **More info → Run anyway**.

📄 كل الإيماءات في صورة واحدة / every gesture on one page:
[`docs/Eidak-Gestures-AR-EN.html`](docs/Eidak-Gestures-AR-EN.html)

---

## التثبيت (بالعربي)

1. نزّل الأداة: من صفحة المشروع اضغط **Code ← Download ZIP** وفك الضغط في أي مكان (يفضّل بارتيشن D).
2. لو Python مش متسطب عندك: نزّل **Python 3.11** من [python.org/downloads](https://www.python.org/downloads/) وحدّد خيار **"Add python.exe to PATH"** أثناء التثبيت.
3. افتح ملف **`Install-And-Run.bat`** بضغطتين. أول مرة هيجهّز كل حاجة لوحده، وبعدها هيشغّل الأداة على طول.
4. لو الكاميرا مشتغلتش: افتح **`Diagnose-Camera.bat`** وهو هيطبع تقرير كامل عن حالة كل كاميرا.

📖 **الدليل الكامل بالصور والجداول:** ملف `UserGuide-AR.pdf` جوه المشروع.

## Installation (English)

1. Download this project (**Code → Download ZIP**) and extract it anywhere.
2. Install **Python 3.11 or 3.12** from [python.org](https://www.python.org/downloads/) — tick **"Add python.exe to PATH"**.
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
- **Open ladder.** A plain camera open is not always enough, so every index is
  asked for **MJPG 1280x720**, then **YUY2 1280x720**, then the driver's own
  defaults, on DirectShow, then MediaFoundation, then the default backend. The
  first combination that delivers a live frame wins, and it is remembered for the
  next launch. A camera that only opens one specific way is no longer given up on.
- **Frame validation** — a camera that opens but sends black/empty frames is rejected.
- **Virtual cameras are skipped.** OBS, a phone-link app or a driver placeholder opens
  like a real camera but only ever sends one still image (usually a "This camera is
  not available" picture). Eidak compares several frames, sees that nothing moves,
  and moves on to the next camera instead of freezing on that picture.
- **Auto-reconnect** with backoff if the camera freezes or is unplugged mid-run; the app recovers alone when it comes back.
- **Low-light warning** on screen when the room is too dark for reliable tracking.
- **`Diagnose-Camera.bat`** — standalone report of every camera and driver, for troubleshooting.
- Settings (camera index, sensitivity, speeds…) live in `config.json` after the first run.

### Choosing a camera by hand | اختيار الكاميرا بإيدك

```bat
Eidak.exe --list-cameras          :: كل كاميرا على الجهاز: رقمها ودقتها ونوعها
Eidak.exe --camera 0              :: شغّل على كاميرا رقم 0
```

`--list-cameras` prints one line per camera index with its resolution and whether it
is usable, a still image (a virtual camera), or grayscale/IR. `--camera N` starts
Eidak on that camera **for that run only** — it is not written into `config.json`, so
the next launch goes back to automatic. Running from source, the same flags work as
`python hand_gesture_control.py --list-cameras` and `--camera N`.

أول مرة: شغّل `Eidak.exe --list-cameras` واقرا الأرقام، وبعدين شغّل بالرقم اللي عايزه.
`--camera` بيخص الشغلة دي بس، مش بيحفظ في `config.json`.

Emergency stop: slam the **real** mouse into any screen corner (PyAutoGUI fail-safe). The hand-driven cursor stays at least 12 px from the edges, so the app never triggers it by itself — and reaching a corner now **pauses** Eidak instead of closing it (open palm or **P** resumes).

Trouble at startup? Eidak shows the reason in a message box and writes it to `eidak.log` next to the exe (or `%LOCALAPPDATA%\Eidak` when its folder is read-only), so "it does not open" always comes with a reason.

## Requirements | المتطلبات

- Windows 10/11 (the code also runs on Linux/macOS, but `Install-And-Run.bat` is Windows-only and macOS needs Accessibility permission for PyAutoGUI) · Python 3.9–3.12 · any webcam
- `pip install -r requirements.txt` (done automatically by the .bat)
- Note: MediaPipe is pinned to `0.10.21` — the last release that still ships the hand API this app uses (`0.10.30` and later removed it, and `0.10.14` is no longer on PyPI).

## Privacy | الخصوصية

All processing happens on your device. The camera feed is never recorded,
uploaded or sent anywhere. No account, no internet needed after installation.

## Development

```bash
python test_gestures.py     # headless gesture-logic tests (no camera needed)
python hand_gesture_control.py --list-cameras
python hand_gesture_control.py --diagnose
python hand_gesture_control.py --mode media --camera 1 --sensitivity 1.6
```

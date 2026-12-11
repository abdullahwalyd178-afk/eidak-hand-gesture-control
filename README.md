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

**S** settings · **Q** quit · **M** switch mouse/video mode · **P** pause · **+ / −** relative sensitivity

## In-app settings | الإعدادات جوه البرنامج

Press **S** in the preview. You can change pointer mapping, frame inset, pointer and
swipe presets or their individual values, and the camera. The camera list starts with
Automatic and the active camera; click **Find cameras** to list other usable cameras
with their resolutions. **Save and apply** writes `config.json` and applies the settings
without restarting. If the new camera cannot open, Eidak tries to restore the previous
camera and does not save the changes. **Reset to defaults** resets this page's controls
when saved. Gestures do not run while the page is open. Settings set by a command-line
flag are locked for that run and the flag's value is not saved.

دوس **S** وإنت في شباك الكاميرا. هتقدر تختار وضع المؤشر وتظبط الحساسية والسحب
وتختار الكاميرا من غير ما تفتح `config.json`. دوس **Find cameras** عشان تشوف
الكاميرات المتاحة ودقتها، وبعدها **Save and apply** عشان تغييراتك تشتغل فورًا.
**Reset to defaults** بيرجع الإعدادات الأصلية بعد الحفظ.

## Pointer feel | إحساس المؤشر

The cursor response is adjustable, and the values it is using are printed at
startup and written to `eidak.log`, so a report like "too fast" can be turned
into a setting.

```bat
Eidak.exe --preset precise     :: slow and steady, for fine aiming (the default)
Eidak.exe --preset normal      :: middle ground
Eidak.exe --preset fast        :: long reach across the screen
Eidak.exe --smoothing 0.5      :: steadier cursor, a little more lag
Eidak.exe --deadzone 0.02      :: ignore more hand shake
```

**Mapping mode.** By default the pointer is *absolute*: the index tip's position
inside the camera frame is the cursor position, so the top of the frame is the
top of the screen and the bottom is the bottom, however fast the hand moved
(touchscreen style). `mapping_inset` shrinks the working rectangle away from the
frame edge, which is the control when it still moves too much: a bigger inset
means more hand travel per pixel of cursor travel. Sensitivity and the gains do
not apply in this mode; smoothing and the deadzone still do. Set
`"mapping_mode": "relative"` to go back to the older mapping, where sensitivity
and the presets shape how far the cursor travels.

| Key in `config.json` | What it does | Default |
|---|---|---|
| `mapping_mode` | `absolute` (hand position = cursor position) or `relative` | `absolute` |
| `mapping_inset` | shrink the working rectangle away from the frame edge (0 - 0.45) | `0.0` |
| `sensitivity` | how far the cursor travels per unit of hand movement | `1.0` |
| `smoothing` | 0–1, higher = steadier but laggier | `0.55` |
| `pointer_deadzone` | hand movement smaller than this moves nothing (~12 mm at arm's length) | `0.012` |
| `pointer_gain_center` | gain near the middle of the frame (fine control) | `0.85` |
| `pointer_gain_edge` | gain near the edges (fast travel) | `1.25` |
| `pointer_preset` | which preset these values came from: `precise`, `normal`, `fast`, `custom` | `precise` |

While the app is running, `+` and `-` in the preview window raise and lower
sensitivity live, and the new value is printed, so it can be found by feel and
then written into `config.json`.

Command-line flags apply to that run only. To keep a preset, set
`pointer_preset` in `config.json`; a value you tune by hand in the same file
still wins over the preset.

المؤشر بقى بيشتغل بطريقة "absolute" زي شاشة اللمس: مكان صباعك في الكاميرا هو
مكان المؤشر على الشاشة. لو لسه بيتحرك كتير زوّد `mapping_inset` في `config.json`
(مثلاً 0.15)، ولو عايز ترجع للطريقة القديمة حط `"mapping_mode": "relative"`.

الافتراضي دلوقتي هو `precise` يعني المؤشر بيتحرك أقل. لو لسه سريع عليك جرّب
`--sensitivity 0.8` أو اضغط `-` في نافذة البرنامج، ولو بقى بطيء استخدم
`Eidak.exe --preset fast` أو اضغط `+`. القيم اللي شغالة بتتطبع أول ما البرنامج يفتح وبتتكتب في
`eidak.log`، فتقدر تقول لي الرقم وأنا أظبطه.

## Recording your own gesture | سجّل حركتك بنفسك

You are not limited to the built-in poses. Open the settings window with `S` in
the preview, then use the **Recorded gestures** box:

1. Type a name (for example "Open YouTube").
2. Pick the action it should run from the list.
3. Press **Record 3 s** and hold the pose in front of the camera until the
   counter reaches zero. Keep the hand inside the frame the whole time; at least
   8 frames with a hand are needed.
4. **Rename** or **Delete** any recorded gesture with the buttons under the list.

A recorded gesture is matched on the shape of the hand only, so distance from the
camera, and where in the frame you hold it, do not matter. While a recorded pose
matches it wins over every built-in gesture and never moves the cursor, so it
cannot fight with pointing. Recording is saved immediately to
`custom_gestures.json` next to `config.json`, and survives a `--reset-config`.

Actions you can assign: left click, right click, double click, scroll up, scroll
down, play/pause, seek forward/back, volume up/down, fullscreen, mute, and pause
Eidak. All of them work in both mouse and video mode.

اختصار بالعربي: اضغط `S` في نافذة البرنامج، اكتب اسم للحركة، اختار الأمر بتاعها،
واضغط **Record 3 s** وثبّت إيدك قصاد الكاميرا 3 ثواني. تقدر تعيد التسمية أو تحذف
أي حركة من نفس النافذة، وكل حاجة بتتحفظ في ملف `custom_gestures.json`.

## Swipes and gesture feedback | السوايب وتفاعل الإيماءات

Video-mode swipes were the hardest thing to get right, so the thresholds are
adjustable and every decision is logged.

```bat
Eidak.exe --swipe-preset slow     :: a calm, small hand movement
Eidak.exe --swipe-preset normal   :: the default
Eidak.exe --swipe-preset fast     :: a quick flick only
```

| Key in `config.json` | What it does | Default |
|---|---|---|
| `swipe_min_travel` | how much of the frame the hand must cross | `0.18` |
| `swipe_window_sec` | how long it has to cross it | `0.40` |
| `swipe_axis_ratio` | how straight the swipe must be (other axis share) | `0.70` |
| `swipe_span_ratio` | share of the window observed before deciding | `0.60` |
| `pointer_min_index_reach` | how far the index must be out to count as a point | `1.45` |
| `pointer_confirm_frames` | frames the point pose must hold before the cursor moves | `3` |
| `gesture_lockout_sec` | silence after a gesture, so one pose cannot fire two | `0.25` |

The HUD shows `HAND: <pose>` next to the mode, so a gesture that does not fire
can be told apart from one that is not recognised at all, and `eidak.log` has a
line for every recognised gesture and every rejected swipe (travel, elapsed
time, reason).

اختصار بالعربي: لو السوايب مش بيتحرك بسهولة استخدم `Eidak.exe --swipe-preset slow`،
ولو بيتحرك بالغلط استخدم `--swipe-preset fast`. شوف كلمة `HAND:` في الشاشة عشان
تعرف البرنامج شايف إيدك إزاي، ولو حاجة مش شغالة ابعتلي آخر سطور من `eidak.log`.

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
- Settings are saved in `config.json`. Press **S** in the preview to edit them.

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

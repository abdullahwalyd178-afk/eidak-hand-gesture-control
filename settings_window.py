"""Eidak's optional desktop settings dialog. Tk is imported only when opened."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import custom_gestures as cg
from gestures import POINTER_PRESETS, SWIPE_PRESETS

POINTER_FIELDS = {
    "mapping_inset": "Frame inset",
    "sensitivity": "Relative sensitivity",
    "smoothing": "Smoothing",
    "pointer_deadzone": "Deadzone",
}
SWIPE_FIELDS = {
    "swipe_min_travel": "Minimum travel (frame fraction)",
    "swipe_window_sec": "Time window (seconds)",
    "swipe_axis_ratio": "Cross-axis limit (ratio)",
    "swipe_span_ratio": "Minimum window span (ratio)",
}
PRESETS = {"pointer_preset": POINTER_PRESETS, "swipe_preset": SWIPE_PRESETS}
EDITABLE_KEYS = (
    {"camera_index", "camera_strict", "mapping_mode", *POINTER_FIELDS, *SWIPE_FIELDS}
    | set(PRESETS)
    | {key for options in PRESETS.values() for values in options.values() for key in values}
)


def changed_settings(active, proposed, locked):
    """Return explicit edits only, never copy transient CLI values to disk."""
    return {key: val for key, val in proposed.items()
            if key in EDITABLE_KEYS and key not in locked and val != active[key]}


RECORD_SECONDS = 3.0


def show_settings(active, defaults, locked, ranges, current_camera, find_cameras, save,
                  should_quit, capture=None, custom_gestures=None, save_custom=None):
    """Run a modal dialog on the preview loop's thread. Return True on save.

    `capture` returns one frame's hand landmarks (or None) so a pose can be
    recorded here; `save_custom` persists the recorded gesture list.
    """
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk

    window = tk.Tk()
    window.title("Eidak | Settings")
    window.resizable(False, False)
    worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="camera-discovery")
    found = None
    stop_scan = Event()
    saved = False
    pending = dict(active)
    variables = {}
    camera_labels = {}
    camera_edited = False
    committed = False

    def var(key):
        if key not in variables:
            variables[key] = tk.StringVar(value=str(pending[key]))
        return variables[key]

    def chooser(parent, row, key, label, values, disabled=False):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 14), pady=4)
        box = ttk.Combobox(parent, textvariable=var(key), values=values, width=14,
                           state="disabled" if disabled else "readonly")
        box.grid(row=row, column=1, sticky="ew", pady=4)
        return box

    def numeric(parent, row, key, label):
        low, high = ranges[key]
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 14), pady=4)
        entry = ttk.Entry(parent, textvariable=var(key), width=8,
                          state="disabled" if key in locked else "normal")
        entry.grid(row=row, column=1, sticky="w", pady=4)
        ttk.Label(parent, text=f"{low:g} to {high:g}").grid(row=row, column=2, padx=(10, 0))

    def apply_preset(key):
        selection = var(key).get()
        for setting, value in PRESETS[key].get(selection, {}).items():
            if setting not in locked:
                pending[setting] = value
                if setting in variables:
                    variables[setting].set(str(value))

    def preset(parent, row, key):
        choices = PRESETS[key]
        affected = set(next(iter(choices.values()))) | {key}
        box = chooser(parent, row, key, "Preset", (*choices, "custom"), bool(affected & locked))
        box.bind("<<ComboboxSelected>>", lambda _: apply_preset(key))

    recorded = [dict(g) for g in (custom_gestures or [])]
    action_labels = {label: key for key, label in cg.ACTIONS.items()}

    outer = ttk.Frame(window, padding=18)
    outer.grid(sticky="nsew")
    ttk.Label(outer, text="Eidak settings", font=("TkDefaultFont", 16, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w")
    subtitle = "Gestures are paused here. Save applies your changes now."
    if EDITABLE_KEYS & locked:
        subtitle += "\nGreyed-out settings are locked by this run's command-line options."
    ttk.Label(outer, text=subtitle, justify="left").grid(row=1, column=0, columnspan=2,
                                                          sticky="w", pady=(4, 12))
    pointer = ttk.LabelFrame(outer, text="Pointer", padding=12)
    pointer.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
    swipe = ttk.LabelFrame(outer, text="Swipes", padding=12)
    swipe.grid(row=2, column=1, sticky="nsew", padx=(8, 0))
    chooser(pointer, 0, "mapping_mode", "Mapping", ("absolute", "relative"))
    preset(pointer, 1, "pointer_preset")
    preset(swipe, 0, "swipe_preset")
    for row, (key, label) in enumerate(POINTER_FIELDS.items(), start=2):
        numeric(pointer, row, key, label)
    for row, (key, label) in enumerate(SWIPE_FIELDS.items(), start=1):
        numeric(swipe, row, key, label)
    ttk.Label(pointer, text="Frame inset applies in absolute mapping.").grid(
        row=6, column=0, columnspan=3, sticky="w", pady=(6, 0))

    cameras = ttk.LabelFrame(outer, text="Camera", padding=12)
    cameras.grid(row=3, column=0, columnspan=2, sticky="ew", pady=14)
    camera_lock = bool({"camera_index", "camera_strict"} & locked)
    camera_box = chooser(cameras, 0, "camera_index", "Use", (), camera_lock)

    def refresh_choices(detected):
        previous = camera_labels.get(var("camera_index").get(), pending["camera_index"])
        camera_labels.clear()
        camera_labels["Automatic"] = -1
        indices = {index: (width, height) for index, width, height in detected}
        if current_camera is not None:
            index, width, height = current_camera
            indices[index] = (width, height)
        if previous >= 0 and previous not in indices:
            camera_labels[f"Camera {previous} (not detected)"] = previous
        for index, (width, height) in sorted(indices.items()):
            resolution = f"{width} x {height}" if width and height else "size unavailable"
            label = f"Camera {index}  |  {resolution}"
            if current_camera is not None and index == current_camera[0]:
                label += "  (active)"
            camera_labels[label] = index
        camera_box.configure(values=tuple(camera_labels), width=38)
        var("camera_index").set(next(label for label, index in camera_labels.items()
                                     if index == previous))

    def on_camera_edit(_):
        nonlocal camera_edited
        camera_edited = True

    camera_box.bind("<<ComboboxSelected>>", on_camera_edit)
    refresh_choices([])
    active_label = next((label for label in camera_labels if label.endswith("(active)")),
                        "No active camera")
    ttk.Label(cameras, text=active_label).grid(row=1, column=0, columnspan=3,
                                               sticky="w", pady=(4, 0))
    status = tk.StringVar(value="Find cameras to list other usable cameras and their resolutions.")
    ttk.Label(cameras, textvariable=status, wraplength=570).grid(
        row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def poll_scan():
        nonlocal found
        if not found.done():
            window.after(100, poll_scan)
            return
        try:
            detected = found.result()
            refresh_choices(detected)
            status.set("Choose a camera, or leave it on Automatic." if detected
                       else "No other usable cameras found. You can keep using the current camera.")
        except Exception as exc:
            status.set(f"Could not find cameras: {exc}")
        finally:
            found = None
            scan_button.state(["!disabled"])
            save_button.state(["!disabled"])

    def scan():
        nonlocal found
        if found is not None:
            return
        status.set("Looking for other cameras...")
        scan_button.state(["disabled"])
        save_button.state(["disabled"])
        found = worker.submit(find_cameras, stop_scan.is_set)
        window.after(100, poll_scan)

    scan_button = ttk.Button(cameras, text="Find cameras", command=scan)
    scan_button.grid(row=0, column=2, padx=(10, 0))

    def cancel():
        if not committed:
            stop_scan.set()
            recording["closed"] = True
            recording["until"] = 0.0
            window.destroy()

    def reset():
        nonlocal camera_edited
        for key in EDITABLE_KEYS - set(locked):
            pending[key] = defaults[key]
            if key in variables and key != "camera_index":
                var(key).set(str(defaults[key]))
        if not camera_lock:
            camera_edited = True
            var("camera_index").set("Automatic")
        status.set("Defaults loaded for these controls. Save to apply them.")

    def submit():
        nonlocal saved, committed
        recording["closed"] = True
        if found is not None or committed:
            return
        proposed = dict(pending)
        for key in (*POINTER_FIELDS, *SWIPE_FIELDS):
            if key in locked:
                continue
            low, high = ranges[key]
            try:
                value = float(var(key).get())
            except ValueError:
                value = float("nan")
            if not low <= value <= high:
                label = (POINTER_FIELDS | SWIPE_FIELDS)[key]
                messagebox.showerror("Check settings", f"{label} must be {low:g} to {high:g}.",
                                     parent=window)
                return
            proposed[key] = value
        for key in ("mapping_mode", *PRESETS):
            proposed[key] = var(key).get()
        for preset_key, presets in PRESETS.items():
            values = presets.get(proposed[preset_key], {})
            if preset_key not in locked and any(proposed[k] != v for k, v in values.items()):
                if any(proposed[k] != active[k] for k in values):
                    proposed[preset_key] = "custom"
        if camera_edited and not camera_lock:
            index = camera_labels[var("camera_index").get()]
            proposed.update(camera_index=index, camera_strict=index >= 0)
        edits = changed_settings(active, proposed, locked)
        committed = True
        status.set("Saving settings... Camera changes may take a moment.")
        window.update_idletasks()
        try:
            if edits:
                save(edits)
        except (OSError, ValueError) as exc:
            committed = False
            status.set("Settings were not saved.")
            messagebox.showerror("Could not save settings", str(exc), parent=window)
            return
        saved = bool(edits)
        window.destroy()

    def poll_quit():
        if should_quit():
            cancel()
        else:
            window.after(150, poll_quit)

    # ---- recorded gestures -------------------------------------------------
    recordings = ttk.LabelFrame(outer, text="Recorded gestures", padding=12)
    recordings.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 14))
    ttk.Label(recordings, text="Name").grid(row=0, column=0, sticky="w")
    name_var = tk.StringVar(value="")
    name_entry = ttk.Entry(recordings, textvariable=name_var, width=22)
    name_entry.grid(row=0, column=1, sticky="w", padx=(8, 14))
    ttk.Label(recordings, text="Action").grid(row=0, column=2, sticky="w")
    action_var = tk.StringVar(value=cg.ACTIONS["left_click"])
    action_box = ttk.Combobox(recordings, textvariable=action_var, width=26,
                              values=[label for label in action_labels], state="readonly")
    action_box.grid(row=0, column=3, sticky="w", padx=(8, 0))

    listbox = tk.Listbox(recordings, height=4, width=64, exportselection=False)
    listbox.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(10, 6))
    record_status = tk.StringVar(value=(
        "Hold a pose in front of the camera for 3 seconds, name it, pick an action, "
        "then press Record.") if capture is not None else
        "Recording needs the camera; it is unavailable in this run.")
    ttk.Label(recordings, textvariable=record_status, wraplength=570).grid(
        row=3, column=0, columnspan=4, sticky="w")

    def refresh_list(select=None):
        listbox.delete(0, "end")
        for item in recorded:
            listbox.insert("end", "%s  ->  %s" % (item["name"],
                                                 cg.ACTIONS.get(item["action"], item["action"])))
        if recorded and select is None:
            select = 0
        if select is not None and 0 <= select < len(recorded):
            listbox.selection_set(select)
        buttons_state()

    def buttons_state():
        has = bool(listbox.curselection())
        for button in (rename_button, delete_button):
            button.state(["!disabled"] if has else ["disabled"])

    def persist():
        if save_custom is None:
            return True
        try:
            save_custom([dict(item) for item in recorded])
        except OSError as exc:
            record_status.set("Could not save the recorded gesture: %s" % exc)
            return False
        return True

    recording = {"frames": [], "until": 0.0, "name": "", "action": "", "closed": False}

    def finish_recording():
        frames = recording["frames"]
        template = cg.template_from_frames(frames)
        record_button.state(["!disabled"])
        if template is None:
            record_status.set(
                "Only %d frames saw a hand. Keep the pose inside the frame for the "
                "whole 3 seconds and try again." % len(frames))
            return
        recorded.append({"name": cg.clean_name(
            recording["name"], [item["name"] for item in recorded]),
            "action": recording["action"], "template": template,
            "threshold": cg.DEFAULT_THRESHOLD})
        if persist():
            record_status.set("Recorded from %d frames. It works as soon as you save "
                              "or close this window." % len(frames))
        refresh_list(len(recorded) - 1)

    def poll_recording():
        if recording["closed"]:
            return
        landmarks = capture() if capture is not None else None
        if landmarks:
            recording["frames"].append(landmarks)
        left = max(0.0, recording["until"] - time.time())
        record_status.set("Recording... hold still. %.1f s left, %d frames with a hand."
                          % (left, len(recording["frames"])))
        if left > 0:
            window.after(60, poll_recording)
        else:
            finish_recording()

    def start_recording():
        if capture is None:
            return
        recording["frames"] = []
        recording["name"] = name_var.get().strip() or "Gesture %d" % (len(recorded) + 1)
        recording["action"] = action_labels[action_var.get()]
        recording["until"] = time.time() + RECORD_SECONDS
        record_button.state(["disabled"])
        poll_recording()

    def rename_selected():
        selection = listbox.curselection()
        if not selection:
            return
        index = selection[0]
        new_name = simpledialog.askstring("Rename gesture", "New name:",
                                          initialvalue=recorded[index]["name"],
                                          parent=window)
        if not new_name:
            return
        recorded[:] = cg.rename(recorded, index, new_name)
        if persist():
            record_status.set("Renamed to %s." % recorded[index]["name"])
        refresh_list(index)

    def delete_selected():
        selection = listbox.curselection()
        if not selection:
            return
        index = selection[0]
        gone = recorded[index]["name"]
        recorded[:] = cg.remove(recorded, index)
        if persist():
            record_status.set("Deleted %s." % gone)
        refresh_list()

    record_button = ttk.Button(recordings, text="Record 3 s", command=start_recording)
    record_button.grid(row=2, column=0, sticky="w", pady=(8, 6))
    rename_button = ttk.Button(recordings, text="Rename", command=rename_selected)
    rename_button.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 6))
    delete_button = ttk.Button(recordings, text="Delete", command=delete_selected)
    delete_button.grid(row=2, column=2, sticky="w", padx=(8, 0), pady=(8, 6))
    if capture is None:
        record_button.state(["disabled"])
    listbox.bind("<<ListboxSelect>>", lambda _: buttons_state())
    refresh_list()

    actions = ttk.Frame(outer)
    actions.grid(row=5, column=0, columnspan=2, sticky="ew")
    ttk.Button(actions, text="Reset to defaults", command=reset).pack(side="left")
    save_button = ttk.Button(actions, text="Save and apply", command=submit)
    save_button.pack(side="right")
    ttk.Button(actions, text="Cancel", command=cancel).pack(side="right", padx=8)
    window.bind("<Escape>", lambda _: cancel())
    window.protocol("WM_DELETE_WINDOW", cancel)
    window.after(150, poll_quit)
    # Float the dialog above the preview just long enough to make it visible.
    window.lift()
    window.attributes("-topmost", True)
    window.after(100, lambda: window.attributes("-topmost", False))
    window.after_idle(window.focus_set)
    try:
        window.mainloop()
    finally:
        stop_scan.set()
        worker.shutdown(wait=True, cancel_futures=True)
    return saved

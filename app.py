import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import math

try:
    import psutil
except ImportError:
    psutil = None

APP_DIR = Path.home() / "Documents" / "CA-TB21-Smart-Audio"
CONFIG_FILE = APP_DIR / "active.txt"
POLL_MS = 2500
STABLE_POLLS = 2

MOVIE_PROCESSES = {
    "vlc.exe", "mpc-hc.exe", "mpc-hc64.exe", "mpc-be.exe",
    "kodi.exe", "plex.exe", "jellyfinmediaplayer.exe", "potplayer.exe",
    "wmplayer.exe"
}
MUSIC_PROCESSES = {
    "spotify.exe", "musicbee.exe", "foobar2000.exe",
    "winamp.exe", "aimp.exe", "music.ui.exe"
}

PROFILES = {
    "Movie": {"bass": 2, "treble": 2, "dialogue": 5},
    "Music": {"bass": 5, "treble": 3, "dialogue": 0},
    "Custom": {"bass": 0, "treble": 0, "dialogue": 0},
}


def clamp(value, low=-6, high=9):
    return max(low, min(high, int(round(float(value)))))


def make_eq(bass, treble, dialogue):
    bass, treble, dialogue = map(clamp, (bass, treble, dialogue))
    bands = [
        (20, bass), (31.5, bass), (63, bass),
        (125, round(bass * 0.65)), (250, round(bass * 0.25)),
        (500, 0), (1000, round(dialogue * 0.35)),
        (2000, dialogue), (4000, round(dialogue * 0.45 + treble * 0.35)),
        (8000, treble), (12000, treble), (16000, round(treble * 0.65)),
    ]
    peak = max([0] + [gain for _, gain in bands])
    # Leave 1.5 dB of headroom above the largest positive EQ boost.
    preamp = -(peak + 1.5) if peak > 0 else -1.0
    line = "; ".join(f"{freq:g} {gain:g}" for freq, gain in bands)
    return f"Preamp: {preamp:.1f} dB\nGraphicEQ: {line}\n"


class AudioManager:
    def __init__(self, root):
        self.root = root
        self.root.title("CA TB21 Smart Audio")
        self.root.geometry("760x650")
        self.root.minsize(680, 600)
        self.root.configure(bg="#101827")
        self.mode = tk.StringVar(value="Manual")
        self.status = tk.StringVar(value="Ready • configure Equalizer APO for the CA TB21 output")
        self.active_profile = tk.StringVar(value="Movie")
        self.detected_text = tk.StringVar(value="Auto detection: idle")
        self.values = {
            "bass": tk.IntVar(value=PROFILES["Movie"]["bass"]),
            "treble": tk.IntVar(value=PROFILES["Movie"]["treble"]),
            "dialogue": tk.IntVar(value=PROFILES["Movie"]["dialogue"]),
        }
        self.pending_profile = None
        self.pending_count = 0
        self._write_job = None
        self._closing = False
        self.build_ui()
        self.apply_profile("Movie", announce=False)
        self.root.after(POLL_MS, self.auto_check)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#101827")
        style.configure("TLabel", background="#101827", foreground="#edf2f7",
                        font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        style.configure("Sub.TLabel", foreground="#9aa8ba")
        style.configure("Section.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=10)
        style.configure("TScale", background="#101827", troughcolor="#344256")
        style.configure("TRadiobutton", background="#101827", foreground="#edf2f7")
        style.map("TRadiobutton", background=[("active", "#101827")])

        outer = ttk.Frame(self.root, padding=26)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="CA TB21 SMART AUDIO", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Bluetooth amplifier control • Windows equalizer profiles",
                  style="Sub.TLabel").pack(anchor="w", pady=(4, 22))

        profile_box = ttk.Frame(outer)
        profile_box.pack(fill="x", pady=(0, 18))
        for name in ("Movie", "Music", "Custom"):
            ttk.Button(profile_box, text=name,
                       command=lambda n=name: self.apply_profile(n)).pack(
                           side="left", expand=True, fill="x", padx=(0, 8))

        mode_box = ttk.Frame(outer)
        mode_box.pack(fill="x", pady=(0, 20))
        ttk.Label(mode_box, text="PROFILE SWITCHING", style="Section.TLabel").pack(side="left")
        ttk.Radiobutton(mode_box, text="Manual", variable=self.mode, value="Manual",
                        command=self.mode_changed).pack(side="left", padx=(22, 10))
        ttk.Radiobutton(mode_box, text="Auto by app", variable=self.mode, value="Auto",
                        command=self.mode_changed).pack(side="left")

        ttk.Label(outer, text="SOUND ADJUSTMENTS", style="Section.TLabel").pack(
            anchor="w", pady=(0, 12))
        self.add_slider(outer, "Bass", "bass", "Low-frequency impact")
        self.add_slider(outer, "Treble", "treble", "High-frequency detail")
        self.add_slider(outer, "Dialogue clarity", "dialogue", "Voice presence for movies")

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(14, 18))
        ttk.Button(actions, text="Apply custom settings",
                   command=lambda: self.apply_profile("Custom")).pack(
                       side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(actions, text="Reset profile",
                   command=self.reset_profile).pack(side="left", fill="x", expand=True)

        ttk.Separator(outer).pack(fill="x", pady=8)
        ttk.Label(outer, textvariable=self.status, wraplength=680).pack(
            anchor="w", pady=(8, 4))
        ttk.Label(outer, textvariable=self.detected_text, style="Sub.TLabel",
                  wraplength=680).pack(anchor="w", pady=4)
        ttk.Label(outer, text=f"Equalizer APO config: {CONFIG_FILE}",
                  style="Sub.TLabel", wraplength=680).pack(anchor="w", pady=(8, 0))
        ttk.Label(outer, text="Changes are written automatically. Auto mode detects supported "
                  "player apps; browser playback must be selected manually.",
                  style="Sub.TLabel", wraplength=680).pack(anchor="w", pady=(12, 0))

    def add_slider(self, parent, label, key, description):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=8)
        left = ttk.Frame(row)
        left.pack(side="left", fill="y")
        ttk.Label(left, text=label, width=20).pack(anchor="w")
        ttk.Label(left, text=description, style="Sub.TLabel").pack(anchor="w")
        scale = ttk.Scale(row, from_=-6, to=9, orient="horizontal",
                          command=lambda value, k=key: self.slider_changed(k, value))
        scale.set(self.values[key].get())
        scale.pack(side="left", fill="x", expand=True, padx=12)
        ttk.Label(row, textvariable=self.values[key], width=4,
                  font=("Segoe UI", 11, "bold")).pack(side="right")

    def slider_changed(self, key, value):
        self.values[key].set(clamp(value))
        self.active_profile.set("Custom")
        self.schedule_write()

    def schedule_write(self):
        if self._write_job:
            self.root.after_cancel(self._write_job)
        self._write_job = self.root.after(180, self.write_config)

    def apply_profile(self, name, announce=True):
        for key, value in PROFILES[name].items():
            self.values[key].set(value)
        self.active_profile.set(name)
        self.write_config()
        if announce:
            self.status.set(f"{name} profile applied • EQ file updated")

    def reset_profile(self):
        name = self.active_profile.get()
        if name not in PROFILES:
            name = "Movie"
        self.apply_profile(name)
        
    def write_config(self):
        self._write_job = None
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            content = (
                "# CA TB21 Smart Audio Manager - generated file\n"
                "# Preamp includes automatic headroom to reduce digital clipping.\n"
                + make_eq(self.values["bass"].get(),
                          self.values["treble"].get(),
                          self.values["dialogue"].get())
            )
            temp_file = CONFIG_FILE.with_suffix(".tmp")
            temp_file.write_text(content, encoding="utf-8")
            temp_file.replace(CONFIG_FILE)
            self.status.set(f"{self.active_profile.get()} profile active • configuration saved")
        except OSError as exc:
            self.status.set(f"Could not write EQ file: {exc}")

    def detect_profile(self):
        if psutil is None:
            return None, "Install psutil to enable app detection"
        found = set()
        try:
            for proc in psutil.process_iter(["name"]):
                name = (proc.info.get("name") or "").lower()
                if name:
                    found.add(name)
        except (psutil.Error, OSError):
            pass
        if found & MOVIE_PROCESSES:
            return "Movie", "Movie player detected"
        if found & MUSIC_PROCESSES:
            return "Music", "Music player detected"
        return None, "No supported media player detected"

    def mode_changed(self):
        self.pending_profile = None
        self.pending_count = 0
        self.detected_text.set("Auto detection enabled" if self.mode.get() == "Auto"
                               else "Auto detection paused")

    def auto_check(self):
        if self._closing:
            return
        if self.mode.get() == "Auto":
            detected, detail = self.detect_profile()
            self.detected_text.set(f"Auto detection: {detail}")
            if detected == self.pending_profile:
                self.pending_count += 1
            else:
                self.pending_profile = detected
                self.pending_count = 1
            if detected and self.pending_count >= STABLE_POLLS:
                if detected != self.active_profile.get():
                    self.apply_profile(detected)
                    self.status.set(f"Automatically switched to {detected}")
        self.root.after(POLL_MS, self.auto_check)

    def close(self):
        self._closing = True
        if self._write_job:
            self.root.after_cancel(self._write_job)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = AudioManager(root)
    root.mainloop()

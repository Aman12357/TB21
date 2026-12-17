import os
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None

APP_DIR = Path.home() / "Documents" / "CA-TB21-Smart-Audio"
CONFIG_FILE = APP_DIR / "active.txt"
POLL_MS = 3000

# Process names are intentionally conservative. Browser playback cannot be
# reliably classified because the browser process is shared by many tabs.
MOVIE_PROCESSES = {
    "vlc.exe", "mpc-hc.exe", "mpc-hc64.exe", "mpc-be.exe",
    "kodi.exe", "plex.exe", "jellyfinmediaplayer.exe", "potplayer.exe"
}
MUSIC_PROCESSES = {
    "spotify.exe", "musicbee.exe", "foobar2000.exe",
    "winamp.exe", "aimp.exe", " Music.UI.exe".strip().lower()
}

PROFILES = {
    "Movie": {"bass": 2, "treble": 2, "dialogue": 4},
    "Music": {"bass": 6, "treble": 3, "dialogue": 0},
    "Custom": {"bass": 0, "treble": 0, "dialogue": 0},
}


def clamp(value, low=-12, high=12):
    return max(low, min(high, int(value)))


def graphic_eq(bass, treble, dialogue):
    """Return a conservative 10-band GraphicEQ curve in dB."""
    bass = clamp(bass)
    treble = clamp(treble)
    dialogue = clamp(dialogue)
    # Low shelf-like bass lift, a modest presence lift, and treble lift.
    bands = [
        (20, bass), (31.5, bass), (63, bass),
        (125, round(bass * 0.65)), (250, round(bass * 0.25)),
        (500, 0), (1000, dialogue * 0.35),
        (2000, dialogue), (4000, round(dialogue * 0.45 + treble * 0.35)),
        (8000, treble), (12000, treble), (16000, round(treble * 0.65))
    ]
    return "GraphicEQ: " + "; ".join(f"{freq} {gain}" for freq, gain in bands)


class AudioManager:
    def __init__(self, root):
        self.root = root
        self.root.title("CA TB21 Smart Audio")
        self.root.geometry("600x570")
        self.root.minsize(560, 530)
        self.root.configure(bg="#111827")
        self.mode = tk.StringVar(value="Manual")
        self.status = tk.StringVar(value="Ready. Set up Equalizer APO first.")
        self.active_profile = tk.StringVar(value="Movie")
        self.values = {
            "bass": tk.IntVar(value=2),
            "treble": tk.IntVar(value=2),
            "dialogue": tk.IntVar(value=4),
        }
        self.build_ui()
        self.apply_profile("Movie")
        self.root.after(POLL_MS, self.auto_check)

    def build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#111827")
        style.configure("TLabel", background="#111827", foreground="#f9fafb",
                        font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"))
        style.configure("Sub.TLabel", foreground="#9ca3af")
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=9)
        style.configure("TScale", background="#111827", troughcolor="#374151")

        outer = ttk.Frame(self.root, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="CA TB21 SMART AUDIO", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Bluetooth amplifier • Windows sound profiles",
                  style="Sub.TLabel").pack(anchor="w", pady=(3, 18))

        cards = ttk.Frame(outer)
        cards.pack(fill="x", pady=(0, 15))
        for name in ("Movie", "Music", "Custom"):
            ttk.Button(cards, text=name, command=lambda n=name: self.apply_profile(n)).pack(
                side="left", expand=True, fill="x", padx=4)

        mode_row = ttk.Frame(outer)
        mode_row.pack(fill="x", pady=(0, 14))
        ttk.Label(mode_row, text="Switching:").pack(side="left")
        ttk.Radiobutton(mode_row, text="Manual", variable=self.mode, value="Manual").pack(
            side="left", padx=10)
        ttk.Radiobutton(mode_row, text="Auto by app", variable=self.mode, value="Auto").pack(
            side="left")

        ttk.Label(outer, text="EQUALIZER", font=("Segoe UI", 12, "bold")).pack(
            anchor="w", pady=(4, 10))
        self.add_slider(outer, "Bass", "bass")
        self.add_slider(outer, "Treble", "treble")
        self.add_slider(outer, "Dialogue clarity", "dialogue")

        ttk.Button(outer, text="Apply custom settings",
                   command=lambda: self.apply_profile("Custom")).pack(fill="x", pady=12)

        ttk.Separator(outer).pack(fill="x", pady=10)
        ttk.Label(outer, textvariable=self.status, wraplength=540).pack(anchor="w")
        ttk.Label(outer, text=f"Config output: {CONFIG_FILE}",
                  style="Sub.TLabel", wraplength=540).pack(anchor="w", pady=(8, 0))
        ttk.Label(outer, text="Tip: Auto mode works best with dedicated media-player apps. "
                  "For browser playback, choose Movie or Music manually.",
                  style="Sub.TLabel", wraplength=540).pack(anchor="w", pady=(12, 0))

    def add_slider(self, parent, label, key):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, width=20).pack(side="left")
        scale = ttk.Scale(row, from_=-6, to=9, orient="horizontal",
                          command=lambda v, k=key: self.values[k].set(round(float(v))))
        scale.set(self.values[key].get())
        scale.pack(side="left", fill="x", expand=True, padx=8)
        value_label = ttk.Label(row, textvariable=self.values[key], width=4)
        value_label.pack(side="right")

    def apply_profile(self, name):
        if name in PROFILES:
            for key, value in PROFILES[name].items():
                self.values[key].set(value)
        self.active_profile.set(name)
        self.write_config()
        if name != "Custom":
            self.status.set(f"{name} profile generated. Equalizer APO must be configured "
                            "for the CA TB21 Bluetooth output.")
        else:
            self.status.set("Custom EQ applied to the Equalizer APO configuration.")

    def write_config(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        bass = self.values["bass"].get()
        treble = self.values["treble"].get()
        dialogue = self.values["dialogue"].get()
        content = (
            "# Generated by CA TB21 Smart Audio Manager\n"
            "# Keep boosts moderate to avoid distortion and clipping.\n"
            "Preamp: -3 dB\n"
            + graphic_eq(bass, treble, dialogue)
            + "\n"
        )
        CONFIG_FILE.write_text(content, encoding="utf-8")

    def detect_profile(self):
        if psutil is None:
            return None
        found = set()
        try:
            for proc in psutil.process_iter(["name"]):
                name = (proc.info.get("name") or "").lower()
                if name:
                    found.add(name)
        except (psutil.Error, OSError):
            return None
        if found & MOVIE_PROCESSES:
            return "Movie"
        if found & MUSIC_PROCESSES:
            return "Music"
        return None

    def auto_check(self):
        if self.mode.get() == "Auto":
            detected = self.detect_profile()
            if detected and detected != self.active_profile.get():
                self.apply_profile(detected)
                self.status.set(f"Auto detected a media app: switched to {detected}.")
            elif psutil is None:
                self.status.set("Install dependencies with: py -m pip install -r requirements.txt")
        self.root.after(POLL_MS, self.auto_check)


if __name__ == "__main__":
    root = tk.Tk()
    app = AudioManager(root)
    root.mainloop()

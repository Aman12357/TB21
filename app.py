from pathlib import Path
import tkinter.messagebox as messagebox

try:
    import customtkinter as ctk
except ImportError:
    raise SystemExit("Missing UI package. Run: py -m pip install -r requirements.txt")

try:
    import psutil
except ImportError:
    psutil = None

APP_DIR = Path.home() / "Documents" / "CA-TB21-Smart-Audio"
CONFIG_FILE = APP_DIR / "active.txt"
POLL_MS = 2500
STABLE_POLLS = 2

MOVIE_APPS = {"vlc.exe", "mpc-hc.exe", "mpc-hc64.exe", "mpc-be.exe",
              "kodi.exe", "plex.exe", "jellyfinmediaplayer.exe", "potplayer.exe",
              "wmplayer.exe"}
MUSIC_APPS = {"spotify.exe", "musicbee.exe", "foobar2000.exe",
              "winamp.exe", "aimp.exe", "music.ui.exe"}

FREQUENCIES = ["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"]
PROFILE_VALUES = {
    "Movie": [1, 1, 0, -1, 0, 2, 4, 3, 2, 1],
    "Music": [5, 5, 4, 2, 0, 0, 1, 2, 3, 2],
    "Gaming": [2, 3, 1, 0, -1, 2, 4, 4, 2, 1],
    "Custom": [0] * 10,
}

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class TB21App(ctk.CTk):
    BG = "#090F1B"
    PANEL = "#111B2B"
    PANEL2 = "#172438"
    BORDER = "#25364D"
    TEXT = "#F2F6FC"
    MUTED = "#91A2B9"
    ACCENT = "#38A8FF"
    GREEN = "#38D6A3"

    def __init__(self):
        super().__init__()
        self.title("CA TB21 | Smart Audio")
        self.geometry("1180x760")
        self.minsize(1000, 680)
        self.configure(fg_color=self.BG)
        self.profile = "Movie"
        self.mode = ctk.StringVar(value="Manual")
        self.values = list(PROFILE_VALUES["Movie"])
        self.bass = ctk.IntVar(value=2)
        self.treble = ctk.IntVar(value=2)
        self.dialogue = ctk.IntVar(value=4)
        self.slider_widgets = []
        self.pending = None
        self.pending_count = 0
        self.status = ctk.StringVar(value="Ready • waiting for Equalizer APO")
        self.device_status = ctk.StringVar(value="Bluetooth output is managed by Windows")
        self._closing = False
        self._write_job = None
        self._build()
        self.apply_profile("Movie", notify=False)
        self.after(POLL_MS, self.auto_check)
        self.protocol("WM_DELETE_WINDOW", self.close)

    def panel(self, parent, **kwargs):
        return ctk.CTkFrame(parent, fg_color=self.PANEL, corner_radius=16,
                            border_width=1, border_color=self.BORDER, **kwargs)

    def label(self, parent, text, size=13, color=None, weight="normal", **kwargs):
        return ctk.CTkLabel(parent, text=text, font=("Segoe UI", size, weight),
                            text_color=color or self.TEXT, **kwargs)

    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        side = ctk.CTkFrame(self, width=225, corner_radius=0, fg_color="#0D1625")
        side.grid(row=0, column=0, sticky="nsew")
        side.grid_propagate(False)
        self.label(side, "CA", 30, self.ACCENT, "bold").pack(anchor="w", padx=25, pady=(28, 0))
        self.label(side, "TB21  /  SMART AUDIO", 11, self.MUTED, "bold").pack(anchor="w", padx=25, pady=(0, 28))
        self.label(side, "WORKSPACE", 10, self.MUTED, "bold").pack(anchor="w", padx=20, pady=(0, 10))
        for name, icon in [("Sound Studio", "◈"), ("Equalizer", "▥"), ("Profiles", "◉"), ("Device", "⌁")]:
            active = name == "Sound Studio"
            ctk.CTkButton(side, text=f"{icon}    {name}", anchor="w", height=42,
                          fg_color=self.PANEL2 if active else "transparent",
                          hover_color=self.PANEL2, text_color=self.TEXT if active else self.MUTED,
                          corner_radius=10, command=lambda n=name: self.nav_notice(n)
                          ).pack(fill="x", padx=13, pady=3)
        spacer = ctk.CTkFrame(side, fg_color="transparent")
        spacer.pack(fill="both", expand=True)
        device = self.panel(side)
        device.pack(fill="x", padx=14, pady=16)
        self.label(device, "OUTPUT DEVICE", 10, self.MUTED, "bold").pack(anchor="w", padx=13, pady=(13, 5))
        self.label(device, "CA TB21", 15, self.TEXT, "bold").pack(anchor="w", padx=13)
        self.label(device, "Bluetooth • Windows", 11, self.MUTED).pack(anchor="w", padx=13, pady=(2, 13))
        self.label(side, "SMART AUDIO  •  v2.0", 10, self.MUTED).pack(anchor="w", padx=20, pady=(0, 18))

        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=28, pady=24)
        main.grid_columnconfigure((0, 1), weight=1)
        main.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(main, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 22))
        top.grid_columnconfigure(0, weight=1)
        self.label(top, "Sound Studio", 27, self.TEXT, "bold").grid(row=0, column=0, sticky="w")
        self.label(top, "Tune your CA TB21 listening experience", 12, self.MUTED).grid(row=1, column=0, sticky="w", pady=(4, 0))
        ctk.CTkButton(top, text="Apply settings", width=140, height=40,
                      fg_color=self.ACCENT, hover_color="#1688DA",
                      command=self.write_config).grid(row=0, column=1, rowspan=2, sticky="e")

        hero = self.panel(main)
        hero.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 18))
        hero.grid_columnconfigure(0, weight=1)
        left = ctk.CTkFrame(hero, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w", padx=22, pady=20)
        self.label(left, "CURRENT SOUND PROFILE", 10, self.MUTED, "bold").pack(anchor="w")
        self.profile_title = self.label(left, "Movie", 23, self.TEXT, "bold")
        self.profile_title.pack(anchor="w", pady=(3, 3))
        self.label(left, "Balanced cinematic sound with clearer voices", 12, self.MUTED).pack(anchor="w")
        right = ctk.CTkFrame(hero, fg_color="transparent")
        right.grid(row=0, column=1, sticky="e", padx=22, pady=20)
        self.label(right, "SWITCHING MODE", 10, self.MUTED, "bold").pack(anchor="e")
        ctk.CTkSegmentedButton(right, values=["Manual", "Auto"], variable=self.mode,
                               selected_color=self.ACCENT, selected_hover_color="#1688DA",
                               command=lambda _: self.mode_changed()).pack(anchor="e", pady=(8, 0))

        profiles = self.panel(main)
        profiles.grid(row=2, column=0, sticky="nsew", padx=(0, 9), pady=(0, 16))
        self.label(profiles, "Listening profiles", 16, self.TEXT, "bold").pack(anchor="w", padx=18, pady=(17, 3))
        self.label(profiles, "Choose a tuning preset", 11, self.MUTED).pack(anchor="w", padx=18, pady=(0, 14))
        for name, desc in [("Movie", "Dialogue and cinematic depth"), ("Music", "Fuller low end and detail"),
                           ("Gaming", "Presence and positional cues"), ("Custom", "Your personal tuning")]:
            row = ctk.CTkFrame(profiles, fg_color=self.PANEL2, corner_radius=11)
            row.pack(fill="x", padx=14, pady=5)
            ctk.CTkButton(row, text=name, width=100, anchor="w", fg_color="transparent",
                          hover_color="#263A55", text_color=self.TEXT,
                          command=lambda n=name: self.apply_profile(n)).pack(side="left", padx=5, pady=5)
            self.label(row, desc, 11, self.MUTED).pack(side="left", padx=3)

        eq = self.panel(main)
        eq.grid(row=2, column=1, sticky="nsew", padx=(9, 0), pady=(0, 16))
        self.label(eq, "10-band equalizer", 16, self.TEXT, "bold").pack(anchor="w", padx=18, pady=(17, 3))
        self.label(eq, "Fine tune each frequency band", 11, self.MUTED).pack(anchor="w", padx=18, pady=(0, 14))
        bands = ctk.CTkFrame(eq, fg_color="transparent")
        bands.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        for i, freq in enumerate(FREQUENCIES):
            col = ctk.CTkFrame(bands, fg_color="transparent")
            col.grid(row=0, column=i, sticky="nsew", padx=3)
            bands.grid_columnconfigure(i, weight=1)
            val = ctk.CTkLabel(col, text=f"{self.values[i]} dB", font=("Segoe UI", 10, "bold"),
                               text_color=self.ACCENT)
            val.pack(pady=(5, 6))
            slider = ctk.CTkSlider(col, from_=-12, to=12, number_of_steps=24,
                                   orientation="vertical", height=170,
                                   width=18, command=lambda v, idx=i, label=val: self.band_changed(idx, v, label))
            slider.set(self.values[i])
            slider.pack(pady=4)
            self.slider_widgets.append(slider)
            self.label(col, freq, 10, self.MUTED, "bold").pack(pady=(5, 0))

        bottom = ctk.CTkFrame(main, fg_color="transparent")
        bottom.grid(row=3, column=0, columnspan=2, sticky="ew")
        bottom.grid_columnconfigure((0, 1), weight=1)
        controls = self.panel(bottom)
        controls.grid(row=0, column=0, sticky="ew", padx=(0, 9))
        self.label(controls, "Enhancements", 15, self.TEXT, "bold").pack(anchor="w", padx=17, pady=(14, 10))
        self.add_control(controls, "Bass boost", self.bass, -6, 9)
        self.add_control(controls, "Treble", self.treble, -6, 9)
        self.add_control(controls, "Dialogue clarity", self.dialogue, 0, 9)
        info = self.panel(bottom)
        info.grid(row=0, column=1, sticky="nsew", padx=(9, 0))
        self.label(info, "SYSTEM STATUS", 10, self.MUTED, "bold").pack(anchor="w", padx=17, pady=(15, 7))
        self.label(info, "●  Equalizer configuration", 12, self.GREEN, "bold").pack(anchor="w", padx=17)
        self.status_label = self.label(info, self.status.get(), 11, self.MUTED, wraplength=330, justify="left")
        self.status_label.pack(anchor="w", padx=17, pady=(6, 4))
        self.label(info, "Bluetooth audio remains connected by Windows.", 11, self.MUTED,
                   wraplength=330, justify="left").pack(anchor="w", padx=17, pady=(0, 13))

    def add_control(self, parent, title, variable, low, high):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=17, pady=5)
        self.label(row, title, 11, self.TEXT).pack(side="left")
        value = self.label(row, str(variable.get()), 11, self.ACCENT, "bold")
        value.pack(side="right")
        ctk.CTkSlider(parent, from_=low, to=high, number_of_steps=high-low,
                      command=lambda v, var=variable, lbl=value: self.enhancement_changed(var, lbl, v)
                      ).pack(fill="x", padx=17, pady=(0, 6))

    def enhancement_changed(self, variable, label, value):
        variable.set(round(value))
        label.configure(text=str(round(value)))
        self.profile = "Custom"
        self.profile_title.configure(text="Custom")
        self.schedule_write()

    def band_changed(self, index, value, label):
        self.values[index] = round(value)
        label.configure(text=f"{self.values[index]} dB")
        self.profile = "Custom"
        self.profile_title.configure(text="Custom")
        self.schedule_write()

    def apply_profile(self, name, notify=True):
        self.profile = name
        self.values = PROFILE_VALUES[name][:]
        for slider, value in zip(self.slider_widgets, self.values):
            slider.set(value)
        self.profile_title.configure(text=name)
        if name == "Movie":
            self.bass.set(2); self.treble.set(2); self.dialogue.set(5)
        elif name == "Music":
            self.bass.set(6); self.treble.set(3); self.dialogue.set(0)
        elif name == "Gaming":
            self.bass.set(2); self.treble.set(3); self.dialogue.set(2)
        else:
            self.bass.set(0); self.treble.set(0); self.dialogue.set(0)
        self.write_config()
        if notify:
            self.status.set(f"{name} profile written to Equalizer APO config")
            self.status_label.configure(text=self.status.get())

    def nav_notice(self, section):
        if section == "Equalizer":
            messagebox.showinfo("Equalizer", "Use the 10-band equalizer in the Sound Studio panel.")
        elif section == "Profiles":
            messagebox.showinfo("Profiles", "Choose Movie, Music, Gaming or Custom in Listening profiles.")
        else:
            messagebox.showinfo("Device", "Pair CA TB21 in Windows Bluetooth settings and select it as the output device.")

    def schedule_write(self):
        if self._write_job:
            self.after_cancel(self._write_job)
        self._write_job = self.after(250, self.write_config)

    def write_config(self):
        self._write_job = None
        # Combine EQ bands and enhancement controls; retain headroom for positive boosts.
        gains = self.values[:]
        gains[0] += self.bass.get()
        gains[1] += self.bass.get()
        gains[8] += self.treble.get()
        gains[9] += self.treble.get()
        gains[5] += round(self.dialogue.get() * 0.25)
        gains[6] += round(self.dialogue.get() * 0.5)
        gains[7] += self.dialogue.get()
        gains = [max(-18, min(12, g)) for g in gains]
        peak = max([0] + gains)
        preamp = -(peak + 1.5) if peak > 0 else -1.0
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            text = ("# CA TB21 Smart Audio - generated by the desktop app\n"
                    "# Automatic preamp headroom helps reduce digital clipping.\n"
                    f"Preamp: {preamp:.1f} dB\n"
                    "GraphicEQ: " + "; ".join(f"{f} {g}" for f, g in zip(
                        [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000], gains)) + "\n")
            temp = CONFIG_FILE.with_suffix(".tmp")
            temp.write_text(text, encoding="utf-8")
            temp.replace(CONFIG_FILE)
            self.status.set(f"{self.profile} profile • EQ configuration updated")
        except OSError as exc:
            self.status.set(f"Could not write EQ file: {exc}")
        if hasattr(self, "status_label"):
            self.status_label.configure(text=self.status.get())

    def detect(self):
        if psutil is None:
            return None
        try:
            names = {(p.info.get("name") or "").lower()
                     for p in psutil.process_iter(["name"])}
        except (psutil.Error, OSError):
            return None
        if names & MOVIE_APPS:
            return "Movie"
        if names & MUSIC_APPS:
            return "Music"
        return None

    def mode_changed(self):
        self.pending = None
        self.pending_count = 0
        self.status.set("Auto profile detection enabled" if self.mode.get() == "Auto"
                        else "Manual profile selection enabled")
        self.status_label.configure(text=self.status.get())

    def auto_check(self):
        if self._closing:
            return
        if self.mode.get() == "Auto":
            found = self.detect()
            if found == self.pending:
                self.pending_count += 1
            else:
                self.pending, self.pending_count = found, 1
            if found and self.pending_count >= STABLE_POLLS and found != self.profile:
                self.apply_profile(found)
        self.after(POLL_MS, self.auto_check)

    def close(self):
        self._closing = True
        if self._write_job:
            self.after_cancel(self._write_job)
        self.destroy()


if __name__ == "__main__":
    app = TB21App()
    app.mainloop()

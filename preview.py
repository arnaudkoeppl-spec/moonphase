"""
preview.py
Desktop simulator — run in VS Code terminal to preview the moon rendering.
No Pi / no hardware needed.

Usage:
    pip install pillow ephem
    python3 preview.py

Controls:
    Phase slider     — scrub through the full lunar cycle
    Brightness slider — test dimming
    Buttons          — jump to named phases
    S key            — save current frame as PNG
    G key            — export 8-phase grid PNG
    Q / Escape       — quit
"""

import sys
import math
import datetime
import tkinter as tk
from tkinter import ttk

try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    sys.exit("Please run:  pip install pillow ephem")

try:
    import ephem  # noqa – imported inside moon_renderer
except ImportError:
    sys.exit("Please run:  pip install ephem")

from moon_renderer import render_moon, SIZE, MOON_LIT, MOON_DARK

SCALE     = 6          # each LED pixel → NxN screen pixels
GAP       = 1          # gap between LED pixels (set to 0 for solid)
WIN_SIZE  = SIZE * (SCALE + GAP)

# Named phase offsets in days from new moon (29.53-day cycle)
PHASE_PRESETS = [
    ("New Moon",        0.0),
    ("Waxing Crescent", 3.7),
    ("First Quarter",   7.4),
    ("Waxing Gibbous", 11.1),
    ("Full Moon",      14.75),
    ("Waning Gibbous", 18.5),
    ("Last Quarter",   22.1),
    ("Waning Crescent",26.0),
]


# ── Fake phase data from a day offset ─────────────────────────────────────

def phase_data_for_day(day_offset: float) -> dict:
    """
    Compute moon phase for (now + day_offset days).
    day_offset = 0 → today, 14.75 → ~full moon, etc.
    """
    import ephem
    when = datetime.datetime.utcnow() + datetime.timedelta(days=day_offset)
    moon = ephem.Moon()
    moon.compute(ephem.Date(when))
    illumination = moon.phase / 100.0
    phase_angle  = float(moon.phase_angle)

    import ephem as _e
    new_moon_date = _e.previous_new_moon(_e.Date(when))
    age_days = float(_e.Date(when) - new_moon_date)

    from moon_renderer import _phase_name
    return {
        "illumination": illumination,
        "phase_angle":  phase_angle,
        "phase_name":   _phase_name(illumination, phase_angle),
        "age_days":     age_days,
    }


# ── PIL rendering ──────────────────────────────────────────────────────────

def pixels_to_pil(pixels, scale=SCALE, gap=GAP) -> Image.Image:
    cell = scale + gap
    img  = Image.new("RGB", (SIZE * cell, SIZE * cell), (6, 6, 12))
    draw = ImageDraw.Draw(img)
    for y, row in enumerate(pixels):
        for x, (r, g, b) in enumerate(row):
            x0 = x * cell
            y0 = y * cell
            draw.rectangle([x0, y0, x0 + scale - 1, y0 + scale - 1], fill=(r, g, b))
    return img


def make_grid_image() -> Image.Image:
    """8 phases arranged in a 4×2 grid."""
    cell  = SIZE * (SCALE + GAP)
    cols, rows = 4, 2
    grid  = Image.new("RGB", (cols * cell + (cols-1)*8,
                               rows * cell + (rows-1)*8 + 40), (6, 6, 12))
    base_day = 0.0
    cycle    = 29.53

    for i, (name, _) in enumerate(PHASE_PRESETS):
        day_off = i * (cycle / 8)
        pd      = phase_data_for_day(day_off)
        px      = render_moon(pd, brightness=1.0)
        tile    = pixels_to_pil(px, scale=SCALE, gap=GAP)

        col = i % cols
        row = i // cols
        x   = col * (cell + 8)
        y   = row * (cell + 8)
        grid.paste(tile, (x, y))

        # Label
        draw = ImageDraw.Draw(grid)
        draw.text((x + cell//2, y + cell + 4), name,
                  fill=(150, 140, 200), anchor="mt")

    return grid


# ── Tkinter UI ─────────────────────────────────────────────────────────────

class PreviewApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Moon Phase Preview")
        self.configure(bg="#0a0a14")
        self.resizable(False, False)

        self._day_var  = tk.DoubleVar(value=0.0)
        self._bri_var  = tk.IntVar(value=100)
        self._gap_var  = tk.BooleanVar(value=True)
        self._tk_img   = None

        self._build_ui()
        self._refresh()
        self.bind("<Key>", self._on_key)

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        PAD = dict(padx=10, pady=6)

        # Canvas
        canvas_frame = tk.Frame(self, bg="#0a0a14")
        canvas_frame.pack(**PAD)
        self._canvas = tk.Canvas(canvas_frame, width=WIN_SIZE, height=WIN_SIZE,
                                  bg="#060608", highlightthickness=0)
        self._canvas.pack()

        # Phase info label
        self._info_var = tk.StringVar(value="—")
        tk.Label(self, textvariable=self._info_var,
                 bg="#0a0a14", fg="#c8bfff",
                 font=("Helvetica", 12)).pack()

        # Phase slider
        f = tk.Frame(self, bg="#0a0a14"); f.pack(fill="x", **PAD)
        tk.Label(f, text="Phase (days)", bg="#0a0a14", fg="#6b67a0",
                 font=("Helvetica", 10)).pack(anchor="w")
        tk.Scale(f, from_=0, to=29.53, resolution=0.1,
                 orient="horizontal", variable=self._day_var,
                 command=lambda _: self._refresh(),
                 bg="#0a0a14", fg="#c8bfff", troughcolor="#1e1e30",
                 highlightthickness=0, length=WIN_SIZE).pack(fill="x")

        # Brightness slider
        f2 = tk.Frame(self, bg="#0a0a14"); f2.pack(fill="x", **PAD)
        tk.Label(f2, text="Brightness", bg="#0a0a14", fg="#6b67a0",
                 font=("Helvetica", 10)).pack(anchor="w")
        tk.Scale(f2, from_=0, to=100, resolution=1,
                 orient="horizontal", variable=self._bri_var,
                 command=lambda _: self._refresh(),
                 bg="#0a0a14", fg="#c8bfff", troughcolor="#1e1e30",
                 highlightthickness=0, length=WIN_SIZE).pack(fill="x")

        # LED gap toggle
        f3 = tk.Frame(self, bg="#0a0a14"); f3.pack(**PAD)
        tk.Checkbutton(f3, text="Show LED gaps", variable=self._gap_var,
                       command=self._refresh,
                       bg="#0a0a14", fg="#6b67a0", selectcolor="#1e1e30",
                       activebackground="#0a0a14").pack(side="left")

        # Quick-jump buttons
        bf = tk.Frame(self, bg="#0a0a14"); bf.pack(**PAD)
        cycle = 29.53
        for i, (name, _) in enumerate(PHASE_PRESETS):
            day = i * (cycle / 8)
            short = name.split()[-1]  # "Moon", "Crescent", "Quarter", "Gibbous"
            tk.Button(bf, text=short, width=8,
                      bg="#13131f", fg="#c8bfff",
                      activebackground="#1e1e30",
                      relief="flat", bd=0,
                      command=lambda d=day: self._jump(d)
                      ).grid(row=i//4, column=i%4, padx=3, pady=3)

        # Hint
        tk.Label(self, text="S = save PNG   G = export grid   Q = quit",
                 bg="#0a0a14", fg="#3a3a5c",
                 font=("Helvetica", 9)).pack(pady=(0, 8))

    # ── Render ─────────────────────────────────────────────────────────────

    def _refresh(self):
        day = self._day_var.get()
        bri = self._bri_var.get() / 100.0
        gap = 1 if self._gap_var.get() else 0

        pd     = phase_data_for_day(day)
        pixels = render_moon(pd, brightness=bri)
        img    = pixels_to_pil(pixels, scale=SCALE, gap=gap)

        self._tk_img = ImageTk.PhotoImage(img)
        self._canvas.create_image(0, 0, anchor="nw", image=self._tk_img)

        self._info_var.set(
            f"{pd['phase_name']}  ·  {pd['illumination']*100:.1f}% lit  "
            f"·  {pd['age_days']:.1f}d  ·  angle {pd['phase_angle']:.1f}°"
        )
        self._last_pd     = pd
        self._last_pixels = pixels

    def _jump(self, day: float):
        self._day_var.set(day)
        self._refresh()

    # ── Key bindings ───────────────────────────────────────────────────────

    def _on_key(self, event):
        k = event.keysym.lower()
        if k in ("q", "escape"):
            self.destroy()
        elif k == "s":
            self._save_frame()
        elif k == "g":
            self._save_grid()

    def _save_frame(self):
        day = self._day_var.get()
        pd  = self._last_pd
        fname = f"moon_{pd['phase_name'].replace(' ','_').lower()}_{day:.1f}d.png"
        img = pixels_to_pil(self._last_pixels, scale=SCALE, gap=0)
        img.save(fname)
        self._info_var.set(f"Saved → {fname}")
        self.after(2000, self._refresh)

    def _save_grid(self):
        grid = make_grid_image()
        grid.save("moon_phases_grid.png")
        self._info_var.set("Saved → moon_phases_grid.png")
        self.after(2000, self._refresh)


# ── Entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = PreviewApp()
    app.mainloop()

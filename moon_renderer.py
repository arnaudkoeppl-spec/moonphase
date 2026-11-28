"""
moon_renderer.py
Calculates the current moon phase using ephem and renders it
onto a 64×64 pixel canvas (list-of-lists or rgbmatrix canvas).
"""

import ephem
import math
import datetime

# ── Tuneable visuals ────────────────────────────────────────────────────────
MOON_LIT    = (210, 200, 170)   # warm ivory — lit surface
MOON_DARK   = ( 12,  10,  22)   # deep navy — unlit side
CRATER_LIT  = (170, 162, 132)   # craters on lit side
CRATER_DARK = ( 20,  18,  32)   # craters on dark side
LIMB_FADE   = 6                 # px of limb darkening at edge

# Craters: (norm_x, norm_y, norm_radius)  — all in [-1, 1] space
CRATERS = [
    (-0.35, -0.20, 0.07),
    ( 0.15,  0.30, 0.06),
    ( 0.40, -0.10, 0.05),
    (-0.10,  0.50, 0.04),
    ( 0.25, -0.45, 0.05),
    (-0.55,  0.30, 0.04),
    ( 0.05, -0.10, 0.03),
    (-0.20,  0.10, 0.03),
]

SIZE = 64  # matrix size in pixels


# ── Moon phase calculation ──────────────────────────────────────────────────

def get_phase_data(when: datetime.datetime | None = None) -> dict:
    """
    Returns a dict with:
      illumination  – float 0–1
      phase_angle   – degrees: negative = waxing (before full), positive = waning
      phase_name    – human-readable string
      age_days      – days since last new moon
    """
    target = ephem.Date(when) if when else ephem.now()

    moon = ephem.Moon()
    moon.compute(target)
    illumination = moon.phase / 100.0

    # Age in days since previous new moon
    prev_new = ephem.previous_new_moon(target)
    age_days = float(target - prev_new)

    # Waxing (age < ~14.75d) vs waning — use age to determine sign convention
    waxing = age_days < 14.765

    # Sun–moon elongation in degrees gives us the terminator position
    sun = ephem.Sun()
    sun.compute(target)
    elongation_deg = math.degrees(float(ephem.separation(moon, sun)))

    # Convention: negative angle = waxing (right side lit), positive = waning
    phase_angle = -elongation_deg if waxing else elongation_deg

    phase_name = _phase_name(illumination, phase_angle)
    return {
        "illumination": illumination,
        "phase_angle":  phase_angle,
        "phase_name":   phase_name,
        "age_days":     age_days,
    }


def _phase_name(illum: float, angle: float) -> str:
    """Map illumination + angle sign to a phase name."""
    waxing = angle < 0  # ephem: negative = waxing (before full)
    if illum < 0.03:
        return "New Moon"
    elif illum < 0.47:
        return "Waxing Crescent" if waxing else "Waning Crescent"
    elif illum < 0.53:
        return "First Quarter" if waxing else "Last Quarter"
    elif illum < 0.97:
        return "Waxing Gibbous" if waxing else "Waning Gibbous"
    else:
        return "Full Moon"


# ── Pixel rendering ────────────────────────────────────────────────────────

def _lerp_color(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _in_crater(nx, ny, r):
    """Returns True if (nx, ny) falls within any crater circle."""
    for cx, cy, cr in CRATERS:
        if (nx - cx) ** 2 + (ny - cy) ** 2 <= cr ** 2:
            return True
    return False


def render_moon(phase_data: dict, brightness: float = 1.0, size: int = SIZE):
    """
    Returns a 2D list pixels[y][x] = (r, g, b).
    brightness: 0.0 – 1.0

    The terminator is drawn using the phase angle:
      phase_angle < 0  → waxing  (right side lit)
      phase_angle > 0  → waning  (left side lit)
      |phase_angle| ≈ 0   → full moon
      |phase_angle| ≈ 180 → new moon
    """
    cx = cy = size / 2
    r  = size / 2 - 2

    illumination = phase_data["illumination"]
    phase_angle  = phase_data["phase_angle"]

    # Terminator x-offset in normalised coords [-1, 1]
    # cos(phase_angle) ranges from 1 (new) to -1 (full) to 1 (new)
    term_cos = math.cos(math.radians(phase_angle))
    waxing   = phase_angle < 0

    pixels = [[(0, 0, 0)] * size for _ in range(size)]

    for py in range(size):
        for px in range(size):
            dx = px - cx
            dy = py - cy
            dist = math.sqrt(dx * dx + dy * dy)

            if dist > r:
                continue  # outside disc

            # Normalised coords [-1, 1]
            nx = dx / r
            ny = dy / r

            # ── Is this pixel on the lit side? ──
            # The terminator is an ellipse projected onto the sphere.
            # For a pixel at (nx, ny) on the disc:
            #   lit if the x-component relative to terminator is on the right side
            #
            # Terminator x in disc space:  term_x = term_cos  (at equator, ny=0)
            # For other latitudes, scale by sqrt(1 - ny²) to follow the ellipse
            lat_scale  = math.sqrt(max(0, 1 - ny * ny))
            term_x_lat = term_cos * lat_scale

            if waxing:
                lit = nx > -term_x_lat   # right side lit
            else:
                lit = nx < term_x_lat    # left side lit

            # Special cases: full / new
            if illumination > 0.98:
                lit = True
            elif illumination < 0.02:
                lit = False

            # ── Limb darkening ──
            edge_dist = r - dist
            limb_t    = min(1.0, edge_dist / LIMB_FADE)

            # ── Base colour ──
            in_crat = _in_crater(nx, ny, r)
            if lit:
                base = CRATER_LIT if in_crat else MOON_LIT
                dark = _lerp_color(base, (40, 35, 28), 1 - limb_t)  # darken at limb
                color = _lerp_color(dark, base, limb_t)
            else:
                base = CRATER_DARK if in_crat else MOON_DARK
                color = _lerp_color(base, (5, 4, 10), 1 - limb_t)

            # Apply brightness
            color = tuple(int(c * brightness) for c in color)
            pixels[py][px] = color

    return pixels


def draw_to_matrix(canvas, phase_data: dict, brightness: float = 1.0):
    """
    Draw the moon onto an rpi-rgb-led-matrix RGBMatrix canvas.
    Called from display_manager.py on the real Pi.
    """
    pixels = render_moon(phase_data, brightness)
    for y, row in enumerate(pixels):
        for x, (r, g, b) in enumerate(row):
            canvas.SetPixel(x, y, r, g, b)

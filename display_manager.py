"""
display_manager.py
Owns the RGBMatrix hardware and runs a background thread that
redraws the moon every N seconds. On non-Pi systems (preview mode)
this module is not imported.
"""

import threading
import time
import logging

from config import load_config, save_config
from moon_renderer import get_phase_data, draw_to_matrix

log = logging.getLogger(__name__)

# Lazy import — only available on the real Pi
try:
    from rgbmatrix import RGBMatrix, RGBMatrixOptions
    HAS_HARDWARE = True
except ImportError:
    HAS_HARDWARE = False
    log.warning("rgbmatrix not available — running in stub mode")


def _build_matrix():
    opts = RGBMatrixOptions()
    opts.rows                 = 64
    opts.cols                 = 64
    opts.chain_length         = 1
    opts.parallel             = 1
    opts.hardware_mapping     = "adafruit-hat"   # works for most HUB75 bonnets
    opts.gpio_slowdown        = 2                # 2 is safe for Pi Zero 2W
    opts.brightness           = 100              # we scale in software
    opts.disable_hardware_pulsing = True         # avoids needing root for PWM
    return RGBMatrix(options=opts)


class DisplayManager:
    def __init__(self):
        self._lock   = threading.Lock()
        self._stop   = threading.Event()
        self._thread = None
        self._matrix = None
        self._canvas = None

        if HAS_HARDWARE:
            self._matrix = _build_matrix()
            self._canvas = self._matrix.CreateFrameCanvas()

    # ── Public API (called from app.py / main.py) ──────────────────────────

    def start(self):
        """Start the background redraw loop."""
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        log.info("DisplayManager started")

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        log.info("DisplayManager stopped")

    def set_brightness(self, value: int):
        """0–100. Thread-safe."""
        cfg = load_config()
        cfg["brightness"] = max(0, min(100, int(value)))
        save_config(cfg)
        self._redraw_now()

    def set_power(self, on: bool):
        cfg = load_config()
        cfg["on"] = bool(on)
        save_config(cfg)
        if not on:
            self._clear_display()
        else:
            self._redraw_now()

    def force_redraw(self):
        self._redraw_now()

    # ── Internal ───────────────────────────────────────────────────────────

    def _loop(self):
        while not self._stop.is_set():
            try:
                self._redraw_now()
            except Exception as e:
                log.error("Redraw error: %s", e)
            cfg = load_config()
            self._stop.wait(cfg.get("update_interval", 60))

    def _redraw_now(self):
        cfg = load_config()
        if not cfg.get("on", True):
            self._clear_display()
            return
        brightness = cfg.get("brightness", 70) / 100.0
        phase_data = get_phase_data()
        with self._lock:
            if self._canvas:
                self._canvas.Clear()
                draw_to_matrix(self._canvas, phase_data, brightness)
                self._canvas = self._matrix.SwapOnVSync(self._canvas)

    def _clear_display(self):
        with self._lock:
            if self._canvas:
                self._canvas.Clear()
                self._canvas = self._matrix.SwapOnVSync(self._canvas)

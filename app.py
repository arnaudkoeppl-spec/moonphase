"""app.py — Flask server for Moonwatch (HDMI kiosk version)."""
import json, os, time, datetime, threading, logging
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template

from config import load_config, update_config
from moon_renderer import get_phase_data

log = logging.getLogger(__name__)
app = Flask(__name__)

BASE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE, "data", "astrology.json"), encoding="utf-8") as f:
    ASTRO = json.load(f)                      # loaded once

_phase = {"t": 0.0, "v": None}
_plock = threading.Lock()

def cached_phase():
    with _plock:
        if time.time() - _phase["t"] > 60:
            _phase.update(t=time.time(), v=get_phase_data())
        return _phase["v"]

def effective_brightness(cfg) -> int:
    if not cfg["on"]:
        return 0
    now = datetime.datetime.now(ZoneInfo(cfg["timezone"])).strftime("%H:%M")
    n, d = cfg["night_start"], cfg["day_start"]
    night = (now >= n or now < d) if n > d else (n <= now < d)
    return cfg["night_brightness"] if night else cfg["brightness"]

def _body():
    return request.get_json(silent=True) or {}

def _clamp(v, default):
    try:
        return max(0, min(100, int(v)))
    except (TypeError, ValueError):
        return default

SIGNS = [((3,21),(4,19),"aries"),((4,20),(5,20),"taurus"),((5,21),(6,20),"gemini"),
         ((6,21),(7,22),"cancer"),((7,23),(8,22),"leo"),((8,23),(9,22),"virgo"),
         ((9,23),(10,22),"libra"),((10,23),(11,21),"scorpio"),((11,22),(12,21),"sagittarius"),
         ((12,22),(1,19),"capricorn"),((1,20),(2,18),"aquarius"),((2,19),(3,20),"pisces")]

def zodiac_key(tz):
    t = datetime.datetime.now(ZoneInfo(tz)).date()
    for (sm, sd), (em, ed), key in SIGNS:
        if (t.month == sm and t.day >= sd) or (t.month == em and t.day <= ed):
            return key
    return "capricorn"

# ── API ────────────────────────────────────────────────
@app.route("/api/status")
def api_status():
    cfg, phase = load_config(), cached_phase()
    return jsonify({**cfg, "phase": phase,
                    "phase_content": ASTRO["moon_phases"].get(phase["phase_key"], {}),
                    "effective_brightness": effective_brightness(cfg)})

@app.route("/api/display")                    # tiny endpoint for the kiosk page
def api_display():
    cfg = load_config()
    return jsonify({"phase_key": cached_phase()["phase_key"],
                    "brightness": effective_brightness(cfg),
                    "palette": cfg["palette"]})

@app.route("/api/zodiac")
def api_zodiac():
    cfg, phase = load_config(), cached_phase()
    return jsonify({"moon_phase": ASTRO["moon_phases"].get(phase["phase_key"], {}),
                    "zodiac": ASTRO["zodiac_signs"].get(zodiac_key(cfg["timezone"]), {})})

@app.route("/api/brightness", methods=["POST"])
def api_brightness():
    return jsonify(update_config(brightness=_clamp(_body().get("value"), 70)))

@app.route("/api/power", methods=["POST"])
def api_power():
    return jsonify(update_config(on=bool(_body().get("on", True))))

@app.route("/api/schedule", methods=["POST"])
def api_schedule():
    d = _body()
    ch = {k: d[k] for k in ("night_start", "day_start") if k in d}
    if "night_brightness" in d:
        ch["night_brightness"] = _clamp(d["night_brightness"], 15)
    return jsonify(update_config(**ch))

@app.route("/api/palette", methods=["POST"])
def api_palette():
    return jsonify(update_config(palette=_body().get("palette", "warm_ivory")))

@app.route("/api/display-mode", methods=["POST"])
def api_display_mode():
    return jsonify(update_config(display_mode=_body().get("mode", "moon_sign")))

@app.route("/api/corner-sign", methods=["POST"])
def api_corner_sign():
    return jsonify(update_config(corner_sign=bool(_body().get("enabled", True))))

@app.route("/api/transition", methods=["POST"])
def api_transition():
    return jsonify(update_config(transition=_body().get("style", "fade")))

@app.route("/api/astrology", methods=["POST"])
def api_astrology():
    return jsonify(update_config(show_astrology=bool(_body().get("enabled", True))))

# ── Pages ──────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/display")
def display():
    return render_template("display.html")

def start_app(host="0.0.0.0", port=5000):
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)
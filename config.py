import json, os, threading

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
_lock = threading.RLock()
_cache = None

DEFAULTS = {
    "brightness": 70, "on": True,
    "night_start": "22:30", "day_start": "07:00", "night_brightness": 15,
    "palette": "warm_ivory", "display_mode": "moon_sign",
    "corner_sign": True, "transition": "fade",
    "show_astrology": True, "show_phase_name": True,
    "update_interval": 60, "timezone": "Europe/Zurich",
}

def _write(cfg):
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cfg, f, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, CONFIG_PATH)

def load_config() -> dict:
    global _cache
    with _lock:
        if _cache is None:
            data = {}
            try:
                with open(CONFIG_PATH) as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError):
                pass
            # migrate old alias keys
            data.setdefault("night_start", data.get("dim_at", DEFAULTS["night_start"]))
            data.setdefault("day_start", data.get("brighten_at", DEFAULTS["day_start"]))
            data.setdefault("night_brightness", data.get("dim_brightness", DEFAULTS["night_brightness"]))
            merged = {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}
            _cache = merged
            if merged != data:
                _write(merged)
        return dict(_cache)

def save_config(cfg: dict):
    global _cache
    with _lock:
        _cache = dict(cfg)
        _write(_cache)

def update_config(**changes) -> dict:
    with _lock:
        cfg = load_config()
        cfg.update(changes)
        save_config(cfg)
        return cfg
"""User settings (JSON file, thread-safe, atomic writes)."""
from __future__ import annotations

import re
import threading
from pathlib import Path

from . import paths
from .util import read_json, write_json

DEFAULTS: dict = {
    "ui_language": "en",
    "theme": "system",             # system | dark | light
    "output_dir": "",              # empty = Documents/Clipscript
    "default_language": "auto",
    "quality": "balanced",         # fast | balanced | best
    "source": "smart",             # smart | captions | whisper
    "vocab": "",                   # names and terms the speech model should spell correctly (comma separated)
    "keep_audio": True,
    "export_ask_where": True,      # show the Windows "Save as" window when exporting
    "audio_kbps": 64,              # 64 | 128 | 192
    "extras": {"summary": False, "simple": False, "points": False, "chapters": False},
    "translate_to": "",
    "reply_language": "",          # language for AI answers; empty = same as transcript
    "ai_order": [],
    "ai_models": {},
    "ai_bases": {},
    "ai_disabled": [],
    "ai_local": [],                # local AI servers (ollama, lmstudio) that "Find on this PC" switched on
    "fa_polish": True,             # Persian / Arabic text clean-up (letters, spacing, half-spaces, punctuation)
    "fa_digits": "keep",           # keep | fa (۱۲۳) | en (123)
    "sub_layout": "standard",      # subtitle shape: standard (2 lines of 42) | social (1 short line) | wide
    "redact_kinds": ["email", "phone", "card"],
    "redact_words": "",            # names or words that "Hide private details" always blanks out
    "proxy": "",
    "cookies_browser": "",         # "", firefox, edge, chrome, brave
    "cookies_file": "",
    "hf_endpoint": "",
    "auto_update_engines": True,
    "page_sniffer": True,             # last resort: find the media address the page itself plays from
    "auto_refresh_downloader": True,  # if every download method fails, fetch the newest official yt-dlp
    "extra_update_urls": [],
    "clipboard_watch": True,
    "recent_languages": [],
    "welcome_done": False,
    "window": {"w": 1180, "h": 780, "x": None, "y": None, "max": False},
    "font_size": 15,
    "show_timestamps": True,
    "intro_anim": True,            # start-up animation
    "detect_speakers_default": 0,  # 0 off, 1 automatic, N = known number of voices (used for new transcripts)
    "speaker_prefix": "Speaker",   # default label text: "Speaker 1"
    "record_device": "",           # last microphone used for recording
    "word_timing": True,           # time every word (click a word to jump there, exact subtitle cuts)
    "clean_audio": False,          # remove hum/noise and even out the volume before recognising speech
    "persian_engine": "nava",      # nava | whisper: which model transcribes Persian
    "dictation_on": False,         # global hotkey: speak anywhere, the text is typed where the cursor is (Windows)
    "dictation_hotkey": "ctrl+alt+space",
    "dictation_quality": "fast",   # fast | balanced | best (speed vs accuracy for dictation; small is usually enough)
    "dictation_language": "",      # "" = same as the default language
    "dictation_device": "",        # "" = same microphone as the Record page
    "dictation_ai": False,         # Pro: tidy the text with your own AI before it is typed
    "cpu_use": "balanced",         # gentle | balanced | max: how much of the processor speech recognition may use
    "device": "auto",              # auto | cpu | cuda (graphics card, only when available)
    "alert_done": True,            # flash the taskbar + soft sound when a job ends while the window is in the background
    "watch_on": False,             # watch folder: transcribe new files that appear there
    "watch_folder": "",
}

_ENUMS = {
    "theme": {"system", "dark", "light"},
    "quality": {"fast", "balanced", "best"},
    "source": {"smart", "captions", "whisper"},
    "cookies_browser": {"", "firefox", "edge", "chrome", "brave"},
    "audio_kbps": {64, 128, 192},
    "device": {"auto", "cpu", "cuda"},
    "cpu_use": {"gentle", "balanced", "max"},
    "dictation_quality": {"fast", "balanced", "best"},
    "persian_engine": {"nava", "whisper"},
    "fa_digits": {"keep", "fa", "en"},
    "sub_layout": {"standard", "social", "wide"},
}


class Settings:
    def __init__(self, path: Path | None = None):
        self._path = Path(path) if path else paths.data_dir() / "settings.json"
        self._lock = threading.RLock()
        self._data = self._load()

    def _load(self) -> dict:
        raw = read_json(self._path, {}) or {}
        data = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
                for k, v in DEFAULTS.items()}
        for k, v in raw.items():
            if k in DEFAULTS:
                data[k] = v
        for k, v in DEFAULTS["extras"].items():
            data["extras"].setdefault(k, v)
        return data

    def get(self, key: str, default=None):
        with self._lock:
            return self._data.get(key, default)

    def all(self) -> dict:
        with self._lock:
            return {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
                    for k, v in self._data.items()}

    def update(self, patch: dict) -> dict:
        with self._lock:
            for k, v in (patch or {}).items():
                if k not in DEFAULTS:
                    continue
                if k in _ENUMS and v not in _ENUMS[k]:
                    continue
                if k in ("keep_audio", "auto_update_engines", "clipboard_watch", "welcome_done", "show_timestamps", "intro_anim", "alert_done", "watch_on", "auto_refresh_downloader", "page_sniffer", "fa_polish", "export_ask_where", "word_timing", "clean_audio", "dictation_on", "dictation_ai"):
                    v = bool(v)
                if k == "extras" and isinstance(v, dict):
                    merged = dict(self._data["extras"])
                    merged.update({a: bool(b) for a, b in v.items() if a in DEFAULTS["extras"]})
                    v = merged
                if k in ("proxy", "hf_endpoint", "output_dir", "cookies_file", "translate_to",
                         "reply_language", "default_language", "ui_language", "watch_folder", "record_device", "redact_words"):
                    v = str(v or "").strip()[:600]
                if k == "vocab":
                    v = ", ".join(x.strip() for x in re.split(r"[,\n;\u060c]+", str(v or "")) if x.strip())[:600]
                if k == "detect_speakers_default":
                    try:
                        v = max(0, min(10, int(v)))
                    except (TypeError, ValueError):
                        continue
                if k == "speaker_prefix":
                    v = str(v or "Speaker").strip()[:24] or "Speaker"
                if k == "font_size":
                    try:
                        v = max(12, min(24, int(v)))
                    except (TypeError, ValueError):
                        continue
                if k == "window" and isinstance(v, dict):
                    merged = dict(self._data["window"])
                    merged.update(v)
                    v = merged
                self._data[k] = v
            write_json(self._path, self._data)
            return self.all()

    def output_dir(self) -> Path:
        v = self.get("output_dir")
        return Path(v) if v else paths.default_output_dir()

"""Cut a part of the saved audio into its own MP3 (a quote, a podcast moment, an answer to send to someone)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from .util import safe_name


def stamp(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 3600:d}h{(sec % 3600) // 60:02d}m{sec % 60:02d}s" if sec >= 3600 else f"{sec // 60:02d}m{sec % 60:02d}s"


def cut(src: Path, start: float, end: float, dest_dir: Path, title: str, ffmpeg: str, pad: float = 0.2,
        kbps: int = 96) -> Path:
    if not Path(src).is_file():
        raise FileNotFoundError("The audio file of this transcript was not kept. Turn on 'Keep audio' in Settings.")
    if end - start < 0.3 or end - start > 4 * 3600:
        raise ValueError("Pick a part between a fraction of a second and four hours.")
    a, b = max(0.0, start - pad), end + pad
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / f"{safe_name(title)[:60]} {stamp(start)}-{stamp(end)}.mp3"
    cmd = [ffmpeg, "-y", "-nostdin", "-v", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(src),
           "-vn", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-af", "afade=t=in:d=0.05,afade=t=out:st=%.3f:d=0.08" % max(0, b - a - 0.08),
           str(out)]
    flags = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags, timeout=600)
    if r.returncode != 0 or not out.exists() or out.stat().st_size < 500:
        out.unlink(missing_ok=True)
        raise RuntimeError("The clip could not be saved: " + (r.stderr.strip()[-200:] or "ffmpeg failed"))
    return out

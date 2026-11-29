"""Local speech recognition with faster-whisper (CPU, int8)."""
from __future__ import annotations

import os
import subprocess
import tempfile
import threading
from pathlib import Path

from . import engines, formats, log
from .errors import Cancelled, FriendlyError

_lock = threading.Lock()
_cache: dict = {"dir": None, "model": None, "device": "cpu", "gpu_bad": False}
CLEAN_FILTER = "highpass=f=80,afftdn=nr=10:nf=-30,dynaudnorm=p=0.9:m=10"
BEAM = {"fast": 1, "balanced": 3, "best": 5}


def release() -> None:
    """Free the model's memory when nothing is queued."""
    with _lock:
        _cache["dir"], _cache["model"] = None, None


def gpu_count() -> int:
    """Number of usable NVIDIA graphics cards as seen by the speech engine (0 when none or no CUDA support)."""
    try:
        import ctranslate2
        return int(ctranslate2.get_cuda_device_count())
    except Exception:  # noqa: BLE001
        return 0


def resolve_device(pref: str) -> str:
    """'cpu' | 'cuda'. 'auto' uses the graphics card only when one is present and has not failed in this session."""
    if pref == "cpu":
        return "cpu"
    if pref == "auto" and _cache["gpu_bad"]:
        return "cpu"
    return "cuda" if gpu_count() > 0 else "cpu"


def _load(model_dir: Path, device: str = "cpu"):
    with _lock:
        if _cache["dir"] == str(model_dir) and _cache["model"] is not None and _cache["device"] == device:
            return _cache["model"]
        from faster_whisper import WhisperModel
        model = None
        used = "cpu"
        if device == "cuda":
            for ctype in ("float16", "int8_float16"):
                try:
                    model = WhisperModel(str(model_dir), device="cuda", compute_type=ctype)
                    used = "cuda"
                    break
                except Exception as e:  # noqa: BLE001
                    log.get().info("graphics card not usable (%s): %s: %s", ctype, type(e).__name__, e)
            if model is None:
                _cache["gpu_bad"] = True
        if model is None:
            try:
                threads = max(2, min(8, (os.cpu_count() or 4) - 1))
                model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", cpu_threads=threads)
            except MemoryError as e:
                raise FriendlyError("oom", details=str(e)) from e
            except Exception as e:  # noqa: BLE001
                raise FriendlyError("model_load", details=f"{type(e).__name__}: {e}") from e
        _cache.update(dir=str(model_dir), model=model, device=used)
        return model


def convert_to_mp3(src: Path, dest: Path, kbps: int, cancel=None) -> Path:
    """Make a small mono MP3 (used by the player) from any audio/video file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [engines.ffmpeg_path(), "-y", "-i", str(src), "-vn", "-ac", "1", "-b:a", f"{kbps}k", str(dest)]
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=flags)
    while True:
        try:
            _, err = p.communicate(timeout=0.4)
            break
        except subprocess.TimeoutExpired:
            if cancel is not None and cancel.is_set():
                p.kill()
                raise Cancelled()
    if p.returncode != 0 or not dest.exists():
        text = (err or b"").decode("utf-8", "replace")[-400:]
        if "does not contain any stream" in text or "Output file #0 does not contain" in text:
            raise FriendlyError("no_audio", details=text)
        raise FriendlyError("ffmpeg", details=text)
    return dest


def decode_pcm(src: Path, cancel=None, clean: bool = False):
    """Decode any audio/video file to 16 kHz mono float32 with the bundled ffmpeg.

    faster-whisper normally decodes through PyAV; a very new PyAV broke that call on real Windows builds
    (`open() got an unexpected keyword argument 'metadata_errors'`). Doing it here keeps the same ffmpeg that
    already makes the MP3s and removes the dependency on that part of PyAV."""
    import numpy as np
    cmd = [engines.ffmpeg_path(), "-nostdin", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
           *(["-af", CLEAN_FILTER] if clean else []), "-f", "f32le", "-"]
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    buf = bytearray()
    with tempfile.TemporaryFile() as errf:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, stdin=subprocess.DEVNULL, creationflags=flags)
        try:
            while True:
                chunk = p.stdout.read(1 << 20)
                if not chunk:
                    break
                buf += chunk
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
            p.wait()
        finally:
            if p.poll() is None:
                p.kill()
            p.stdout.close()
        errf.seek(0)
        text = errf.read().decode("utf-8", "replace")[-400:]
    if p.returncode != 0 and not buf:
        if "does not contain any" in text or "no streams" in text.lower() or "Output file #0 does not contain" in text:
            raise FriendlyError("no_audio", details=text)
        raise FriendlyError("ffmpeg", details=text)
    n = len(buf) // 4
    if n == 0:
        raise FriendlyError("no_audio", details=text)
    return np.frombuffer(bytes(buf[: n * 4]), dtype=np.float32)


def run(audio: Path, model_dir: Path, language: str, quality: str, progress, cancel=None, vocab: str = "",
        device: str = "auto", words: bool = True, clean_audio: bool = False, on_segment=None):
    """Returns (segments, info) where info = {"language", "probability", "duration", "device"}.
    progress(position_seconds, duration_seconds); on_segment(segment) is called for every finished line (live preview).
    If the graphics card fails half way, the whole file is transcribed again on the processor: it never just breaks."""
    dev = resolve_device(device)
    try:
        return _run(audio, model_dir, language, quality, progress, cancel, vocab, dev, words, clean_audio, on_segment)
    except (Cancelled, FriendlyError):
        raise
    except Exception as e:  # noqa: BLE001
        if dev != "cuda":
            raise
        log.get().warning("graphics card failed (%s: %s); retrying on the processor", type(e).__name__, e)
        _cache.update(dir=None, model=None, gpu_bad=True)
        return _run(audio, model_dir, language, quality, progress, cancel, vocab, "cpu", words, clean_audio, on_segment)


def _run(audio, model_dir, language, quality, progress, cancel, vocab, dev, words, clean_audio, on_segment):
    model = _load(model_dir, dev)
    samples = decode_pcm(audio, cancel, clean_audio)
    lang = None if language in ("", "auto", None) else language
    kwargs = dict(beam_size=BEAM.get(quality, 3), vad_filter=True,
                  vad_parameters={"min_silence_duration_ms": 600}, condition_on_previous_text=False,
                  word_timestamps=bool(words))
    vocab = (vocab or "").strip()
    if vocab:
        kwargs["initial_prompt"] = "Glossary: " + vocab + "."
    try:
        it, info = model.transcribe(samples, language=lang, **kwargs)
    except ValueError:
        log.get().info("language %s not accepted by the model, using auto-detect", lang)
        it, info = model.transcribe(samples, language=None, **kwargs)
    except MemoryError as e:
        raise FriendlyError("oom", details=str(e)) from e
    duration = float(getattr(info, "duration", 0) or 0)
    segs = []
    for s in it:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        t = (s.text or "").strip()
        if t:
            w = [[x.start, x.end, x.word, getattr(x, "probability", 1.0)] for x in (getattr(s, "words", None) or [])] if words else None
            d = formats.seg(s.start, s.end, t, None, w)
            segs.append(d)
            if on_segment is not None:
                try:
                    on_segment(d)
                except Exception:  # noqa: BLE001
                    pass
        progress(float(s.end), duration)
    segs = formats.dedupe_loops(segs)
    if not segs:
        raise FriendlyError("no_audio", "No speech was found in this audio.")
    return segs, {"language": getattr(info, "language", "") or "", "probability": float(
        getattr(info, "language_probability", 0) or 0), "duration": duration, "device": _cache.get("device", "cpu")}

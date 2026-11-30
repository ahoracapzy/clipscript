"""Clipscript launcher (the "shell").

Start order matters: signed components (app overlay, engine pack) are put on sys.path first, and only then
is the application package imported. Keep this file small and stable.
"""
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import clipscript_boot

WEBVIEW2_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"


def _selftest() -> int:
    """Used by the Windows build to prove that every bundled part really works. Writes a report and exits."""
    lines, ok = [], True

    def check(name, fn, fatal=True):
        nonlocal ok
        try:
            lines.append(f"OK   {name}: {fn()}")
        except Exception as e:  # noqa: BLE001
            if fatal:
                ok = False
            lines.append(f"{'FAIL' if fatal else 'WARN'} {name}: {e!r}")

    clipscript_boot.activate_components()

    def imp(mod):
        def f():
            m = __import__(mod)
            return getattr(m, "__version__", "imported")
        return f

    for mod in ("webview", "yt_dlp", "yt_dlp_ejs", "faster_whisper", "ctranslate2", "onnxruntime", "av", "tokenizers",
                "keyring", "docx", "cryptography", "imageio_ffmpeg", "huggingface_hub"):
        check("import " + mod, imp(mod))

    def sherpa():
        """Optional feature (speaker detection): a problem here must not stop the build, it is only reported."""
        import sherpa_onnx
        for name in ("OfflineSpeakerDiarizationConfig", "OfflineSpeakerDiarization", "FastClusteringConfig",
                     "OfflineSpeakerSegmentationModelConfig", "OfflineSpeakerSegmentationPyannoteModelConfig",
                     "SpeakerEmbeddingExtractorConfig"):
            if not hasattr(sherpa_onnx, name):
                raise RuntimeError(f"sherpa_onnx has no {name}")
        import onnxruntime  # both bring an onnxruntime library: prove they live together
        return f"{getattr(sherpa_onnx, '__version__', 'imported')} next to onnxruntime {onnxruntime.__version__}"

    check("speaker detection engine (optional)", sherpa, fatal=False)

    def recorder_check():
        from clipscript import recorder
        return "ffmpeg can record from DirectShow devices" if recorder.dshow_supported() else "this ffmpeg has no DirectShow input"

    check("microphone recording support (optional)", recorder_check, fatal=False)

    def gpu_check():
        from clipscript import transcribe
        return f"{transcribe.gpu_count()} NVIDIA card(s) visible to the speech engine"

    check("graphics card detection", gpu_check, fatal=False)

    def ffmpeg():
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        out = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=30).stdout.splitlines()[0]
        return out

    def deno():
        from clipscript import engines
        exe = engines.find_deno()
        if not exe:
            raise RuntimeError("deno not found in bin/")
        return subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.splitlines()[0]

    def app_modules():
        from clipscript import api, ai, engines, formats, jobs, library, models, transcribe  # noqa: F401
        from clipscript.version import __version__
        return __version__

    def ui_files():
        from clipscript import paths
        for rel in ("index.html", "css/app.css", "js/core.js", "i18n/en.js", "data/languages.js"):
            if not (paths.ui_dir() / rel).exists():
                raise RuntimeError("missing ui/" + rel)
        return str(paths.ui_dir())

    def crypto():
        import base64
        import clipscript_updater
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization as s
        k = Ed25519PrivateKey.generate()
        pub = base64.b64encode(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)).decode()
        sig = base64.b64encode(k.sign(b"hello")).decode()
        assert clipscript_updater.verify_signature(b"hello", sig, [pub])
        assert not clipscript_updater.verify_signature(b"hellO", sig, [pub])
        return "signature verify ok"

    def yt_js():
        from clipscript import engines
        return str(sorted(engines._js_opts().keys()) or "no js options (yt-dlp too old?)")  # noqa: SLF001

    def overlay():
        """A signed 'app' component must override the bundled package (proves hot updates work when frozen)."""
        tmp = Path(tempfile.mkdtemp(prefix="clipscript-overlay-"))
        comp = tmp / "components" / "app"
        (comp / "9.9.9" / "clipscript").mkdir(parents=True)
        (comp / "9.9.9" / "clipscript" / "__init__.py").write_text("")
        (comp / "9.9.9" / "clipscript" / "version.py").write_text("__version__ = '9.9.9'\n")
        (comp / "9.9.9" / "component.json").write_text(json.dumps({"name": "app", "version": "9.9.9"}))
        (comp / "current.json").write_text(json.dumps({"version": "9.9.9", "status": "good", "boots": 0}))
        cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve())]
        out = subprocess.run(cmd + ["--overlay-probe"], capture_output=True, text=True, timeout=60,
                             env=dict(os.environ, CLIPSCRIPT_DATA_DIR=str(tmp))).stdout.strip()
        if out != "9.9.9":
            raise RuntimeError(f"overlay did not take priority (got {out!r})")
        return "overlay takes priority"

    check("ffmpeg", ffmpeg)
    check("deno", deno)
    check("clipscript modules", app_modules)
    check("ui files", ui_files)
    check("signature crypto", crypto)
    check("yt-dlp js options", yt_js)
    check("overlay priority", overlay)
    report = "\n".join(lines) + ("\nSELFTEST PASSED" if ok else "\nSELFTEST FAILED")
    try:
        (Path(tempfile.gettempdir()) / "clipscript-selftest.txt").write_text(report, encoding="utf-8")
    except OSError:
        pass
    print(report)
    return 0 if ok else 1


def _make_test_video(src: Path, dest: Path) -> None:
    """Wrap an audio recording in a small silent-picture MP4 so we can test real video files."""
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    r = subprocess.run([exe, "-y", "-f", "lavfi", "-i", "color=c=black:s=320x240:r=10", "-i", str(src), "-shortest",
                        "-c:v", "mpeg4", "-c:a", "aac", str(dest)], capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not dest.exists():
        raise RuntimeError("could not build the test video: " + r.stderr[-300:])


def _e2e() -> int:
    """Real end-to-end run inside the built program (used once by the Windows build, on a machine with internet).

    FATAL checks prove the core product: model download, offline speech recognition on a real recording, library,
    search, edits and every export format. INFO checks try real video sites; datacenter addresses are often
    blocked by those sites, so they never fail the build; they report what a user would see.
    """
    import shutil
    import threading
    import time
    import urllib.request

    work = Path(tempfile.mkdtemp(prefix="clipscript-e2e-"))
    os.environ["CLIPSCRIPT_DATA_DIR"] = str(work / "data")
    if getattr(sys, "frozen", False):
        import faulthandler
        # if the whole program ever freezes, this writes where (all threads) and stops it, so the build log can show it
        faulthandler.dump_traceback_later(1950, exit=True, file=open(Path(tempfile.gettempdir()) / "clipscript-e2e-trace.txt", "w"))  # noqa: SIM115
    lines, fatal_ok = [], True
    t0 = time.time()

    def stamp():
        return f"[{int(time.time() - t0):4d}s]"

    report_file = Path(tempfile.gettempdir()) / "clipscript-e2e.txt"

    def save_progress(final=""):
        # written after EVERY check, so even a hung or killed run leaves a readable report behind
        try:
            report_file.write_text("\n".join(lines) + final, encoding="utf-8")
        except OSError:
            pass

    deadline = 1800    # seconds for the whole run; the workflow kills the program at 2100

    def check(name, fn, fatal=True, limit=300):
        """Run one check in its own thread with a time limit, so a single hung step can never eat the whole run."""
        nonlocal fatal_ok
        if not fatal and time.time() - t0 > deadline:
            lines.append(f"{stamp()} SKIP {name}: the run was out of time")
            print(lines[-1], flush=True)
            save_progress()
            return
        box: dict = {}

        def work_fn():
            try:
                box["ok"] = fn()
            except Exception as e:  # noqa: BLE001
                box["err"] = e
        th = threading.Thread(target=work_fn, daemon=True, name="e2e-" + name[:20])
        th.start()
        th.join(limit)
        err = TimeoutError(f"no answer after {limit} s (step skipped)") if th.is_alive() else box.get("err")
        if err is None:
            lines.append(f"{stamp()} OK   {name}: {box.get('ok')}")
        else:
            if fatal:
                fatal_ok = False
            lines.append(f"{stamp()} {'FAIL' if fatal else 'INFO'} {name}: {err!r}")
        print(lines[-1], flush=True)
        save_progress()

    clipscript_boot.activate_components()
    from clipscript import models
    from clipscript.api import Api
    api = Api()
    state: dict = {}

    def model():
        api.model_download("fast")
        end = time.time() + 900
        while time.time() < end and not models.is_ready("fast"):
            st = api.poll()["model_dl"]
            if st.get("state") == "error":
                raise RuntimeError(f"model download failed: {st}")
            time.sleep(2)
        if not models.is_ready("fast"):
            raise RuntimeError("model download timed out")
        return "speech model 'fast' downloaded and verified"

    def sample():
        dest = work / "jfk.flac"
        req = urllib.request.Request("https://github.com/openai/whisper/raw/main/tests/jfk.flac",
                                     headers={"User-Agent": "Clipscript-e2e"})
        dest.write_bytes(urllib.request.urlopen(req, timeout=60).read())  # noqa: S310
        state["file"] = str(dest)
        return f"{dest.stat().st_size} bytes"

    def wait_job(jid, timeout):
        end = time.time() + timeout
        while time.time() < end:
            j = next((x for x in api.poll()["jobs"] if x["id"] == jid), None)
            if j and j["state"] in ("done", "error", "cancelled"):
                return j
            time.sleep(1)
        raise RuntimeError("job timed out")

    def transcribe_file():
        r = api.enqueue_paths([state["file"]], {"quality": "fast", "lang": "en", "extras": {}})
        assert r.get("ok"), r
        j = wait_job(r["ids"][0], 400)
        if j["state"] != "done":
            raise RuntimeError(f"job ended as {j['state']}: {j.get('error')}")
        item = api.library_get(j["item_id"])
        text = " ".join(s["text"] for s in item["segments"]).lower()
        if "country" not in text:
            raise RuntimeError("transcript does not look right: " + text[:200])
        state["id"] = item["id"]
        return f"{len(item['segments'])} lines: {text[:90]}..."

    def transcribe_video():
        mp4 = work / "jfk-video.mp4"
        _make_test_video(Path(state["file"]), mp4)
        r = api.enqueue_paths([str(mp4)], {"quality": "fast", "lang": "auto", "extras": {}})
        assert r.get("ok"), r
        j = wait_job(r["ids"][0], 400)
        if j["state"] != "done":
            raise RuntimeError(f"job ended as {j['state']}: {j.get('error')}")
        item = api.library_get(j["item_id"])
        text = " ".join(s["text"] for s in item["segments"]).lower()
        if "country" not in text:
            raise RuntimeError("video transcript does not look right: " + text[:200])
        return f"MP4 video transcribed, spoken language detected: {item.get('language')}"

    def exports():
        out = []
        for fmt in ("txt", "srt", "vtt", "md", "docx", "json", "csv", "html"):
            r = api.export_file(state["id"], fmt, {"reveal": False})
            if not r.get("ok") or Path(r["path"]).stat().st_size < 20:
                raise RuntimeError(f"export {fmt} failed: {r}")
            out.append(fmt)
        return "exported " + ", ".join(out)

    def library():
        assert api.text_for_copy(state["id"], {"timestamps": True}).strip()
        assert api.library_rename(state["id"], "E2E renamed")
        hits = api.library_list("country", "newest")
        assert any(h["id"] == state["id"] for h in hits), "search by spoken words found nothing"
        item = api.library_get(state["id"])
        segs = item["segments"]
        segs[0]["text"] = segs[0]["text"] + " (edited)"
        assert api.save_segments(state["id"], segs, {})["ok"]
        assert "(edited)" in api.library_get(state["id"])["segments"][0]["text"]
        return "rename, search by spoken words, edit and save all work"

    def updates():
        u = api.update_check()
        return "update check returned cleanly: " + json.dumps({k: u.get(k) for k in ("configured", "available", "locked")})

    def downloader_refresh():
        """Real test of the self-healing downloader inside the built program: official source, checksum, hot swap."""
        from clipscript import engines
        before = engines.version()
        res = engines.refresh_downloader(api._settings, force=True)  # noqa: SLF001
        if not res.get("ok"):
            raise RuntimeError(f"refresh failed: {res.get('message')}")
        after = engines.version()
        # the freshly loaded engine must still work: ask it about a tiny local fact (version) and build an options set
        engines.base_opts(api._settings)  # noqa: SLF001
        return f"{res.get('message')}: {before} -> {after} (source: {res.get('source') or 'none needed'})"

    def direct_link():
        """Real test of the direct-file fallback: serve the sample recording on this PC and download it by link."""
        import http.server
        import threading
        from clipscript import engines
        folder = Path(state["file"]).parent

        class H(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=str(folder), **k)

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            out = engines.direct_media(f"http://127.0.0.1:{srv.server_port}/{Path(state['file']).name}",
                                       work / "direct", api._settings, lambda p, e: None)  # noqa: SLF001
            return f"downloaded {out.stat().st_size} bytes as {out.name}"
        finally:
            srv.shutdown()

    def show_probe(r):
        if not r.get("ok"):
            e = r.get("error") or {}
            raise RuntimeError(f"{e.get('code')}: {e.get('title')} | fix: {e.get('fix')} | details: {(e.get('details') or '')[:240]}")
        dur = r.get('duration')
        return f"{r.get('kind')}: {r.get('title')!r} (" + (f"{dur}s" if dur else "length unknown") + ")"

    def site(url):
        def f():
            if not getattr(sys, "frozen", False):
                return show_probe(api.inspect_link(url))
            # In the built program every probe runs in a helper process: a site that makes the downloader hang inside its
            # native code can then be stopped by killing the helper, instead of freezing the whole test run.
            # Output goes to a file (never a pipe) so that a leftover grandchild process cannot keep this call waiting.
            import subprocess
            outf = work / f"probe-{abs(hash(url))}.txt"
            with open(outf, "w", encoding="utf-8") as fh:
                p = subprocess.Popen([sys.executable, "--e2e-probe", url], stdout=fh, stderr=subprocess.STDOUT)  # noqa: S603
                try:
                    p.wait(timeout=90)
                except subprocess.TimeoutExpired:
                    try:
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=20, check=False)  # noqa: S603, S607
                    except (OSError, subprocess.SubprocessError):
                        pass
                    p.kill()
            txt = outf.read_text(encoding="utf-8", errors="replace")
            line = next((x for x in reversed(txt.splitlines()) if x.startswith("E2E-PROBE ")), "")
            if not line:
                raise RuntimeError("the probe helper did not answer (stopped after 90 s or crashed). Where it was stuck: " + txt[-1500:].replace("\n", " / "))
            return show_probe(json.loads(line[len("E2E-PROBE "):]))
        return f

    def link_job(url):
        def go():
            return youtube_job(url)
        return go

    def youtube_job(url="https://www.youtube.com/watch?v=jNQXAC9IVRw"):
        r = api.enqueue_links([{"url": url, "title": "test"}],
                              {"quality": "fast", "lang": "auto", "source": "smart", "extras": {}})
        assert r.get("ok"), r
        j = wait_job(r["ids"][0], 300)
        if j["state"] != "done":
            raise RuntimeError(f"job ended as {j['state']}: {j.get('error')}")
        item = api.library_get(j["item_id"])
        return (f"method={item.get('method')} spoken language={item.get('language')} lines={len(item['segments'])} "
                f"first line: {item['segments'][0]['text'][:70]!r}")

    def live_ai():
        """Only when a Gemini key is provided (GitHub secret GEMINI_API_KEY): real translations and a real voice."""
        from clipscript import secrets_store
        secrets_store.set("key_gemini", os.environ["CLIPSCRIPT_E2E_GEMINI_KEY"])
        rep = Path(os.environ.get("CLIPSCRIPT_E2E_REPORT_DIR") or work)
        rep.mkdir(parents=True, exist_ok=True)
        sample = []
        item = api.library_get(state["id"])
        sample.append("ORIGINAL (English):\n" + "\n".join(x["text"] for x in item["segments"]))
        for code in ("es", "de", "fa", "ar", "fr"):
            r = api.ai_run(state["id"], "translate", {"lang": code, "source_name": "English"})
            if not r.get("ok"):
                raise RuntimeError(f"translation to {code} failed: {r.get('error')}")
            sample.append(f"\nTRANSLATION {code}:\n" + "\n".join(x["text"] for x in r["segments"]))
        (rep / "translation-samples.txt").write_text("\n".join(sample), encoding="utf-8")
        r = api.voice_make(state["id"], "translation:es", "Kore")
        if not r.get("ok"):
            raise RuntimeError(f"voice could not start: {r.get('error')}")
        end = time.time() + 300
        while time.time() < end:
            vt = api.poll()["voice_task"]
            if vt["state"] in ("done", "error"):
                break
            time.sleep(1)
        if vt["state"] != "done":
            raise RuntimeError(f"voice failed: {vt.get('error')}")
        mp3 = Path(api.library_get(state["id"])["folder"]) / f"voice-{r['key']}.mp3"
        if not mp3.exists() or mp3.stat().st_size < 1000:
            raise RuntimeError("voice file is missing or too small")
        shutil.copyfile(mp3, rep / "voice-sample-spanish.mp3")
        return "5 translations + Spanish voice saved to reports (translation-samples.txt, voice-sample-spanish.mp3)"

    def word_timing():
        item = api.library_get(state["id"])
        n = sum(1 for x in item["segments"] if x.get("w"))
        if not n:
            raise RuntimeError("no line has word timings")
        return f"{n} of {len(item['segments'])} lines carry word timings"

    def speakers_real():
        r = api.detect_speakers(state["id"], 0)
        if not r.get("ok"):
            raise RuntimeError(f"{r.get('error')}")
        return f"models downloaded and run; {r['count']} voice(s) found in the one-speaker sample (expected 1)"

    def mic_record():
        from clipscript import recorder
        if not recorder.IS_WIN:
            return "skipped (not Windows)"
        info = api.record_devices()
        names = [d["name"] for d in info["devices"]]
        if not info["supported"]:
            raise RuntimeError("ffmpeg has no DirectShow input")
        if not names:
            return "no audio input device on this PC (a CI machine, normally): listing works, nothing to record"
        r = api.record_start(info["devices"][0]["id"])
        if not r.get("ok"):
            raise RuntimeError(f"{r.get('error')}")
        time.sleep(2.5)
        stt = api.record_state()
        done = api.record_stop(False)
        if not done.get("ok"):
            raise RuntimeError(f"{done.get('error')}")
        size = Path(done["path"]).stat().st_size
        return f"recorded 2.5 s from {names[0]!r}: {size} bytes, level {stt['level']} dB; devices: {names}"

    check("speech model download", model, limit=1000)
    check("sample recording download", sample, limit=120)
    if "file" in state:
        check("transcribe a local file (offline Whisper)", transcribe_file, limit=500)
    if "file" in state:
        check("transcribe a local video (MP4)", transcribe_video, limit=500)
    if "id" in state:
        check("word timings from the real speech model", word_timing, fatal=False)
        check("speaker detection with the real models", speakers_real, fatal=False, limit=420)
        check("exports", exports)
        check("library: copy, rename, search, edit", library)
    if "id" in state and os.environ.get("CLIPSCRIPT_E2E_GEMINI_KEY", "").strip():
        check("real AI: translations in 5 languages + natural voice (Gemini)", live_ai, fatal=False, limit=500)
    else:
        lines.append(f"{stamp()} SKIP real AI test (no GEMINI_API_KEY secret set)")
    check("microphone: list inputs and record 2 seconds", mic_record, fatal=False, limit=90)
    check("update check (reaches the update server; no update yet is fine)", updates, fatal=False)
    if "file" in state:
        check("direct file link download (fallback tool)", direct_link, fatal=False)
    check("downloader refresh from official sources (PyPI / GitHub)", downloader_refresh, fatal=False, limit=240)
    for name, url in (("YouTube", "https://www.youtube.com/watch?v=jNQXAC9IVRw"),
                      ("Instagram", "https://www.instagram.com/p/aye83DjauH/"),
                      ("TikTok", "https://www.tiktok.com/@scout2015/video/6718335390845095173"),
                      ("X", "https://twitter.com/freethenipple/status/643211948184596480")):
        check(f"site probe: {name}", site(url), fatal=False, limit=120)
    check("site job: YouTube link to transcript", youtube_job, fatal=False, limit=360)
    for u in [x.strip() for x in os.environ.get("CLIPSCRIPT_E2E_URLS", "").replace(",", " ").split() if x.strip()]:
        check(f"your link, check: {u}", site(u), fatal=False, limit=120)
        check(f"your link, full transcript: {u}", link_job(u), fatal=False, limit=360)
    try:
        api.shutdown()
    except Exception:  # noqa: BLE001
        pass
    final = "\nE2E PASSED (core)" if fatal_ok else "\nE2E FAILED"
    save_progress(final)
    print("\n".join(lines) + final)
    sys.stdout.flush()
    return 0 if fatal_ok else 1


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return _selftest()
    if "--e2e-probe" in args:                      # helper process used by --e2e (see site() there)
        import faulthandler
        faulthandler.dump_traceback_later(70, exit=True)    # if it freezes, write down exactly where, then stop (reaches the parent's file)
        clipscript_boot.activate_components()
        from clipscript.api import Api
        res = Api().inspect_link(args[args.index("--e2e-probe") + 1])
        print("E2E-PROBE " + json.dumps(res, default=str), flush=True)
        os._exit(0)
    if "--e2e" in args:
        code = _e2e()
        sys.stdout.flush()
        os._exit(code)   # hard exit: a step that timed out may still have a thread or helper program running
    clipscript_boot.activate_components()
    if "--overlay-probe" in args:
        import clipscript.version
        print(clipscript.version.__version__)
        return 0

    from clipscript import log, paths, winutil
    logger = log.setup()
    logger.info("starting (args=%s)", args)

    files = [a for a in args if not a.startswith("--") and Path(a).is_file()]
    if not winutil.single_instance(wait=15 if "--restarted" in args else 0):
        from clipscript import inbox
        if files and inbox.drop(files):                      # right-click > "Transcribe with Clipscript" while it is open
            winutil.focus_existing_window()
            return 0
        winutil.focus_existing_window()
        winutil.message_box("Clipscript", "Clipscript is already running. Look for it in your taskbar.")
        return 0
    if files:
        from clipscript import inbox
        inbox.drop(files)                                    # the running copy (this one) queues them as soon as it is up
    winutil.set_app_id()

    try:
        import webview
        from clipscript.api import Api
        from clipscript.settings import Settings
        api = Api()
        win = Settings().get("window") or {}
        kwargs = {}
        if win.get("x") is not None and -20 <= win["x"] < 8000 and -20 <= (win.get("y") or 0) < 5000:
            kwargs.update(x=win["x"], y=win["y"])
        window = webview.create_window(
            "Clipscript", url=str(paths.ui_dir() / "index.html"), js_api=api,
            width=max(760, int(win.get("w") or 1180)), height=max(560, int(win.get("h") or 780)),
            min_size=(760, 560), background_color="#070a1c", text_select=True, **kwargs)
        api._set_window(window)  # noqa: SLF001

        def on_closing():
            if api._jobs.running():  # noqa: SLF001
                try:
                    return bool(window.create_confirmation_dialog(
                        "Clipscript", "A job is still running. Quit and cancel it?"))
                except Exception:  # noqa: BLE001
                    return True
            return True

        def on_resized(w, h):
            api.window_state(w, h, None, None, False)

        def on_loaded():
            try:
                from webview.dom import DOMEventHandler

                def on_drop(e):
                    files = (e.get("dataTransfer") or {}).get("files", [])
                    api._files_dropped([f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")])  # noqa: SLF001

                window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
            except Exception as e:  # noqa: BLE001
                logger.info("drag and drop for files not available: %s", e)

        for ev, fn in (("closing", on_closing), ("resized", on_resized), ("loaded", on_loaded)):
            try:
                getattr(window.events, ev).__iadd__(fn)
            except Exception as e:  # noqa: BLE001
                logger.info("window event %s not available: %s", ev, e)
        webview.start(debug=os.environ.get("CLIPSCRIPT_DEBUG") == "1", storage_path=str(paths.data_dir() / "webview"),
                      private_mode=False)
        api.shutdown()
        return 0
    except Exception as e:  # noqa: BLE001
        logger.error("fatal: %s\n%s", e, traceback.format_exc())
        winutil.message_box(
            "Clipscript could not start",
            f"{e}\n\nIf this mentions WebView2, install the free Microsoft Edge WebView2 Runtime:\n{WEBVIEW2_URL}\n\n"
            f"Details were saved to:\n{paths.logs_dir() / 'app.log'}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

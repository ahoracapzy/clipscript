"""The Library: one folder per transcript under the output directory."""
from __future__ import annotations

import json
import re
import shutil
import threading
import uuid
from pathlib import Path

from . import formats
from .util import atomic_write, now_iso, read_json, safe_name, write_json

AI_TEXT = ("summary", "simple", "points")


class Library:
    def __init__(self, settings):
        self.settings = settings
        self._cache: dict[str, tuple[float, str]] = {}
        self._lock = threading.RLock()

    # ----- locations -----
    def root(self) -> Path:
        d = self.settings.output_dir()
        d.mkdir(parents=True, exist_ok=True)
        return d

    def path_of(self, item_id: str) -> Path | None:
        if not item_id or item_id != Path(item_id).name or item_id.startswith("."):
            return None
        p = self.root() / item_id
        try:
            if p.is_dir() and p.resolve().parent == self.root().resolve():
                return p
        except OSError:
            pass
        return None

    def new_folder(self, title: str, source: str) -> Path:
        base = safe_name(title)
        cand, n = base, 2
        while (self.root() / cand).exists():
            meta = read_json(self.root() / cand / "meta.json") or {}
            if source and meta.get("source") == source:
                return self.root() / cand
            cand = f"{base} ({n})"
            n += 1
        p = self.root() / cand
        p.mkdir(parents=True)
        return p

    # ----- writing -----
    def write_transcript(self, folder: Path, meta: dict, segs: list[dict], speakers: dict | None = None) -> dict:
        segs = formats.clean(segs)
        old = read_json(folder / "meta.json", {}) or {}
        m = {**old, **meta}
        m.setdefault("id", folder.name)
        m.setdefault("created", now_iso())
        m["updated"] = now_iso()
        m["words"] = sum(len(s["text"].split()) for s in segs)
        if segs:
            m.setdefault("duration", segs[-1]["end"])
        write_json(folder / "segments.json", {"version": 1, "language": m.get("language", ""),
                                              "method": m.get("method", ""), "segments": segs,
                                              "speakers": speakers or {}})
        self._derive(folder, segs, speakers or {})
        write_json(folder / "meta.json", m)
        return m

    def _derive(self, folder: Path, segs, speakers) -> None:
        atomic_write(folder / "transcript.txt", formats.to_text(segs, False, speakers))
        atomic_write(folder / "subtitles.srt", formats.to_srt(segs, speakers))
        atomic_write(folder / "subtitles.vtt", formats.to_vtt(segs, speakers))

    def save_edits(self, item_id: str, segs, speakers) -> bool:
        p = self.path_of(item_id)
        if not p:
            return False
        meta = read_json(p / "meta.json", {}) or {}
        self.write_transcript(p, meta, segs, speakers)
        self._cache.pop(str(p), None)
        return True

    def save_ai(self, item_id: str, key: str, content) -> bool:
        p = self.path_of(item_id)
        if not p:
            return False
        d = p / "ai"
        d.mkdir(exist_ok=True)
        if key in AI_TEXT:
            atomic_write(d / f"{key}.md", content)
        elif key == "chapters":
            write_json(d / "chapters.json", content)
        elif key == "chat":
            write_json(d / "chat.json", content)
        elif key.startswith("post:"):
            kind = re.sub(r"[^a-z]", "", key[5:])
            atomic_write(d / f"post.{kind}.md", content)
        elif key.startswith("translation:"):
            code = re.sub(r"[^A-Za-z\-]", "", key[12:])[:10]
            td = p / "translations"
            td.mkdir(exist_ok=True)
            write_json(td / f"{code}.json", {"language": code, "segments": content})
            atomic_write(td / f"{code}.srt", formats.to_srt(content))
            atomic_write(td / f"{code}.vtt", formats.to_vtt(content))
            atomic_write(td / f"{code}.txt", formats.to_text(content))
        else:
            return False
        return True

    def delete_ai(self, item_id: str, key: str) -> None:
        p = self.path_of(item_id)
        if not p:
            return
        for f in ([p / "ai" / f"{key}.md", p / "ai" / "chapters.json"] if key in (*AI_TEXT, "chapters") else []):
            if f.name.startswith(key):
                f.unlink(missing_ok=True)

    def rename(self, item_id: str, title: str) -> bool:
        p = self.path_of(item_id)
        title = (title or "").strip()[:200]
        if not p or not title:
            return False
        meta = read_json(p / "meta.json", {}) or {}
        meta["title"] = title
        write_json(p / "meta.json", meta)
        return True

    def set_starred(self, item_id: str, value: bool) -> bool:
        p = self.path_of(item_id)
        if not p or not (p / "meta.json").exists():
            return False
        meta = read_json(p / "meta.json", {}) or {}
        meta["starred"] = bool(value)
        write_json(p / "meta.json", meta)
        return True

    def export_zip(self, item_ids: list[str], fmt: str, dest: Path, lang: str = "") -> int:
        """Put one export of every listed item into a single ZIP file. Returns how many items were added."""
        import zipfile
        n, used = 0, set()
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for iid in item_ids[:1000]:
                    try:
                        f = self.export(iid, fmt, lang if lang else "", True, True)
                    except Exception:  # noqa: BLE001 - one broken item must not stop the others
                        continue
                    name = f.name
                    k = 2
                    while name.lower() in used:
                        name = f"{f.stem} ({k}){f.suffix}"
                        k += 1
                    used.add(name.lower())
                    z.write(f, name)
                    n += 1
            if n:
                import os
                os.replace(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
        return n

    def delete(self, item_id: str) -> bool:
        p = self.path_of(item_id)
        if not p or not (p / "meta.json").exists():
            return False
        shutil.rmtree(p, ignore_errors=True)
        self._cache.pop(str(p), None)
        return True

    # ----- reading -----
    def _extras(self, p: Path) -> list[str]:
        have = [k for k in AI_TEXT if (p / "ai" / f"{k}.md").exists()]
        if (p / "ai" / "chapters.json").exists():
            have.append("chapters")
        if list((p / "ai").glob("post.*.md")) if (p / "ai").is_dir() else []:
            have.append("posts")
        if list((p / "translations").glob("*.json")) if (p / "translations").is_dir() else []:
            have.append("translation")
        return have

    def _summary_of(self, p: Path, meta: dict) -> dict:
        audio = next((n for n in ("audio.mp3",) if (p / n).exists()), "")
        return {"id": p.name, "title": meta.get("title") or p.name, "uploader": meta.get("uploader", ""),
                "url": meta.get("url", ""), "platform": meta.get("platform", ""), "duration": meta.get("duration", 0),
                "language": meta.get("language", ""), "method": meta.get("method", ""),
                "created": meta.get("created", ""), "updated": meta.get("updated", ""),
                "thumb": meta.get("thumbnail", "") if (p / meta.get("thumbnail", "_")).exists() else "",
                "has_audio": bool(audio), "words": meta.get("words", 0), "extras": self._extras(p),
                "starred": bool(meta.get("starred", False))}

    def _text_of(self, p: Path) -> str:
        seg = p / "segments.json"
        try:
            mt = seg.stat().st_mtime
        except OSError:
            return ""
        with self._lock:
            hit = self._cache.get(str(p))
            if hit and hit[0] == mt:
                return hit[1]
            t = ""
            try:
                t = (p / "transcript.txt").read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
            self._cache[str(p)] = (mt, t)
            return t

    def list(self, query: str = "", sort: str = "newest", starred_only: bool = False) -> list[dict]:
        items = []
        q = (query or "").strip().lower()
        for p in self.root().iterdir():
            if not p.is_dir() or p.name.startswith("."):
                continue
            meta = read_json(p / "meta.json")
            if not meta or not (p / "segments.json").exists():
                continue
            it = self._summary_of(p, meta)
            if starred_only and not it["starred"]:
                continue
            if q:
                hay = f"{it['title']} {it['uploader']}".lower()
                text = self._text_of(p)
                low = text.lower()
                pos = low.find(q)
                if q not in hay and pos < 0:
                    continue
                if pos >= 0:
                    a = max(0, pos - 50)
                    it["snippet"] = ("..." if a else "") + text[a:pos + len(q) + 90].replace("\n", " ") + "..."
            items.append(it)
        key = {"newest": lambda x: x["created"], "title": lambda x: x["title"].lower(),
               "duration": lambda x: x["duration"] or 0}.get(sort, lambda x: x["created"])
        items.sort(key=key, reverse=sort in ("newest", "duration"))
        return items

    def get(self, item_id: str) -> dict | None:
        p = self.path_of(item_id)
        if not p:
            return None
        meta = read_json(p / "meta.json")
        data = read_json(p / "segments.json")
        if not meta or not data:
            return None
        ai: dict = {}
        for k in AI_TEXT:
            f = p / "ai" / f"{k}.md"
            if f.exists():
                ai[k] = f.read_text(encoding="utf-8")
        ch = read_json(p / "ai" / "chapters.json")
        if ch:
            ai["chapters"] = ch
        posts = {}
        if (p / "ai").is_dir():
            for f in (p / "ai").glob("post.*.md"):
                posts[f.name[5:-3]] = f.read_text(encoding="utf-8")
        ai["posts"] = posts
        tr = {}
        if (p / "translations").is_dir():
            for f in (p / "translations").glob("*.json"):
                d = read_json(f)
                if d:
                    tr[f.stem] = d.get("segments", [])
        ai["translations"] = tr
        ai["chat"] = read_json(p / "ai" / "chat.json", []) or []
        out = self._summary_of(p, meta)
        out.update({"meta": meta, "segments": data.get("segments", []), "speakers": data.get("speakers", {}),
                    "ai": ai, "folder": str(p)})
        return out

    # ----- export -----
    def export(self, item_id: str, fmt: str, lang: str = "", timestamps: bool = True, speakers: bool = True) -> Path:
        item = self.get(item_id)
        if not item:
            raise FileNotFoundError(item_id)
        p = Path(item["folder"])
        segs = item["segments"]
        if lang and lang in item["ai"]["translations"]:
            segs = item["ai"]["translations"][lang]
        spk = item["speakers"] if speakers else {}
        if not speakers:
            segs = [dict(s, speaker=None) for s in segs]
        out_dir = p / "exports"
        out_dir.mkdir(exist_ok=True)
        stem = safe_name(item["title"]) + (f".{lang}" if lang else "")
        dest = out_dir / f"{stem}.{fmt}"
        ai = item["ai"]
        if fmt == "txt":
            atomic_write(dest, formats.to_text(segs, timestamps, spk))
        elif fmt == "srt":
            atomic_write(dest, formats.to_srt(segs, spk))
        elif fmt == "vtt":
            atomic_write(dest, formats.to_vtt(segs, spk))
        elif fmt == "md":
            atomic_write(dest, formats.to_markdown(item["meta"], segs, ai, spk))
        elif fmt == "json":
            atomic_write(dest, json.dumps({"meta": item["meta"], "segments": segs, "speakers": spk},
                                          ensure_ascii=False, indent=2))
        elif fmt == "csv":
            atomic_write(dest, b"\xef\xbb\xbf" + formats.to_csv(segs, spk).encode("utf-8"))
        elif fmt == "html":
            atomic_write(dest, formats.to_html(item["meta"], segs, ai, spk, timestamps))
        elif fmt == "docx":
            formats.to_docx(dest, item["meta"], segs, ai, spk, timestamps)
        else:
            raise ValueError("Unknown format")
        return dest

    def text_for_copy(self, item_id: str, lang: str = "", timestamps: bool = False, speakers: bool = True) -> str:
        item = self.get(item_id)
        if not item:
            return ""
        segs = item["segments"]
        if lang and lang in item["ai"]["translations"]:
            segs = item["ai"]["translations"][lang]
        return formats.to_text(segs, timestamps, item["speakers"] if speakers else {})


def new_id() -> str:
    return uuid.uuid4().hex[:10]

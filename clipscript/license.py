"""Clipscript Pro: offline license keys and the signed payment page.

A license key is a short text you send to a buyer:   CS1.<payload>.<signature>
  * payload   = JSON (id, holder, plan, issued, optional expiry), base64url
  * signature = Ed25519 signature made with YOUR private key (the same one that signs updates, with a different prefix so a
                signed update can never be mistaken for a license). The app checks it with the public keys built into it.
So the key works with no server, no account and no internet. Nothing in the app can create a valid key.

The payment page (price, wallet addresses, contact) is a second signed file, pay.json, kept on your update server.
Changing an address means signing a new file with your private key and uploading it: users get it the next time they open
the Pro screen, and a copy with a wrong signature is ignored, so nobody can swap your wallet address on the way.

Honest limit: Clipscript is open source, so a technical person can remove the check from their own copy. The key is for
everyone else: it unlocks Pro in the official app and shows that the purchase is real.
"""
from __future__ import annotations

import base64
import json
import time
import urllib.request
from datetime import date

from . import log, paths
from .errors import FriendlyError

LICENSE_PREFIX = b"clipscript-license-v1\n"
PAY_PREFIX = b"clipscript-pay-v1\n"
PRO_FEATURES = ("bilingual", "redact", "clip", "minutes", "batch_ai", "dictate_ai")
FREE_NOTE = "Everything else in Clipscript stays free."


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _keys() -> list[str]:
    try:
        import clipscript_update_config as c
        return list(getattr(c, "PUBLIC_KEYS", []))
    except Exception:  # noqa: BLE001
        return []


def _verify(data: bytes, sig: bytes, keys: list[str]) -> bool:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    for k in keys:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(k)).verify(sig, data)
            return True
        except (InvalidSignature, ValueError):
            continue
    return False


# ---------------------------------------------------------------- keys
def make_key(payload: dict, private_b64: str) -> str:
    """Used by tools/make-license.py on YOUR PC (never inside the app)."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sig = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64)).sign(LICENSE_PREFIX + body)
    return "CS1." + _b64u(body) + "." + _b64u(sig)


def parse_key(key: str, keys: list[str] | None = None, today: date | None = None, revoked=()) -> dict:
    """Returns {"ok": True, **payload} or {"ok": False, "reason": ...}. Never raises."""
    try:
        key = "".join((key or "").split())
        head, body, sig = key.split(".")
        if head != "CS1":
            return {"ok": False, "reason": "format"}
        raw = _unb64u(body)
        if not _verify(LICENSE_PREFIX + raw, _unb64u(sig), keys if keys is not None else _keys()):
            return {"ok": False, "reason": "signature"}
        p = json.loads(raw)
        if not isinstance(p, dict) or p.get("v") != 1:
            return {"ok": False, "reason": "format"}
        exp = p.get("exp")
        if exp and date.fromisoformat(str(exp)) < (today or date.today()):
            return {"ok": False, "reason": "expired", **{k: p.get(k) for k in ("holder", "exp")}}
        if p.get("id") in set(revoked or ()):
            return {"ok": False, "reason": "revoked", "holder": p.get("holder")}
        return {"ok": True, **p}
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "format"}


# ---------------------------------------------------------------- the app side
class License:
    def __init__(self, keys: list[str] | None = None):
        self._keys = keys
        self._file = paths.data_dir() / "license.key"

    def _revoked(self) -> list[str]:
        return list(self.pay().get("revoked") or [])

    def status(self) -> dict:
        try:
            key = self._file.read_text(encoding="utf-8").strip()
        except OSError:
            return {"pro": False, "reason": "none"}
        r = parse_key(key, self._keys, revoked=self._revoked())
        if not r["ok"]:
            return {"pro": False, "reason": r.get("reason", "format"), "holder": r.get("holder") or ""}
        return {"pro": True, "reason": "", "holder": r.get("holder", ""), "plan": r.get("plan", "pro"),
                "id": r.get("id", ""), "expires": r.get("exp") or "", "features": list(PRO_FEATURES)}

    def activate(self, key: str) -> dict:
        r = parse_key(key, self._keys, revoked=self._revoked())
        if not r["ok"]:
            return {"ok": False, "reason": r.get("reason", "format")}
        self._file.write_text("".join(key.split()), encoding="utf-8")
        return {"ok": True, **self.status()}

    def deactivate(self) -> None:
        self._file.unlink(missing_ok=True)

    def is_pro(self) -> bool:
        return bool(self.status().get("pro"))

    def require(self, feature: str) -> None:
        if feature in PRO_FEATURES and not self.is_pro():
            raise FriendlyError("pro_required", details=feature)

    # ----- signed payment page -----
    def pay(self) -> dict:
        """The cached, signature-checked payment page ({} when there is none yet)."""
        try:
            raw = (paths.data_dir() / "pay.json").read_bytes()
            sig = _unb64u((paths.data_dir() / "pay.json.sig").read_text().strip())
            if _verify(PAY_PREFIX + raw, sig, self._keys if self._keys is not None else _keys()):
                return json.loads(raw)
        except Exception:  # noqa: BLE001
            pass
        return {}

    def refresh_pay(self, urls: list[str], proxy: str = "", timeout: int = 15) -> dict:
        """Download pay.json + pay.json.sig from the update server(s); keep it only if the signature is valid."""
        keys = self._keys if self._keys is not None else _keys()
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy and not proxy.startswith("socks") else []
        opener = urllib.request.build_opener(*handlers)
        for base in urls:
            base = base if base.endswith("/") else base + "/"
            if not base.startswith("https://") and not base.startswith("http://127.0.0.1"):
                continue
            try:
                def get(name):
                    req = urllib.request.Request(base + name, headers={"User-Agent": "Clipscript-pay"})
                    with opener.open(req, timeout=timeout) as r:
                        return r.read(200_000)
                raw, sig = get("pay.json"), get("pay.json.sig")
                if not _verify(PAY_PREFIX + raw, _unb64u(sig.decode().strip()), keys):
                    log.get().info("pay.json from %s has a bad signature; ignored", base)
                    continue
                info = json.loads(raw)
                if not isinstance(info, dict):
                    continue
                if str(info.get("updated", "")) < str(self.pay().get("updated", "")):
                    log.get().info("pay.json from %s is older than the saved one; ignored", base)
                    continue                          # an old signed copy must not bring back an old address or un-cancel a key
                (paths.data_dir() / "pay.json").write_bytes(raw)
                (paths.data_dir() / "pay.json.sig").write_bytes(sig)
                return info
            except Exception as e:  # noqa: BLE001
                log.get().info("pay.json fetch failed (%s): %s", base, e)
        return self.pay()


def sign_pay(info: dict, private_b64: str) -> tuple[bytes, str]:
    """Used by tools/pay.py on YOUR PC. Returns (pay.json bytes, signature text)."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    info = dict(info, updated=time.strftime("%Y-%m-%d"))
    raw = json.dumps(info, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    sig = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64)).sign(PAY_PREFIX + raw)
    return raw, _b64u(sig)

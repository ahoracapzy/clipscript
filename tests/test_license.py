"""Pro licence keys and the signed payment page."""
import http.server
import json
import threading
from datetime import date, timedelta

import pytest

from clipscript import license as lic
from clipscript.errors import FriendlyError

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import release  # noqa: E402


@pytest.fixture()
def keys(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPSCRIPT_DATA_DIR", str(tmp_path / "data"))
    priv, pub = release.make_keypair()
    other_priv, other_pub = release.make_keypair()
    return {"priv": priv, "pub": pub, "other_priv": other_priv, "other_pub": other_pub}


def make(keys, **kw):
    p = {"v": 1, "id": "abc123", "holder": "buyer@example.com", "plan": "pro", "issued": "2026-12-02"}
    p.update(kw)
    return lic.make_key(p, keys["priv"])


def test_valid_key_unlocks_pro(keys):
    L = lic.License([keys["pub"]])
    assert not L.is_pro() and L.status()["reason"] == "none"
    r = L.activate(make(keys))
    assert r["ok"] and r["pro"] and r["holder"] == "buyer@example.com"
    assert L.is_pro()
    L.require("clip")                              # no error
    L.deactivate()
    with pytest.raises(FriendlyError) as e:
        L.require("clip")
    assert e.value.code == "pro_required"


def test_key_survives_spaces_and_line_breaks(keys):
    k = make(keys)
    L = lic.License([keys["pub"]])
    assert L.activate("  " + k[:20] + "\n" + k[20:] + " \n")["ok"]


def test_wrong_signature_tampering_and_garbage_are_refused(keys):
    L = lic.License([keys["pub"]])
    foreign = lic.make_key({"v": 1, "id": "x", "holder": "h"}, keys["other_priv"])
    assert L.activate(foreign) == {"ok": False, "reason": "signature"}
    good = make(keys)
    head, body, sig = good.split(".")
    forged = lic._b64u(json.dumps({"v": 1, "id": "abc123", "holder": "me", "plan": "pro"}, separators=(",", ":"), sort_keys=True).encode())
    assert L.activate(f"{head}.{forged}.{sig}")["reason"] == "signature"
    for junk in ("", "hello", "CS1.a.b", "CS2." + body + "." + sig, None):
        assert not L.activate(junk)["ok"]
    assert not L.is_pro()


def test_expiry_and_revocation(keys):
    old = make(keys, exp=(date.today() - timedelta(days=1)).isoformat())
    assert lic.parse_key(old, [keys["pub"]])["reason"] == "expired"
    ok = make(keys, exp=(date.today() + timedelta(days=30)).isoformat())
    assert lic.parse_key(ok, [keys["pub"]])["ok"]
    assert lic.parse_key(make(keys), [keys["pub"]], revoked=["abc123"])["reason"] == "revoked"


def test_an_update_signature_cannot_be_used_as_a_license(keys):
    body = json.dumps({"v": 1, "id": "u", "holder": "x"}, separators=(",", ":"), sort_keys=True).encode()
    sig = release.sign_bytes(body, keys["priv"])             # signed like a manifest: no license prefix
    key = "CS1." + lic._b64u(body) + "." + lic._b64u(__import__("base64").b64decode(sig))
    assert lic.parse_key(key, [keys["pub"]])["reason"] == "signature"


def serve(files):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.lstrip("/")
            if name in files:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(files[name])
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_signed_payment_page_is_cached_and_a_forged_one_is_ignored(keys):
    info = {"price_usd": 24, "coins": [{"coin": "USDT", "network": "TRC20", "address": "T" + "a" * 33}], "revoked": ["zzz"]}
    raw, sig = lic.sign_pay(info, keys["priv"])
    good = serve({"pay.json": raw, "pay.json.sig": sig.encode()})
    L = lic.License([keys["pub"]])
    try:
        got = L.refresh_pay([f"http://127.0.0.1:{good.server_port}/"])
        assert got["price_usd"] == 24 and got["coins"][0]["address"].startswith("T")
        assert L.pay()["price_usd"] == 24 and L.pay()["revoked"] == ["zzz"]
    finally:
        good.shutdown()
    # an attacker's server with its own key: nothing changes, the cached signed copy stays
    evil_raw, evil_sig = lic.sign_pay(dict(info, coins=[{"coin": "USDT", "network": "TRC20", "address": "T" + "e" * 33}]), keys["other_priv"])
    bad = serve({"pay.json": evil_raw, "pay.json.sig": evil_sig.encode()})
    try:
        got = L.refresh_pay([f"http://127.0.0.1:{bad.server_port}/"])
        assert got["coins"][0]["address"] == "T" + "a" * 33
    finally:
        bad.shutdown()


def test_revoked_id_from_pay_page_locks_the_key(keys):
    L = lic.License([keys["pub"]])
    assert L.activate(make(keys))["ok"]
    raw, sig = lic.sign_pay({"price_usd": 24, "coins": [], "revoked": ["abc123"]}, keys["priv"])
    srv = serve({"pay.json": raw, "pay.json.sig": sig.encode()})
    try:
        L.refresh_pay([f"http://127.0.0.1:{srv.server_port}/"])
    finally:
        srv.shutdown()
    assert not L.is_pro() and L.status()["reason"] == "revoked"


def test_pay_tool_catches_wallet_typos():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import importlib
    pay = importlib.import_module("pay")
    good = {"price_usd": 24, "coins": [{"coin": "USDT", "network": "TRC20 (Tron)", "address": "TXYZ" + "a" * 30}]}
    assert pay.validate(good) == []
    assert pay.validate({"price_usd": 24, "coins": [{"coin": "USDT", "network": "TRC20", "address": "0xabc"}]})
    assert pay.validate({"price_usd": 24, "coins": [{"coin": "USDT", "network": "BEP20", "address": "PUT-YOUR-WALLET-ADDRESS-HERE"}]})
    assert pay.validate({"price_usd": 0, "coins": []})


def test_an_older_signed_payment_page_cannot_replace_a_newer_one(keys, monkeypatch):
    L = lic.License([keys["pub"]])
    new_raw, new_sig = lic.sign_pay({"price_usd": 30, "coins": [], "revoked": ["abc"]}, keys["priv"])
    import json as _j
    old_raw = _j.dumps({"price_usd": 10, "coins": [], "revoked": [], "updated": "2020-01-01"}, sort_keys=True, indent=2).encode()
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    import base64
    old_sig = lic._b64u(Ed25519PrivateKey.from_private_bytes(base64.b64decode(keys["priv"])).sign(lic.PAY_PREFIX + old_raw))
    a = serve({"pay.json": new_raw, "pay.json.sig": new_sig.encode()})
    b = serve({"pay.json": old_raw, "pay.json.sig": old_sig.encode()})
    try:
        L.refresh_pay([f"http://127.0.0.1:{a.server_port}/"])
        L.refresh_pay([f"http://127.0.0.1:{b.server_port}/"])
    finally:
        a.shutdown()
        b.shutdown()
    assert L.pay()["price_usd"] == 30 and L.pay()["revoked"] == ["abc"]

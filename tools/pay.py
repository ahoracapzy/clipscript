#!/usr/bin/env python3
"""Sign and publish the Clipscript Pro payment page (prices, wallet addresses, contact). Run on YOUR PC.

    1. copy tools/pay.example.json to ~/.clipscript-keys/pay.json and put your real addresses in it
    2. python tools/pay.py publish            (signs it and uploads to your update server, same as send-update.sh)
       python tools/pay.py publish --no-upload   (only signs; files appear in release/pay/)

To change an address later: edit the file, run the same command. App users see the new address the next time they open
the Pro screen. An address that is not signed by your key is ignored by the app, so nobody can swap it on the way.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import release  # noqa: E402
from clipscript import license as lic  # noqa: E402

CHECKS = {   # a quick typo check, not a guarantee: always send a tiny test amount first
    "TRC20": re.compile(r"^T[1-9A-HJ-NP-Za-km-z]{33}$"),
    "BEP20": re.compile(r"^0x[0-9a-fA-F]{40}$"), "ERC20": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "BTC": re.compile(r"^(bc1|[13])[a-zA-HJ-NP-Z0-9]{25,60}$"),
}


def validate(info: dict) -> list[str]:
    problems = []
    if not info.get("coins"):
        problems.append("no coins listed")
    for c in info.get("coins", []):
        addr, net = str(c.get("address", "")), str(c.get("network", "")).upper()
        if "PUT-YOUR" in addr or not addr:
            problems.append(f"{c.get('coin')} {net}: address is empty")
            continue
        for key, rx in CHECKS.items():
            if key in net or key == str(c.get("coin", "")).upper():
                if not rx.match(addr):
                    problems.append(f"{c.get('coin')} {net}: the address does not look like a {key} address")
                break
    if not isinstance(info.get("price_usd"), (int, float)) or info["price_usd"] <= 0:
        problems.append("price_usd must be a number")
    return problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["publish"])
    ap.add_argument("--file", default=str(release.KEY_DIR / "pay.json"))
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--target", default="clipscript-vps:/var/www/updates/clipscript/")
    a = ap.parse_args()
    src = Path(a.file)
    if not src.exists():
        sys.exit(f"{src} not found. Copy tools/pay.example.json there and fill in your addresses.")
    info = json.loads(src.read_text(encoding="utf-8"))
    bad = validate(info)
    if bad:
        sys.exit("Fix these first:\n  - " + "\n  - ".join(bad))
    raw, sig = lic.sign_pay(info, release.load_private())
    out = ROOT / "release" / "pay"
    out.mkdir(parents=True, exist_ok=True)
    (out / "pay.json").write_bytes(raw)
    (out / "pay.json.sig").write_text(sig)
    print("Signed. Addresses in this file:")
    for c in info["coins"]:
        print(f"  {c['coin']:5} {c.get('network', ''):26} {c['address']}")
    if a.no_upload:
        print("Files are in", out)
        return
    subprocess.run(["scp", str(out / "pay.json"), str(out / "pay.json.sig"), a.target], check=True)
    print("Uploaded. The app shows the new page the next time someone opens Settings > Pro.")


if __name__ == "__main__":
    main()

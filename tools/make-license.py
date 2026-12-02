#!/usr/bin/env python3
"""Make a Clipscript Pro license key for a buyer (run on YOUR PC; the private key never leaves it).

    python tools/make-license.py --holder "buyer@example.com"                 # lifetime key
    python tools/make-license.py --holder "buyer@example.com" --days 365      # expires after one year

Send the printed key to the buyer. They paste it in Clipscript > Settings > Pro. Every key is also appended to
~/.clipscript-keys/licenses.csv so you can see who has one (and revoke it later in pay.json: see tools/pay.py).
"""
import argparse
import sys
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import release  # noqa: E402
from clipscript import license as lic  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--holder", required=True, help="who it is for: an email, a name or a Telegram handle")
    ap.add_argument("--days", type=int, default=0, help="0 = never expires")
    ap.add_argument("--plan", default="pro")
    a = ap.parse_args()
    payload = {"v": 1, "id": uuid.uuid4().hex[:10], "holder": a.holder.strip().replace(chr(34), chr(39))[:80], "plan": a.plan,
               "issued": date.today().isoformat()}
    if a.days > 0:
        payload["exp"] = (date.today() + timedelta(days=a.days)).isoformat()
    key = lic.make_key(payload, release.load_private())
    check = lic.parse_key(key, [release.public_of(release.load_private())])
    if not check["ok"]:
        sys.exit("Internal check failed: " + str(check))
    log = release.KEY_DIR / "licenses.csv"
    with open(log, "a", encoding="utf-8") as f:
        f.write(f'{payload["id"]},{payload["issued"]},{payload.get("exp", "")},"{payload["holder"]}"\n')
    print("\nLicense key for", payload["holder"], "(id " + payload["id"] + "):\n")
    print(key)
    print("\nSend this key to the buyer. They paste it in Clipscript > Settings > Pro.")


if __name__ == "__main__":
    main()

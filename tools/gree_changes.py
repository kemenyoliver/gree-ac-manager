"""List state changes from the log (e.g. to test an app timer).
Állapotváltozások listázása a naplóból (pl. app-időzítő teszthez).

    .venv\\Scripts\\python.exe tools/gree_changes.py            # last 6 hours / utolsó 6 óra
    .venv\\Scripts\\python.exe tools/gree_changes.py --hours 24
"""

import argparse
import sqlite3
import sys
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C  # noqa: E402

FIELDS = ["pow", "mode", "settem", "wdspd", "swupdn", "swinglfrig", "health", "lig", "quiet", "tur", "swhslp"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=6)
    a = ap.parse_args()
    db = sqlite3.connect(C.DB_PATH)
    db.row_factory = sqlite3.Row
    rows = db.execute(
        "SELECT * FROM readings WHERE ok=1 AND ts_utc >= strftime('%Y-%m-%dT%H:%M:%S','now',?) ORDER BY room, ts_utc",
        (f"-{a.hours} hours",),
    )
    prev = {}
    for r in rows:
        p = prev.get(r["room"])
        if p is not None:
            diff = [f"{f}: {p[f]} -> {r[f]}" for f in FIELDS if p[f] != r[f]]
            if diff:
                t = datetime.fromisoformat(r["ts_utc"]).replace(tzinfo=timezone.utc).astimezone(C.LOCAL_TZ)
                print(f"{t:%Y-%m-%d %H:%M}  {r['room']:8s}  " + ", ".join(diff))
        prev[r["room"]] = r


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    main()

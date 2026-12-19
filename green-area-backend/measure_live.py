"""Time the live API the way a tester meets it, and leave the results cached.

For one province (and optionally one district) and year, calls every data endpoint
the admin "ความพร้อมของข้อมูล" page knows (cache_status.DATASETS) on the deployed
backend, twice:
  pass 1  whatever state the cache is in: a missing or stale row is computed now on
          Earth Engine (this WRITES the result to the live database, as a user would)
  pass 2  straight after, so every row is cached: this is the cache-hit time
Prints a table and writes a CSV, usable as evidence for the response-time
requirement (cache within 2 s, recompute within 60 s).

Unlike prefetch_cache.py (in-process TestClient on this machine), this goes over the
network to Render, so the times include what the tester's browser waits for.

Needs a logged-in user's access token (any role): sign in on the site, DevTools →
Application → Local Storage → the sb-...-auth-token entry → access_token. Pass it in
the environment, never on the command line:
    set GREENLENS_TOKEN=<token>          (PowerShell: $env:GREENLENS_TOKEN = "<token>")
    cd green-area-backend
    python -X utf8 measure_live.py --province "Bangkok Metropolis" --district NongChok --year 2025
"""
import argparse
import csv
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

from cache_status import DATASETS, _warm_path

DEFAULT_API = "https://green-area-backend.onrender.com"


def call(api: str, path: str, token: str, timeout: int) -> tuple[float, int, str]:
    req = urllib.request.Request(api + path, headers={"Authorization": f"Bearer {token}"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        body, status = e.read(), e.code
    except Exception as e:          # timeout / network: report, keep going
        return time.perf_counter() - t0, 0, type(e).__name__
    note = "from_cache" if b'"from_cache":true' in body.replace(b" ", b"") else ""
    return time.perf_counter() - t0, status, note


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--province", required=True)
    ap.add_argument("--district")
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--api", default=os.environ.get("GREENLENS_API", DEFAULT_API))
    ap.add_argument("--timeout", type=int, default=480, help="seconds per call (frontend uses 480 for GEE work)")
    ap.add_argument("--out", default=None, help="CSV path (default measure_live_<date>.csv)")
    a = ap.parse_args()
    token = os.environ.get("GREENLENS_TOKEN")
    if not token:
        sys.exit("Set GREENLENS_TOKEN to a logged-in user's access token (see the docstring).")

    jobs = []
    for level, dist in [(0, None)] + ([(1, a.district)] if a.district else []):
        for ds in DATASETS:
            jobs.append((ds["label"], "อำเภอ" if level else "จังหวัด",
                         _warm_path(ds["paths"][level], a.province, dist, a.year)))

    # wake the server first so pass 1 measures the data, not Render's cold start
    t, status, _ = call(a.api, "/health", token, 120)
    print(f"/health {status} in {t:.1f} s (cold start included if the server was asleep)")

    rows = []
    for label, level, path in jobs:
        t1, s1, n1 = call(a.api, path, token, a.timeout)
        t2, s2, n2 = call(a.api, path, token, a.timeout)
        rows.append([label, level, path, f"{t1:.2f}", s1, n1, f"{t2:.2f}", s2, n2])
        print(f"{level:6} {label[:38]:38}  pass1 {t1:7.2f} s ({s1} {n1})  pass2 {t2:6.2f} s ({s2} {n2})")

    out = a.out or f"measure_live_{datetime.now():%Y%m%d_%H%M}.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "level", "path", "pass1_s", "pass1_status", "pass1_note",
                    "pass2_s", "pass2_status", "pass2_note"])
        w.writerows(rows)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

"""C19 round 1: fetch the read-only 2025 endpoints from the deployed backend, one request at a time.

Requests, in order:
  1. GET /analysis/ranking?year=2025                              (no token, timeout 120 s; the server may need ~40 s to wake)
  2. GET /timelapse/lst/provinces?start_year=2025&end_year=2025   (token, timeout 60 s)
  3. GET /timelapse/ndvi/provinces?start_year=2025&end_year=2025  (token, timeout 60 s)

GET /ndvi/{province} is NOT called in this round. On a missing or stale 2025 row that endpoint deletes the row from
ndvi_annual, runs a live GEE compute and inserts a new row (routers/ndvi/endpoints.py), so it waits for approval.

Token: read from the environment variable GAA_AUTH only (process environment, else the Windows user environment).
It is never printed, logged, written to a file or put in a URL. Missing token -> stop before any request.
401/403 -> stop at once, no retry. Timeout -> stop and name the request. Non-JSON body -> stop.

Each request is saved to raw/<name>.json as
  {"fetched_at", "method", "url", "status", "elapsed_s", "body"}   (no request headers)
and gets one row in raw/fetch-log.csv: url, status, elapsed_s, fetched_at, raw_file.

usage: python -I -B c19_fetch.py --out <c19 dir>
"""
import argparse, csv, datetime, json, os, sys, time
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding='utf-8')
BASE = 'https://green-area-backend.onrender.com'
TZ = datetime.timezone(datetime.timedelta(hours=7))
REQUESTS = [
    ('ranking-2025', '/analysis/ranking?year=2025', False, 120),
    ('timelapse-lst-2025', '/timelapse/lst/provinces?start_year=2025&end_year=2025', True, 60),
    ('timelapse-ndvi-2025', '/timelapse/ndvi/provinces?start_year=2025&end_year=2025', True, 60),
]


def read_token():
    tok = os.environ.get('GAA_AUTH')
    if not tok and sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
                tok = winreg.QueryValueEx(k, 'GAA_AUTH')[0]
        except OSError:
            tok = None
    tok = (tok or '').strip()
    if not tok:
        sys.exit('STOP: GAA_AUTH is not set (no request was sent)')
    return tok if tok.lower().startswith('bearer ') else 'Bearer ' + tok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    raw = a.out / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    auth = read_token()
    log_path = raw / 'fetch-log.csv'
    new_log = not log_path.exists()
    with open(log_path, 'a', encoding='utf-8', newline='') as lf:
        log = csv.writer(lf, lineterminator='\n')
        if new_log:
            log.writerow(['url', 'status', 'elapsed_s', 'fetched_at', 'raw_file'])
        for i, (name, path, needs_token, timeout) in enumerate(REQUESTS):
            if i:
                time.sleep(1)
            url = BASE + path
            fetched_at = datetime.datetime.now(TZ).isoformat(timespec='seconds')
            t0 = time.monotonic()
            try:
                r = requests.get(url, headers={'Authorization': auth} if needs_token else {}, timeout=timeout)
            except requests.Timeout:
                el = round(time.monotonic() - t0, 3)
                log.writerow([url, 'timeout', el, fetched_at, ''])
                sys.exit(f'STOP: timeout after {el} s (limit {timeout} s) on {path}')
            except requests.RequestException as e:
                el = round(time.monotonic() - t0, 3)
                log.writerow([url, 'error', el, fetched_at, ''])
                sys.exit(f'STOP: {type(e).__name__} on {path}')
            el = round(time.monotonic() - t0, 3)
            try:
                body = r.json()
            except ValueError:
                body = None
            fname = f'{name}.json'
            rec = {'fetched_at': fetched_at, 'method': 'GET', 'url': url, 'status': r.status_code,
                   'elapsed_s': el, 'body': body if body is not None else r.text[:2000]}
            with open(raw / fname, 'w', encoding='utf-8', newline='\n') as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
                f.write('\n')
            log.writerow([url, r.status_code, el, fetched_at, f'raw/{fname}'])
            lf.flush()
            print(f'{name}: status {r.status_code} · {el} s · raw/{fname}')
            if r.status_code in (401, 403):
                sys.exit(f'STOP: {r.status_code} on {path} (token may have expired; not retried)')
            if r.status_code != 200 or body is None:
                sys.exit(f'STOP: unexpected response on {path} (status {r.status_code}, json={body is not None})')


if __name__ == '__main__':
    main()

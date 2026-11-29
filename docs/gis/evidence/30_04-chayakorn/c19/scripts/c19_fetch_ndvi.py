"""C19 round 1 (continued): GET /ndvi/{province}?year=2025 for the 77 provinces, one at a time, in ranking order.

Approved by the user in chat. Note: on a missing or stale 2025 row this endpoint deletes the row from ndvi_annual,
runs a live GEE compute and inserts a new row (routers/ndvi/endpoints.py); from_cache in the body says which happened.

Province names come from raw/ranking-2025.json exactly as returned (spaces URL-encoded). Token from env GAA_AUTH only
(process environment, else the Windows user environment); never printed, logged or written to a file.

Stops the whole run, with no retry and no skipping, on: missing token, 401/403, timeout (60 s), any status other than
200, a non-JSON body, or a body without a population value. Resumable: a province whose raw/ndvi/<province>.json
already holds status 200 is skipped.

Each request is saved to raw/ndvi/<province>.json as {"fetched_at", "method", "url", "status", "elapsed_s", "body"}
(no request headers) and appended to raw/fetch-log.csv with a from_cache column (added to the header if missing).

usage: python -I -B c19_fetch_ndvi.py --out <c19 dir>
"""
import argparse, csv, datetime, json, os, sys, time
from pathlib import Path
from urllib.parse import quote

import requests

sys.stdout.reconfigure(encoding='utf-8')
BASE = 'https://green-area-backend.onrender.com'
TZ = datetime.timezone(datetime.timedelta(hours=7))
HEADER = ['url', 'status', 'elapsed_s', 'fetched_at', 'raw_file', 'from_cache']
TIMEOUT = 60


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


def ensure_log_header(path):
    """Add the from_cache column to an existing fetch-log.csv (older rows get an empty value)."""
    if not path.exists():
        with open(path, 'w', encoding='utf-8', newline='') as f:
            csv.writer(f, lineterminator='\n').writerow(HEADER)
        return
    rows = list(csv.reader(open(path, encoding='utf-8', newline='')))
    if rows[0] == HEADER:
        return
    if rows[0] != HEADER[:-1]:
        sys.exit(f'STOP: unexpected fetch-log.csv header {rows[0]}')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(HEADER)
        w.writerows(r + [''] for r in rows[1:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    raw = a.out / 'raw'
    rk = json.load(open(raw / 'ranking-2025.json', encoding='utf-8'))
    provinces = [d['province'] for d in sorted(rk['body']['data'], key=lambda d: d['rank'])]
    if len(provinces) != 77 or not all(provinces):
        sys.exit(f'STOP: ranking has {len(provinces)} provinces')
    auth = read_token()
    (raw / 'ndvi').mkdir(exist_ok=True)
    log_path = raw / 'fetch-log.csv'
    ensure_log_header(log_path)
    sent = skipped = 0
    with open(log_path, 'a', encoding='utf-8', newline='') as lf:
        log = csv.writer(lf, lineterminator='\n')
        for p in provinces:
            out = raw / 'ndvi' / f'{p}.json'
            if out.exists() and json.load(open(out, encoding='utf-8')).get('status') == 200:
                skipped += 1
                continue
            if sent:
                time.sleep(1)
            sent += 1
            url = f'{BASE}/ndvi/{quote(p, safe="")}?year=2025'
            fetched_at = datetime.datetime.now(TZ).isoformat(timespec='seconds')
            t0 = time.monotonic()
            try:
                r = requests.get(url, headers={'Authorization': auth}, timeout=TIMEOUT)
            except requests.Timeout:
                el = round(time.monotonic() - t0, 3)
                log.writerow([url, 'timeout', el, fetched_at, '', ''])
                sys.exit(f'STOP: timeout after {el} s (limit {TIMEOUT} s) on {p}')
            except requests.RequestException as e:
                el = round(time.monotonic() - t0, 3)
                log.writerow([url, 'error', el, fetched_at, '', ''])
                sys.exit(f'STOP: {type(e).__name__} on {p}')
            el = round(time.monotonic() - t0, 3)
            try:
                body = r.json()
            except ValueError:
                body = None
            rel = f'raw/ndvi/{p}.json'
            with open(out, 'w', encoding='utf-8', newline='\n') as f:
                json.dump({'fetched_at': fetched_at, 'method': 'GET', 'url': url, 'status': r.status_code,
                           'elapsed_s': el, 'body': body if body is not None else r.text[:2000]},
                          f, ensure_ascii=False, indent=1)
                f.write('\n')
            fc = body.get('from_cache', '') if isinstance(body, dict) else ''
            log.writerow([url, r.status_code, el, fetched_at, rel, fc])
            lf.flush()
            print(f'{p}: status {r.status_code} · {el} s · from_cache={fc}', flush=True)
            if r.status_code in (401, 403):
                sys.exit(f'STOP: {r.status_code} on {p} (token may have expired; not retried)')
            if r.status_code != 200 or not isinstance(body, dict):
                sys.exit(f'STOP: status {r.status_code} on {p} (json={isinstance(body, dict)})')
            if body.get('population') is None:
                sys.exit(f'STOP: no population in the body for {p} · keys {sorted(body)}')
    print(f'done · sent {sent} · skipped (already 200) {skipped}')


if __name__ == '__main__':
    main()

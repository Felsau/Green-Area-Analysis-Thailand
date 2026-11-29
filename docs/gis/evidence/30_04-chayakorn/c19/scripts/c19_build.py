"""C19 round 1: build c19-provinces.csv and c19-lists.md from the raw responses in raw/ only.

Inputs (raw/): ranking-2025.json, timelapse-lst-2025.json, timelapse-ndvi-2025.json, and ndvi-<province>.json if present.
No value is taken from any other source; a missing value stays empty.

CSV columns (UTF-8 with BOM, one row per province, sorted by province):
  province                 ranking body.data[].province (used as-is)
  rank                     ranking body.data[].rank (1 = fewest urban green m2 per person)
  population_urban         ranking body.data[].population_urban
  urban_area_km2           ranking body.data[].urban_area_km2
  m2_per_person_urban      ranking body.data[].m2_per_person_urban   (green area per capita, urban, m2/person)
  ndvi_mean_urban          ranking body.data[].ndvi_mean_urban       (urban NDVI)
  population               /ndvi/{province} body.population          (empty: not fetched in round 1)
  population_year          /ndvi/{province} body.population_year     (empty: not fetched in round 1)
  lst_2025_c               timelapse/lst  body.data[province]["2025"] (province mean land surface temperature, deg C)
  ndvi_2025                timelapse/ndvi body.data[province]["2025"] (province mean NDVI)
  urban_density_per_km2    population_urban / urban_area_km2, 2 decimals (empty if urban_area_km2 is 0 or empty)

usage: python -I -B c19_build.py --c19 <c19 dir>
"""
import argparse, csv, json, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
COLS = ['province', 'rank', 'population_urban', 'urban_area_km2', 'm2_per_person_urban', 'ndvi_mean_urban',
        'population', 'population_year', 'lst_2025_c', 'ndvi_2025', 'urban_density_per_km2']
RANK_KEYS = {'province', 'rank', 'ndvi_mean_urban', 'green_share_in_urban_pct', 'green_in_urban_km2',
             'urban_area_km2', 'population_urban', 'm2_per_person_urban'}


def body(raw, name):
    rec = json.load(open(raw / name, encoding='utf-8'))
    if rec['status'] != 200:
        sys.exit(f'STOP: {name} status {rec["status"]}')
    return rec['body']


def top(rows, key, n, reverse, label, unit, src):
    """Rank by key; if the n-th and (n+1)-th values tie, keep every tied row and say so."""
    have = sorted((r for r in rows if r[key] not in ('', None)), key=lambda r: float(r[key]), reverse=reverse)
    if not have:
        return [f'## {label}', '', f'ทำไม่ได้ในรอบนี้: ช่อง `{key}` ว่างทุกจังหวัดใน c19-provinces.csv ({src})', '']
    cut = float(have[n - 1][key]) if len(have) >= n else None
    keep = [r for r in have if (float(r[key]) > cut if reverse else float(r[key]) < cut) or float(r[key]) == cut] if cut is not None else have
    out = [f'## {label}', '', f'ที่มา: c19-provinces.csv คอลัมน์ `{key}` ({src}) · มีค่า {len(have)} จาก {len(rows)} จังหวัด', '',
           '| อันดับ | จังหวัด | ค่า | หน่วย |', '|---:|---|---:|---|']
    prev, pos = None, 0
    for i, r in enumerate(keep, 1):
        v = float(r[key])
        if v != prev:
            pos, prev = i, v
        out.append(f'| {pos} | {r["province"]} | {r[key]} | {unit} |')
    tie = len(keep) > n
    out += ['', f'ค่าอันดับ {n} และ {n + 1} {"เท่ากัน จึงแสดงทุกจังหวัดที่เท่ากัน" if tie else "ไม่เท่ากัน"}'
            + (f' (อันดับ {n} = {have[n - 1][key]}, อันดับ {n + 1} = {have[n][key]})' if len(have) > n else ''), '']
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--c19', type=Path, required=True)
    a = ap.parse_args()
    raw = a.c19 / 'raw'
    rk = body(raw, 'ranking-2025.json')
    if rk.get('year') != 2025:
        sys.exit(f'STOP: ranking year {rk.get("year")}')
    extra = {k for d in rk['data'] for k in d} ^ RANK_KEYS
    if extra:
        sys.exit(f'STOP: ranking keys differ from schema: {sorted(extra)} · sample {rk["data"][0]}')
    tl = {}
    for n in ('lst', 'ndvi'):
        b = body(raw, f'timelapse-{n}-2025.json')
        if b.get('years') != [2025]:
            sys.exit(f'STOP: timelapse {n} years {b.get("years")} · sample {list(b["data"].items())[:1]}')
        tl[n] = b['data']
    rows, notes = [], []
    for d in rk['data']:
        p = d['province']
        nd = raw / f'ndvi-{p}.json'
        nb = body(raw, nd.name) if nd.exists() else {}
        if nb and ('population' not in nb or 'population_year' not in nb):
            sys.exit(f'STOP: /ndvi body for {p} has no population/population_year · keys {sorted(nb)}')
        pu, ua = d['population_urban'], d['urban_area_km2']
        if ua in (0, None):
            notes.append(f'{p}: urban_area_km2 = {ua!r}, urban_density_per_km2 left empty')
        rows.append({
            'province': p, 'rank': d['rank'], 'population_urban': pu, 'urban_area_km2': ua,
            'm2_per_person_urban': d['m2_per_person_urban'], 'ndvi_mean_urban': d['ndvi_mean_urban'],
            'population': nb.get('population', ''), 'population_year': nb.get('population_year', ''),
            'lst_2025_c': tl['lst'].get(p, {}).get('2025', ''), 'ndvi_2025': tl['ndvi'].get(p, {}).get('2025', ''),
            'urban_density_per_km2': f'{pu / ua:.2f}' if ua not in (0, None) and pu is not None else '',
        })
    rows = [{k: ('' if v is None else v) for k, v in r.items()} for r in sorted(rows, key=lambda r: r['province'])]
    with open(a.c19 / 'c19-provinces.csv', 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, COLS, lineterminator='\r\n')
        w.writeheader()
        w.writerows(rows)
    md = ['# C19 รอบแรก: รายการจังหวัด (ปี 2025)', '',
          'ใช้ข้อมูลจาก `c19-provinces.csv` เท่านั้น · รายการที่ 4 (ข่าวความร้อนจากกรมอุตุนิยมวิทยา) ไม่ได้ทำในงานนี้', '']
    md += top(rows, 'population', 5, True, '1. ประชากรทั้งจังหวัด มากที่สุด 5 จังหวัด', 'คน', 'จาก GET /ndvi/{จังหวัด}')
    md += top(rows, 'population', 5, False, '2. ประชากรทั้งจังหวัด น้อยที่สุด 5 จังหวัด', 'คน', 'จาก GET /ndvi/{จังหวัด}')
    md += top(rows, 'lst_2025_c', 5, True, '3. อุณหภูมิพื้นผิวเฉลี่ยทั้งจังหวัด สูงที่สุด 5 จังหวัด', '°C',
              'จาก GET /timelapse/lst/provinces ค่า data[จังหวัด]["2025"]')
    open(a.c19 / 'c19-lists.md', 'w', encoding='utf-8', newline='\n').write('\n'.join(md))
    print('rows', len(rows), '· notes', notes or 'none')
    for c in COLS:
        print(f'  {c:24} filled {sum(r[c] != "" for r in rows):>2}/{len(rows)}')


if __name__ == '__main__':
    main()

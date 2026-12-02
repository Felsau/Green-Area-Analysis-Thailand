"""C24: compare the system's province_population values (as captured in C19) with official tables.

Usage (from the c24 folder, venv with pypdf):
  python -I scripts/c24_match.py <c19-provinces.csv> <006_create_provinces.sql>
Reads raw/ and writes c24-population-match.csv and prints match counts.
No database access: system values come from the C19 capture (GET /ndvi/{province}).
"""
import csv
import json
import re
import sys
from pathlib import Path

import pypdf

HERE = Path(__file__).resolve().parent.parent
RAW = HERE / 'raw'


def th_to_en(sql_path):
    m = {}
    for line in open(sql_path, encoding='utf-8'):
        g = re.match(r"\s*\('([^']+)', '([^']+)', '", line)
        if g:
            m[g.group(2)] = g.group(1)
    return m


def dopa(year, th2en):
    data = json.load(open(RAW / f'dopa_statpop_{year}_province.json', encoding='utf-8'))
    return {th2en[x['lsccDesc'].replace('จังหวัด', '').strip()]: x['lssumtotPop'] for x in data}


def pdf_rows(name, th2en, value_index, scale):
    """Rows of '<Thai province>.... n1 n2 n3 ...'; value_index picks the column."""
    text = '\n'.join(p.extract_text() or '' for p in pypdf.PdfReader(RAW / name).pages)
    text = text.replace('ํา', 'ำ')  # PDF text splits SARA AM into NIKHAHIT + SARA AA
    out = {}
    for line in text.split('\n'):
        g = re.match(r'\s*([฀-๿]+)[.…\s]*([\d,.\s]+)', line)
        if not g or g.group(1) not in th2en:
            continue
        nums = re.findall(r'[\d,]+(?:\.\d+)?', g.group(2))
        if len(nums) > value_index:
            en = th2en[g.group(1)]
            out.setdefault(en, round(float(nums[value_index].replace(',', '')) * scale))
    return out


def main():
    c19, sql = sys.argv[1], sys.argv[2]
    th2en = th_to_en(sql)
    th2en['กรุงเทพมหานคร'] = 'Bangkok Metropolis'
    system = {r['province']: (int(r['population']), r['population_year'])
              for r in csv.DictReader(open(c19, encoding='utf-8-sig'))}
    sources = {
        'dopa_2566': dopa(2566, th2en),
        'nso_t1_5_2566': pdf_rows('nso-syb2024-T1.5-registration-2566.pdf', th2en, 0, 1),
        'nesdc_gpp_2566': pdf_rows('nesdc-gpp-2566-table10.1_nso.pdf', th2en, 1, 1000),
        'dopa_2562': dopa(2562, th2en),
    }
    for y in (2563, 2564, 2565, 2567):
        sources[f'dopa_{y}'] = dopa(y, th2en)
    order = ['dopa_2566', 'nso_t1_5_2566', 'nesdc_gpp_2566', 'dopa_2562', 'dopa_2563', 'dopa_2564', 'dopa_2565', 'dopa_2567']
    header = ['province', 'system_population', 'system_population_year']
    for s in order:
        header += [s, f'{s}_diff_persons', f'{s}_diff_pct']
    rows = []
    for p in sorted(system):
        v, y = system[p]
        row = [p, v, y]
        for s in order:
            o = sources[s].get(p)
            row += ['', '', ''] if o is None else [o, v - o, f'{(v - o) / o * 100:.2f}']
        rows.append(row)
    with open(HERE / 'c24-population-match.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)
    for s in order:
        have = [p for p in system if p in sources[s]]
        exact = sum(sources[s][p] == system[p][0] for p in have)
        r100 = sum(round(sources[s][p], -2) == system[p][0] for p in have)
        print(f'{s}: provinces={len(have)} exact={exact} equal_after_rounding_to_100={r100}')


if __name__ == '__main__':
    main()

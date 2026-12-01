"""C19 round 2: scatter plots + correlations, and a median-split map, from c19-provinces.csv only.

Inputs (read-only):
  c19-provinces.csv                      the round-1 table (77 provinces, values from the live system)
  006_create_provinces.sql (7501cc8)     region of each province: green-area-backend/migrations/006_create_provinces.sql
                                         lines 17-93 (INSERT ... VALUES), column region
  thailand.json (7501cc8)                province shapes: green-area-frontend/public/thailand.json (GADM 4.1 level 1)
Correlations: Spearman (main) and Pearson, two-sided p from Student's t with n-2 df (the same formula scipy.stats uses
for both), computed here because scipy is not installed; all 77 provinces and again without Bangkok Metropolis.
Usage: python -I -B c19_round2.py <c19-provinces.csv> <006.sql> <thailand.json> <out_dir>
"""
import csv
import json
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from shapely.geometry import shape  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
CSV, SQL, SHAPES, OUT = (Path(a) for a in sys.argv[1:5])
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams['font.family'] = 'Leelawadee UI'
BKK = 'Bangkok Metropolis'

rows = list(csv.DictReader(open(CSV, encoding='utf-8-sig')))
sql_lines = SQL.read_text(encoding='utf-8').splitlines()
region, region_line = {}, {}
for i, line in enumerate(sql_lines, start=1):
    m = re.match(r"\s*\('([^']+)', '([^']+)', '([^']+)'\)", line)
    if m:
        region[m[1]] = m[3]
        region_line[m[1]] = i
missing = [r['province'] for r in rows if r['province'] not in region]
if missing:
    raise SystemExit('STOP: no region in 006 for %s' % missing)


# ---------------------------------------------------------------- statistics (no scipy)
def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c; c = c if abs(c) > 1e-300 else 1e-300
        de = d * c
        h *= de
        if abs(de - 1) < 1e-15:
            break
    return h


def betai(a, b, x):
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    return bt * betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - bt * betacf(b, a, 1 - x) / b


def pearson(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    r = sxy / math.sqrt(sxx * syy)
    df = n - 2
    t2 = r * r * df / max(1e-300, 1 - r * r)
    p = betai(df / 2, 0.5, df / (df + t2))     # two-sided p of Student's t
    return r, p


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    out = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


PAIRS = [('a', 'urban_density_per_km2', 'ความหนาแน่นประชากรในเขตเมือง (คน/ตร.กม.) แกน log', True),
         # m2_per_person_urban = green area per capita inside the urban area (c19-round1-summary.md), not urban area per capita
         ('b', 'm2_per_person_urban', 'พื้นที่สีเขียวต่อคนในเขตเมือง (ตร.ม./คน) แกน log', True),
         ('c', 'ndvi_2025', 'NDVI เฉลี่ยทั้งจังหวัด ปี 2025', False)]
Y = 'lst_2025_c'
COLORS = {'เหนือ': '#1b9e77', 'อีสาน': '#d95f02', 'กลาง': '#7570b3', 'ตะวันออก': '#e7298a', 'ตะวันตก': '#66a61e', 'ใต้': '#1f78b4'}
stats = []
for key, xcol, xlabel, logx in PAIRS:
    data = [(float(r[xcol]), float(r[Y]), r['province']) for r in rows if r[xcol] not in ('', None) and r[Y] not in ('', None)]
    for subset, pts in (('all', data), ('without_bangkok', [d for d in data if d[2] != BKK])):
        x = [math.log10(d[0]) if logx else d[0] for d in pts]   # log only matters for Pearson; Spearman is rank-based
        y = [d[1] for d in pts]
        rs, ps = spearman([d[0] for d in pts], y)
        rp, pp = pearson(x, y)
        stats.append({'pair': key, 'x': xcol, 'x_meaning': xlabel.split(' แกน')[0], 'x_transform_for_pearson': 'log10' if logx else 'none', 'y': Y, 'subset': subset,
                      'n': len(pts), 'spearman_rho': round(rs, 4), 'spearman_p': f'{ps:.3g}', 'pearson_r': round(rp, 4),
                      'pearson_p': f'{pp:.3g}'})
    fig, ax = plt.subplots(figsize=(7.2, 5.2), dpi=150)
    for reg, col in COLORS.items():
        pts = [d for d in data if region[d[2]] == reg]
        ax.scatter([d[0] for d in pts], [d[1] for d in pts], s=22, color=col, label=f'{reg} ({len(pts)})', alpha=0.85, edgecolors='none')
    b = next(d for d in data if d[2] == BKK)
    ax.annotate('กรุงเทพฯ', (b[0], b[1]), textcoords='offset points', xytext=(6, -10), fontsize=8)
    if logx:
        ax.set_xscale('log')
    s_all = next(s for s in stats if s['pair'] == key and s['subset'] == 'all')
    s_wo = next(s for s in stats if s['pair'] == key and s['subset'] == 'without_bangkok')
    ax.set_title(f"({key}) {xlabel.split(' แกน')[0]} กับอุณหภูมิพื้นผิว (LST) ปี 2025\n"
                 f"Spearman rho = {s_all['spearman_rho']} (p = {s_all['spearman_p']}, n = {s_all['n']}) · "
                 f"ไม่รวม กทม. rho = {s_wo['spearman_rho']} (p = {s_wo['spearman_p']})", fontsize=9)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel('LST เฉลี่ยทั้งจังหวัด ปี 2025 (°C)', fontsize=9)
    ax.legend(title='ภาค (migration 006)', fontsize=7, title_fontsize=7, loc='best')
    ax.text(0.01, -0.16, 'ที่มา: c19-provinces.csv (ระบบจริง) · ความสัมพันธ์ไม่ได้บอกเหตุและผล', transform=ax.transAxes, fontsize=7, color='#555')
    fig.tight_layout()
    fig.savefig(OUT / f'c19-r2-scatter-{key}.png')
    plt.close(fig)

with open(OUT / 'c19-r2-correlations.csv', 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(stats[0]))
    w.writeheader()
    w.writerows(stats)

# ---------------------------------------------------------------- median-split map
pops = sorted(float(r['population']) for r in rows)
lsts = sorted(float(r[Y]) for r in rows)
med = lambda v: (v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2)
mp, ml = med(pops), med(lsts)
GROUP = {(True, True): ('คนมาก · ร้อน', '#d7301f'), (True, False): ('คนมาก · ไม่ร้อน', '#fc8d59'),
         (False, True): ('คนน้อย · ร้อน', '#fdcc8a'), (False, False): ('คนน้อย · ไม่ร้อน', '#91bfdb')}
group = {r['province']: (float(r['population']) > mp, float(r[Y]) > ml) for r in rows}
feats = {f['properties']['name']: f for f in json.load(open(SHAPES, encoding='utf-8'))['features']}
missing = [p for p in group if p not in feats]
if missing:
    raise SystemExit('STOP: no shape for %s' % missing)
fig, ax = plt.subplots(figsize=(6.4, 9.6), dpi=150)
for name, g in group.items():
    geom = shape(feats[name]['geometry'])
    for poly in getattr(geom, 'geoms', [geom]):
        xs, ys = poly.exterior.xy
        ax.fill(xs, ys, color=GROUP[g][1], edgecolor='white', linewidth=0.4)
ax.set_aspect('equal')
ax.axis('off')
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, c in GROUP.values()]
counts = {k: sum(1 for g in group.values() if g == k) for k in GROUP}
ax.legend(handles, [f'{lab} ({counts[k]} จังหวัด)' for k, (lab, _) in GROUP.items()], loc='lower left', fontsize=8)
ax.set_title('จังหวัดคนมาก/น้อย × ร้อน/ไม่ร้อน ปี 2025', fontsize=12)
ax.text(0.0, -0.04, f'"คนมาก" = ประชากรทั้งจังหวัด (ปี 2023) มากกว่ามัธยฐาน {mp:,.0f} คน\n'
        f'"ร้อน" = อุณหภูมิพื้นผิว (LST) เฉลี่ยทั้งจังหวัด ปี 2025 สูงกว่ามัธยฐาน {ml:.2f} °C\n'
        'ค่าจาก c19-provinces.csv · รูปจังหวัดจาก thailand.json (GADM 4.1) · อุณหภูมิพื้นผิว ไม่ใช่อุณหภูมิอากาศ',
        transform=ax.transAxes, fontsize=7, color='#444', va='top')
fig.savefig(OUT / 'c19-r2-map.png', bbox_inches='tight')
plt.close(fig)
with open(OUT / 'c19-r2-map-groups.csv', 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['province', 'region', 'region_source_line', 'population', 'lst_2025_c', 'group'])
    for r in rows:
        w.writerow([r['province'], region[r['province']], f'006_create_provinces.sql:{region_line[r["province"]]}', r['population'], r[Y],
                    GROUP[group[r['province']]][0]])
print(json.dumps({'median_population': mp, 'median_lst': ml, 'groups': {GROUP[k][0]: v for k, v in counts.items()}}, ensure_ascii=False))
for s in stats:
    print(json.dumps(s, ensure_ascii=False))

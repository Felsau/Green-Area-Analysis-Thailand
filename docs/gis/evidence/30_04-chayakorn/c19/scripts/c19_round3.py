"""C19 round 3: re-check the round 2 correlations with scipy.stats and test spatial autocorrelation (Moran's I).

Inputs (read-only):
  c19-provinces.csv                     round 1 table (77 provinces)
  c19-r2-correlations.csv               round 2 results (own Student-t implementation, no scipy)
  thailand.json (7501cc8)               the province shapes used for the C19 round 2 map (GADM 4.1 level 1)
Neighbours: provinces whose outlines are within TOL degrees of each other (shared border; TOL absorbs tiny gaps
between GADM polygons). Phuket has no land neighbour: main run = Phuket left out of the Moran tests;
sensitivity run = Phuket linked to its nearest province by outline distance.
Moran's I: esda.Moran, row-standardised weights, 9,999 permutations, fixed seed. Residuals: OLS of LST on x
(log10 x for pairs a and b, as the round 2 Pearson). Where residuals are autocorrelated, the slope p-value of
OLS (identical to the Pearson p) is compared with the slope p-value of a spatial error model (spreg.ML_Error).
Usage: python -I -B c19_round3.py <c19-provinces.csv> <c19-r2-correlations.csv> <thailand.json> <out_dir>
"""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from esda.moran import Moran
from libpysal.weights import W
from scipy import stats
from shapely.geometry import shape
import spreg

sys.stdout.reconfigure(encoding='utf-8')
CSV, R2, SHAPES, OUT = (Path(a) for a in sys.argv[1:5])
OUT.mkdir(parents=True, exist_ok=True)
TOL = 0.001           # degrees (~110 m)
PERM = 9999
SEED = 20261202
BKK, PHUKET = 'Bangkok Metropolis', 'Phuket'
Y = 'lst_2025_c'
PAIRS = [('a', 'urban_density_per_km2', True), ('b', 'm2_per_person_urban', True), ('c', 'ndvi_2025', False)]

rows = {r['province']: r for r in csv.DictReader(open(CSV, encoding='utf-8-sig'))}
geoms = {f['properties']['name']: shape(f['geometry']) for f in json.load(open(SHAPES, encoding='utf-8'))['features']}
missing = sorted(set(rows) - set(geoms))
if missing:
    raise SystemExit(f'STOP: no shape for {missing}')
names = sorted(rows)

# ---------------------------------------------------------------- neighbours
nb = {n: set() for n in names}
nb0 = {n: set() for n in names}
for i, a in enumerate(names):
    for b in names[i + 1:]:
        d = geoms[a].distance(geoms[b])
        if d <= TOL:
            nb[a].add(b); nb[b].add(a)
        if geoms[a].intersects(geoms[b]):
            nb0[a].add(b); nb0[b].add(a)
islands = [n for n in names if not nb[n]]
nearest_of_phuket = min((geoms[PHUKET].distance(geoms[o]), o) for o in names if o != PHUKET)
with open(OUT / 'c19-r3-neighbours.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['province', 'n_neighbours_tol', 'n_neighbours_intersects', 'neighbours_tol'])
    for n in names:
        w.writerow([n, len(nb[n]), len(nb0[n]), ';'.join(sorted(nb[n]))])
print(f'neighbours: tol={TOL} deg links={sum(map(len, nb.values())) // 2} (intersects only: {sum(map(len, nb0.values())) // 2}) '
      f'islands={islands} nearest_to_phuket={nearest_of_phuket[1]} ({nearest_of_phuket[0]:.4f} deg)')


def weights(subset, link_phuket):
    keep = [n for n in subset if link_phuket or n != PHUKET or nb[PHUKET]]
    neigh = {n: [m for m in nb[n] if m in keep] for n in keep}
    if link_phuket and PHUKET in keep and not neigh[PHUKET]:
        other = nearest_of_phuket[1]
        neigh[PHUKET] = [other]
        neigh[other] = neigh[other] + [PHUKET]
    left = [n for n in keep if not neigh[n]]
    if left:
        raise SystemExit(f'STOP: islands left {left}')
    ww = W({n: neigh[n] for n in keep}, id_order=keep, silence_warnings=True)
    ww.transform = 'r'
    return keep, ww


def xval(r, col, logx):
    v = float(r[col])
    return math.log10(v) if logx else v


r2 = {(r['pair'], r['subset']): r for r in csv.DictReader(open(R2, encoding='utf-8-sig'))}
corr_rows, moran_rows, model_rows = [], [], []
for subset_name, subset in (('all', names), ('without_bangkok', [n for n in names if n != BKK])):
    # correlations with scipy (all provinces of the subset, as round 2)
    for key, col, logx in PAIRS:
        x = np.array([xval(rows[n], col, logx) for n in subset]); y = np.array([float(rows[n][Y]) for n in subset])
        sr = stats.spearmanr(x, y); pr = stats.pearsonr(x, y)
        old = r2[(key, subset_name)]
        corr_rows.append([key, subset_name, len(subset), f'{sr.statistic:.4f}', f'{sr.pvalue:.3g}', old['spearman_rho'], old['spearman_p'],
                          f'{pr.statistic:.4f}', f'{pr.pvalue:.3g}', old['pearson_r'], old['pearson_p'],
                          f'{sr.statistic:.4f}' == f"{float(old['spearman_rho']):.4f}" and f'{sr.pvalue:.3g}' == old['spearman_p']
                          and f'{pr.statistic:.4f}' == f"{float(old['pearson_r']):.4f}" and f'{pr.pvalue:.3g}' == old['pearson_p']])
    for link in (False, True):
        keep, ww = weights(subset, link)
        label = 'phuket_linked_to_' + nearest_of_phuket[1] if link else 'phuket_left_out'
        y = np.array([float(rows[n][Y]) for n in keep])
        np.random.seed(SEED)
        m = Moran(y, ww, permutations=PERM)
        moran_rows.append([subset_name, label, len(keep), 'LST', '', f'{m.I:.4f}', f'{m.EI:.4f}', f'{m.z_norm:.3f}', f'{m.p_norm:.3g}', f'{m.p_sim:.4g}'])
        for key, col, logx in PAIRS:
            x = np.array([xval(rows[n], col, logx) for n in keep])
            slope, icpt = np.polyfit(x, y, 1)
            res = y - (icpt + slope * x)
            np.random.seed(SEED)
            mr = Moran(res, ww, permutations=PERM)
            moran_rows.append([subset_name, label, len(keep), 'residual', key, f'{mr.I:.4f}', f'{mr.EI:.4f}', f'{mr.z_norm:.3f}', f'{mr.p_norm:.3g}', f'{mr.p_sim:.4g}'])
            if not link:
                X = x.reshape(-1, 1); Yv = y.reshape(-1, 1)
                ols = spreg.OLS(Yv, X, w=ww, spat_diag=True, name_x=[col], name_y=Y)
                err = spreg.ML_Error(Yv, X, w=ww, name_x=[col], name_y=Y)
                lag = spreg.ML_Lag(Yv, X, w=ww, name_x=[col], name_y=Y)
                model_rows.append([subset_name, key, len(keep), f'{ols.betas[1][0]:.4f}', f'{ols.t_stat[1][1]:.3g}',
                                   f'{err.betas[1][0]:.4f}', f'{err.z_stat[1][1]:.3g}', f'{err.lam:.3f}',
                                   f'{lag.betas[1][0]:.4f}', f'{lag.z_stat[1][1]:.3g}', f'{lag.rho:.3f}',
                                   f'{ols.lm_error[1]:.3g}', f'{ols.lm_lag[1]:.3g}'])

with open(OUT / 'c19-r3-correlations-scipy.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['pair', 'subset', 'n', 'spearman_rho_scipy', 'spearman_p_scipy', 'spearman_rho_r2', 'spearman_p_r2',
                'pearson_r_scipy', 'pearson_p_scipy', 'pearson_r_r2', 'pearson_p_r2', 'all_equal_at_r2_precision'])
    w.writerows(corr_rows)
with open(OUT / 'c19-r3-moran.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['subset', 'phuket', 'n', 'variable', 'pair', 'moran_I', 'expected_I', 'z_normal', 'p_normal', f'p_permutation_{PERM}'])
    w.writerows(moran_rows)
with open(OUT / 'c19-r3-spatial-models.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['subset', 'pair', 'n', 'ols_slope', 'ols_slope_p', 'error_model_slope', 'error_model_slope_p', 'lambda',
                'lag_model_slope', 'lag_model_slope_p', 'rho', 'lm_error_p', 'lm_lag_p'])
    w.writerows(model_rows)
for r in corr_rows: print('corr', r)
for r in moran_rows: print('moran', r)
for r in model_rows: print('model', r)

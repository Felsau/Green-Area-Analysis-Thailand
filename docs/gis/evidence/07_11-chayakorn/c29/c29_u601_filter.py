"""C29-2b item 1: keep a Bangkok U601 park only when OSM also maps a park there.

Rule: LDD U601 parcels are merged as in c29_access.py (touching parcels = 1 park). A merged park of
0.5 ha or more is kept when at least 10% of its own area overlaps the OSM park set already used in C29
(leisure=park, leisure=garden, landuse=recreation_ground; access private/no dropped). 5%, 25% and 50%
are reported to show how much the result depends on the 10%. Parks under 0.5 ha are not filtered.
Nothing was looked at on satellite pictures: this is a computed rule.

Population is counted by the functions of c29_access.py (WorldPop 2020, pixel centre within 300 m).

Usage (raw data is not committed; W = folder with the downloads):
  python c29_u601_filter.py --ldd W/LU_BKK_2566.zip --osm W/osm_parks.gpkg \
      --boundaries W/thailand_main.json --worldpop W/tha_ppp_2020.tif --work-dir W/out

Writes next to this script:
  out/c29-u601-filter-parks.csv         one row per merged park >= 0.5 ha
  out/c29-u601-filter-sensitivity.csv   result for each threshold
  out/c29-u601-filter-check10.csv       the 10 parcels a person looked at, against the rule
  out/c29-map-u601-filter.png           kept / cut map
  out/c29-results.csv                   old rows with the same numbers + u601_filter column + new rows
and in --work-dir (not committed) the filtered park layers that c29_network.py reads.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyogrio
import pyproj
import shapely
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import c29_access as a

HERE = Path(__file__).resolve().parent
PROVINCE = 'BangkokMetropolis'
MIN_HA = 0.5
RULE = 0.10
THRESHOLDS = (0.05, 0.10, 0.25, 0.50)
TAG = 'osm_overlap_10pct'
NOT_FILTERED = 'ยังไม่กรอง U601'
SMALL_NOT_FILTERED = 'U601 ต่ำกว่า 0.5 เฮกตาร์ยังไม่ได้กรอง'
BLUE, ORANGE, INK, MUTED = '#2a78d6', '#eb6834', '#0b0b0b', '#898781'


def result_row(source, min_ha, parks, px, py, pop, total):
    kept = parks[parks['area_ha'] >= min_ha]
    within = float(pop[a.compute_within_mask(kept, px, py)].sum())
    return {'province': PROVINCE, 'source': source, 'min_ha': min_ha, 'parks_count': len(kept),
            'parks_area_ha': round(float(kept['area_ha'].sum()), 4), 'population_total': round(total, 2),
            'population_within': round(within, 2), 'pct_within': round(within / total * 100, 1)}


def write_csv(path, rows, bom=False):
    with open(path, 'w', encoding='utf-8-sig' if bom else 'utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def update_results(path, new_rows):
    """Keep every old field as the text it was; add the label column and the filtered rows."""
    with open(path, encoding='utf-8', newline='') as f:
        old = [r for r in csv.DictReader(f) if r.get('u601_filter') != TAG]
    for r in old:
        r['u601_filter'] = 'not_applicable' if r['source'] == 'OSM' else 'none'
        r['label'] = '' if r['source'] == 'OSM' else NOT_FILTERED
    for r in new_rows:
        r['u601_filter'] = TAG
        r['label'] = SMALL_NOT_FILTERED if r['min_ha'] < MIN_HA else ''
        for name in old[0]:  # columns that later steps add
            r.setdefault(name, '')
    write_csv(path, [{k: r[k] for k in old[0]} for r in old + new_rows])


def draw_map(path, boundary, ldd, osm):
    fig, ax = plt.subplots(figsize=(10.7, 8.6), dpi=150)
    osm.plot(ax=ax, facecolor='#c3c2b7', edgecolor='none', zorder=2)
    for flag, colour in ((False, ORANGE), (True, BLUE)):
        part = ldd[ldd['keep'] == flag]
        part.plot(ax=ax, facecolor=colour, edgecolor=colour, linewidth=0.6, zorder=3)
        at = part.representative_point()
        ax.scatter(at.x, at.y, s=34, marker='o' if flag else 'X', color=colour, edgecolors='white',
                   linewidths=0.7, zorder=4)
    gpd.GeoSeries([boundary], crs=a.TARGET_CRS).boundary.plot(ax=ax, color=INK, linewidth=1, zorder=5)
    x0, y0, x1, y1 = boundary.bounds
    ax.set_xlim(x0 - 1500, x1 + 1500)
    ax.set_ylim(y0 - 1500, y1 + 1500)
    ax.set_aspect('equal')
    ax.ticklabel_format(style='plain')
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.set_xlabel('Easting (m, EPSG:32647)', fontsize=9)
    ax.set_ylabel('Northing (m, EPSG:32647)', fontsize=9)
    for side in ax.spines.values():
        side.set_color('#c3c2b7')
    n, area = ldd.groupby('keep').size(), ldd.groupby('keep')['area_ha'].sum()
    ax.set_title('Bangkok: LDD U601 parks of 0.5 ha or more, kept when 10% of the park overlaps an OSM park',
                 fontsize=11, loc='left')
    ax.legend(handles=[
        Line2D([], [], marker='o', ls='', color=BLUE, ms=7, label=f'Kept: {n[True]} parks, {area[True]:,.1f} ha'),
        Line2D([], [], marker='X', ls='', color=ORANGE, ms=7, label=f'Cut: {n[False]} parks, {area[False]:,.1f} ha'),
        Patch(facecolor='#c3c2b7', label='OSM parks, all sizes'),
        Line2D([], [], color=INK, lw=1, label='Province boundary')], loc='lower right', fontsize=9, framealpha=1)
    fig.text(0.01, 0.01, 'Computed rule, not checked on satellite pictures. Symbols mark the parks; true shapes are '
             'drawn below them. LDD 2566, OSM contributors (ODbL) Dec 2026.', fontsize=8, color='#52514e')
    fig.tight_layout(rect=(0, 0.025, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('ldd', 'osm', 'boundaries', 'worldpop', 'work-dir'):
        ap.add_argument('--' + name, required=True)
    args = ap.parse_args()
    out, work = HERE / 'out', Path(args.work_dir)
    to_utm = pyproj.Transformer.from_crs(a.WGS84_CRS, a.TARGET_CRS, always_xy=True)
    to_ll = pyproj.Transformer.from_crs(a.TARGET_CRS, a.WGS84_CRS, always_xy=True)
    bounds = pyogrio.read_dataframe(args.boundaries).to_crs(a.WGS84_CRS)
    prov_ll, prov = a.load_province_boundary(bounds, PROVINCE, to_utm)
    px, py, pop, total = a.extract_province_population(args.worldpop, prov_ll, to_utm)

    raw = a.load_ldd_u601(args.ldd, need_des_th=False)
    osm = a.merge_parks(a.load_osm_parks_for_province(args.osm, prov, to_ll))
    ldd_all = a.merge_parks(a.collect_valid_polygons(raw.geometry.values))
    osm_union = shapely.unary_union(osm.geometry.values)
    ldd_all['overlap_ha'] = shapely.area(shapely.intersection(ldd_all.geometry.values, osm_union)) / 1e4
    ldd_all['share'] = ldd_all['overlap_ha'] / ldd_all['area_ha']
    ldd = ldd_all[ldd_all['area_ha'] >= MIN_HA].sort_values('area_ha', ascending=False).reset_index(drop=True)
    small = ldd_all[ldd_all['area_ha'] < MIN_HA]
    ldd['keep'] = ldd['share'] >= RULE
    ldd['park_id'] = [f'P{i + 1:03d}' for i in range(len(ldd))]
    print(f'LDD parks >= {MIN_HA} ha: {len(ldd)}, {ldd["area_ha"].sum():.1f} ha; under {MIN_HA} ha: {len(small)}')

    # The 10 parcels that a person looked at: which merged park holds each one, and what the rule did to it.
    with open(out / f'c29-u601-{PROVINCE}-sample.csv', encoding='utf-8-sig', newline='') as f:
        seen = list(csv.DictReader(f))
    checked, seen_in = [], {}
    for r in seen:
        parcel = raw.loc[raw['row_index'] == int(r['row_index'])].geometry.iloc[0]
        p = ldd.loc[shapely.area(shapely.intersection(ldd.geometry.values, parcel)).argmax()]
        seen_in.setdefault(p['park_id'], []).append(r['k'])
        checked.append({'k': r['k'], 'row_index': r['row_index'], 'observed': r['observed'],
                        'public_access': r['public_access'], 'park_id': p['park_id'],
                        'park_area_ha': round(p['area_ha'], 4), 'osm_overlap_pct': round(p['share'] * 100, 1),
                        'decision': 'keep' if p['keep'] else 'cut'})
    write_csv(out / 'c29-u601-filter-check10.csv', checked)
    for r in checked:
        print('  checked', *r.values())

    # A point that is always inside the park, so that it opens on the park itself.
    lon, lat = to_ll.transform(*np.array([(p.x, p.y) for p in ldd.representative_point()]).T)
    write_csv(out / 'c29-u601-filter-parks.csv', [
        {'park_id': p.park_id, 'lat': round(la, 6), 'lon': round(lo, 6), 'area_ha': round(p.area_ha, 4),
         'osm_overlap_ha': round(p.overlap_ha, 4), 'osm_overlap_pct': round(p.share * 100, 1),
         'decision': 'keep' if p.keep else 'cut', 'checked_parcels': ' '.join(seen_in.get(p.park_id, []))}
        for p, la, lo in zip(ldd.itertuples(), lat, lon)])

    def merged(ldd_part):
        return a.merge_parks(list(ldd_part.geometry.values) + list(osm.geometry.values))

    sensitivity = []
    for t in (None, *THRESHOLDS):
        part = ldd if t is None else ldd[ldd['share'] >= t]
        row = {'threshold_pct': 'no filter' if t is None else round(t * 100), 'kept': len(part),
               'kept_area_ha': round(part['area_ha'].sum(), 1), 'cut': len(ldd) - len(part),
               'cut_area_ha': round(ldd['area_ha'].sum() - part['area_ha'].sum(), 1)}
        for source, parks in (('ldd', part), ('ldd_osm', merged(part))):
            r = result_row(source, MIN_HA, parks, px, py, pop, total)
            row |= {f'{source}_population_within': r['population_within'], f'{source}_pct_within': r['pct_within']}
        sensitivity.append(row)
        print('  threshold', *row.values())
    write_csv(out / 'c29-u601-filter-sensitivity.csv', sensitivity)

    kept_ldd = gpd.GeoDataFrame(pd.concat([ldd[ldd['keep']], small])[['area_ha', 'geometry']], crs=a.TARGET_CRS)
    kept_ldd = kept_ldd.reset_index(drop=True)
    sets = {'LDD': kept_ldd, 'LDD+OSM': merged(kept_ldd)}
    rows = []
    for source, parks in sets.items():
        parks.to_file(work / f'parks_{PROVINCE}_filtered-{source}.gpkg', layer='parks', driver='GPKG',
                      engine='pyogrio')
        for min_ha in a.MIN_HA_THRESHOLDS:
            rows.append(result_row(source, float(min_ha), parks, px, py, pop, total))
            print('  filtered', *rows[-1].values())
    update_results(out / 'c29-results.csv', rows)

    osm_only = result_row('OSM', MIN_HA, osm, px, py, pop, total)['population_within']
    head = next(r for r in rows if r['source'] == 'LDD+OSM' and r['min_ha'] == MIN_HA)['population_within']
    before = sensitivity[0]['ldd_osm_population_within']
    assert osm_only <= head <= before, (osm_only, head, before)
    print(f'LDD+OSM >= {MIN_HA} ha: OSM only {osm_only:,.0f} <= filtered {head:,.0f} <= not filtered {before:,.0f}')
    draw_map(out / 'c29-map-u601-filter.png', prov, ldd, osm)


if __name__ == '__main__':
    main()

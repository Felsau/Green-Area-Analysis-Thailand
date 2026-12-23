"""C29-3: walking distance on roads for the Bangkok parks left after the U601 filter.

The method is c29_network.py, unchanged. Run it first on the two layers that c29_u601_filter.py wrote:
  python c29_network.py --parks "W/out/parks_BangkokMetropolis_filtered-LDD.gpkg" \
      "W/out/parks_BangkokMetropolis_filtered-LDD+OSM.gpkg" --max-snap-m inf \
      --out out/c29-network-filtered-nosnaplimit.csv --log W/out/c29-network-filtered-nosnaplimit.log
  and again with --max-snap-m 100 --out out/c29-network-filtered.csv
This script builds the same road graph with the same functions, checks that it gets the same numbers as
the two files, and adds what they do not have:
  out/c29-network-far-from-road.csv     people in cells more than 300 m from a road
  out/c29-map-bangkok-walk.png          cells within 300 m in a straight line but not on foot
  out/c29-results.csv                   distance_method column + the road rows

Usage: python c29_network_filtered.py --pbf W/thailand-latest.osm.pbf --boundary W/thailand_main.json \
           --worldpop W/tha_ppp_2020.tif --work-dir W/out
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pyogrio
import pyproj
import shapely
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import c29_network as net

HERE = Path(__file__).resolve().parent
PROVINCE = 'BangkokMetropolis'
FILTER = 'osm_overlap_10pct'
STRAIGHT, ROAD, ROAD_100 = 'straight_line', 'road_network', 'road_network_snap_100m'
RUNS = {ROAD: (float('inf'), 'c29-network-filtered-nosnaplimit.csv'), ROAD_100: (100.0, 'c29-network-filtered.csv')}
BLUE, ORANGE, INK, MUTED = '#2a78d6', '#eb6834', '#0b0b0b', '#898781'


def read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def update_results(path):
    """Old rows keep their text and are marked straight_line; one road row is added per filtered row."""
    rows = [r for r in read(path) if r.get('distance_method', STRAIGHT) in (STRAIGHT, '')]
    for r in rows:
        r['distance_method'] = STRAIGHT
        r['points_below_straight_line'] = ''
    base = {(r['source'], float(r['min_ha'])): r for r in rows if r['u601_filter'] == FILTER}
    sizes = {label: ha for label, ha in net.SIZE_THRESHOLDS}
    for method, (_, name) in RUNS.items():
        for n in read(HERE / 'out' / name):
            s = base[n['source'].removeprefix('filtered-'), sizes[n['size']]]
            assert float(n['pop_within_straight']) == float(s['population_within'])
            assert int(n['parks']) == int(s['parks_count'])
            total, walk = float(n['pop_total']), float(n['pop_within_network'])
            rows.append(s | {'population_within': n['pop_within_network'], 'pct_within': round(walk / total * 100, 1),
                             'distance_method': method, 'points_below_straight_line':
                             round((float(s['population_within']) - walk) / total * 100, 1)})
    write(path, rows)


def cells(ax, x, y, mask, colour, size, z):
    """Draw the chosen population cells as true rectangles (cell size about 90 x 93 m)."""
    half_w, half_h = size[0] / 2, size[1] / 2
    boxes = shapely.box(x[mask] - half_w, y[mask] - half_h, x[mask] + half_w, y[mask] + half_h)
    gpd.GeoSeries(boxes, crs=net.TARGET_CRS).plot(ax=ax, color=colour, edgecolor='none', zorder=z)


def draw_map(path, boundary, parks, x, y, pop, straight, walk):
    people, lost = pop > 0, straight & ~walk
    size = (90.2, 92.8)
    fig, axes = plt.subplots(1, 2, figsize=(15, 8), dpi=150, width_ratios=(1.28, 1))
    zoom = (659000, 1512500, 673000, 1528500)
    x0, y0, x1, y1 = boundary.bounds
    for ax, box in zip(axes, ((x0 - 1500, y0 - 1500, x1 + 1500, y1 + 1500), zoom)):
        cells(ax, x, y, people & lost, ORANGE, size, 2)
        cells(ax, x, y, people & walk, BLUE, size, 2)
        parks.plot(ax=ax, facecolor='#52514e', edgecolor='none', zorder=3)
        gpd.GeoSeries([boundary], crs=net.TARGET_CRS).boundary.plot(ax=ax, color=INK, linewidth=1, zorder=4)
        ax.set_xlim(box[0], box[2])
        ax.set_ylim(box[1], box[3])
        ax.set_aspect('equal')
        ax.ticklabel_format(style='plain')
        ax.locator_params(nbins=5)
        ax.tick_params(colors=MUTED, labelsize=8)
        for side in ax.spines.values():
            side.set_color('#c3c2b7')
    axes[0].add_patch(plt.Rectangle(zoom[:2], zoom[2] - zoom[0], zoom[3] - zoom[1], fill=False, ec=INK, lw=0.8,
                                    ls='--', zorder=5))
    axes[0].set_title('Whole province (dashed box: right panel)', fontsize=10, loc='left')
    axes[1].set_title('City centre', fontsize=10, loc='left')
    axes[0].set_xlabel('Easting (m, EPSG:32647)', fontsize=9)
    axes[1].set_xlabel('Easting (m, EPSG:32647)', fontsize=9)
    axes[0].set_ylabel('Northing (m, EPSG:32647)', fontsize=9)
    axes[1].set_ylabel('')
    total = pop.sum()

    def share(mask):
        return f'{pop[mask].sum():,.0f} people ({pop[mask].sum() / total * 100:.1f}%)'
    fig.legend(handles=[
        Patch(color=ORANGE, label=f'Within 300 m in a straight line, not on foot: {share(lost)}'),
        Patch(color=BLUE, label=f'Within 300 m on foot along roads: {share(walk)}'),
        Patch(color='#52514e', label='Parks of 0.5 ha or more (LDD after the U601 filter + OSM)'),
        Line2D([], [], color=INK, lw=1, label='Province boundary')],
        loc='lower left', bbox_to_anchor=(0.055, 0.005), fontsize=9.5, frameon=False)
    fig.suptitle('Bangkok: people near a park in a straight line but not on foot', fontsize=13, x=0.012, ha='left')
    fig.text(0.55, 0.05, 'White cells inside the boundary: more than 300 m from a park, or nobody lives there.\n'
             'WorldPop 2020 cells, LDD 2566, OSM contributors (ODbL) Dec 2026.', fontsize=8.5, color='#52514e')
    fig.tight_layout(rect=(0, 0.13, 1, 0.98))
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('pbf', 'boundary', 'worldpop', 'work-dir'):
        ap.add_argument('--' + name, required=True)
    args = ap.parse_args()
    out, work = HERE / 'out', Path(args.work_dir)
    to_utm = pyproj.Transformer.from_crs(net.WGS84_CRS, net.TARGET_CRS, always_xy=True)
    to_ll = pyproj.Transformer.from_crs(net.TARGET_CRS, net.WGS84_CRS, always_xy=True)
    bounds = pyogrio.read_dataframe(args.boundary).to_crs(net.WGS84_CRS)
    prov_ll, prov = net.load_province_boundary(bounds, PROVINCE, to_utm)
    px, py, pop, total = net.extract_province_population(args.worldpop, prov_ll, to_utm)
    graph, coords, _, _ = net.load_osm_walkable_graph(args.pbf, prov, to_utm, to_ll)
    snap, nearest = net.snap_population_to_graph(px, py, coords)
    tree = shapely.STRtree(shapely.points(coords))

    masks = {}
    for method, (limit, name) in RUNS.items():
        for row in read(out / name):
            parks = pyogrio.read_dataframe(work / f"parks_{PROVINCE}_{row['source']}.gpkg")
            parks = parks[parks['area_ha'] >= dict(net.SIZE_THRESHOLDS)[row['size']]]
            m = net.evaluate_accessibility(parks, px, py, pop, graph, coords, snap, nearest, tree, max_snap_m=limit)
            assert round(m['pop_within_network'], 2) == float(row['pop_within_network']), (method, row)
            assert round(m['pop_within_straight'], 2) == float(row['pop_within_straight']), (method, row)
            masks[method, row['source'], row['size']] = (parks, m)
    print(f'same numbers as the two c29_network.py files: {len(masks)} rows')

    # Distance to a road: the nearest road node is what the method uses; the nearest point of a road line is
    # given as well, because a long straight road has few nodes and a cell beside it looks far away.
    u, v = graph.tocoo().row, graph.tocoo().col
    one = u < v
    lines = shapely.linestrings(np.stack([coords[u[one]], coords[v[one]]], axis=1))
    _, to_line = shapely.STRtree(lines).query_nearest(shapely.points(px, py), return_distance=True, all_matches=False)
    straight = masks[ROAD, 'filtered-LDD+OSM', '0.5ha'][1]['within_straight_mask']
    far = []
    for name, dist in (('nearest road node (used by the method)', snap), ('nearest point of a road line', to_line)):
        for limit in (100, 300):
            m = dist > limit
            far.append({'distance_to': name, 'more_than_m': limit, 'cells': int(m.sum()),
                        'cells_pct': round(m.mean() * 100, 1), 'cells_with_people': int((m & (pop > 0)).sum()),
                        'population': round(pop[m].sum(), 2), 'population_pct': round(pop[m].sum() / total * 100, 2),
                        'population_within_300m_straight_line': round(pop[m & straight].sum(), 2)})
            print('  far from road', *far[-1].values())
    write(out / 'c29-network-far-from-road.csv', far)

    update_results(out / 'c29-results.csv')
    parks, m = masks[ROAD, 'filtered-LDD+OSM', '0.5ha']
    walk, line = m['within_network_mask'], m['within_straight_mask']
    print('on foot but not in a straight line:', int((walk & ~line).sum()), 'cells', round(pop[walk & ~line].sum(), 2))
    draw_map(out / 'c29-map-bangkok-walk.png', prov, parks, px, py, pop, line, walk)


if __name__ == '__main__':
    main()

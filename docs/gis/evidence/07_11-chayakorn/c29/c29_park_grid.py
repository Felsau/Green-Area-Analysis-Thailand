"""C29-2b item 2: measure the Bangkok parks on the same grid as tree proxy (b) of c29_gee.py.

Tree proxy (b) turns 10 m tree pixels into WorldPop cells with max (one tree pixel makes the whole cell
"tree") and counts a population cell when its centre is within 300 m of the edge of such a cell, with a
fixed kernel. This script does the same to the parks left after the U601 filter, on this computer:
  park shapes -> 10 m pixels (a pixel is park when its centre is in a park) -> max on the WorldPop grid
  -> the kernel of c29_gee.py -> population.
The 10 m pixel is 1/12000 degree, ten to a WorldPop cell, the pixel size of WorldCover.

To see where a difference from the park shapes comes from, the same 300 m buffer rule of c29_access.py is
also applied to the shape of the 10 m pixels and to the shape of the cells. With --worldcover the tree
proxy is computed here too, to check this code against the Earth Engine result.

Usage: python c29_park_grid.py --boundary W/thailand_main.json --worldpop W/tha_ppp_2020.tif --work-dir W/out \
           --worldcover W/ESA_WorldCover_10m_2021_v200_N12E099_Map.tif
Writes out/c29-park-grid-results.csv
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyogrio
import pyproj
import rasterio
from affine import Affine
from rasterio import features
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from scipy.ndimage import binary_dilation

import c29_access as a

HERE = Path(__file__).resolve().parent
PROVINCE = 'BangkokMetropolis'
FINE = 10            # 10 m pixels per side of a WorldPop cell
MARGIN = 8           # cells kept around the province, more than the 4 cells that 300 m can reach
TREE_CLASS = 10
SOURCES = {'LDD': 'filtered-LDD', 'OSM': 'OSM', 'LDD+OSM': 'filtered-LDD+OSM'}


def edge_kernel(sx, sy, dist=a.BUFFER_DIST_M):
    """The kernel of c29_gee.py (that file needs the Earth Engine package, so the function is copied)."""
    n = int(math.ceil(dist / min(sx, sy) + 0.5))
    dx = np.maximum(0, np.abs(np.arange(-n, n + 1)) * sx - sx / 2)
    dy = np.maximum(0, np.abs(np.arange(-n, n + 1)) * sy - sy / 2)
    return dx[None, :] ** 2 + dy[:, None] ** 2 <= dist ** 2


def to_cells(fine):
    """Max of each 10 x 10 block: one pixel makes the whole cell count."""
    h, w = fine.shape
    return fine.reshape(h // FINE, FINE, w // FINE, FINE).max(axis=(1, 3))


def as_shapes(mask, transform):
    """The outline of the chosen pixels, in metres, so that the buffer rule of c29_access.py can be used."""
    found = [g for g, _ in features.shapes(mask.astype('uint8'), mask=mask, transform=transform)]
    gdf = gpd.GeoDataFrame.from_features([{'type': 'Feature', 'properties': {}, 'geometry': g} for g in found],
                                         crs=a.WGS84_CRS)
    return gdf.to_crs(a.TARGET_CRS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('boundary', 'worldpop', 'work-dir'):
        ap.add_argument('--' + name, required=True)
    ap.add_argument('--worldcover')
    args = ap.parse_args()
    work = Path(args.work_dir)
    to_utm = pyproj.Transformer.from_crs(a.WGS84_CRS, a.TARGET_CRS, always_xy=True)
    bounds = pyogrio.read_dataframe(args.boundary).to_crs(a.WGS84_CRS)
    prov, _ = a.load_province_boundary(bounds, PROVINCE, to_utm)

    with rasterio.open(args.worldpop) as src:
        w = from_bounds(*prov.bounds, transform=src.transform)
        r0, c0 = math.floor(w.row_off) - MARGIN, math.floor(w.col_off) - MARGIN
        r1, c1 = math.ceil(w.row_off + w.height) + MARGIN, math.ceil(w.col_off + w.width) + MARGIN
        win = rasterio.windows.Window.from_slices((r0, r1), (c0, c1))
        pop = src.read(1, window=win).astype('float64')
        pop[(pop == src.nodata) | ~np.isfinite(pop) | (pop < 0)] = 0
        grid = src.window_transform(win)
    fine = grid * Affine.scale(1 / FINE)
    shape10 = (pop.shape[0] * FINE, pop.shape[1] * FINE)
    cc, rr = np.meshgrid(np.arange(pop.shape[1]) + 0.5, np.arange(pop.shape[0]) + 0.5)
    lon, lat = grid.c + cc * grid.a, grid.f + rr * grid.e
    inside = a.shapely.contains_xy(prov, lon, lat)
    px, py = (np.asarray(v) for v in to_utm.transform(lon[inside], lat[inside]))
    people = pop[inside]
    total = people.sum()

    deg = grid.a
    sy = deg * 111320.0
    sx = sy * math.cos(math.radians(prov.centroid.y))
    kernel = edge_kernel(sx, sy)
    print(f'population {total:.2f} in {len(people)} cells; cell {sx:.1f} x {sy:.1f} m; kernel {kernel.shape} '
          f'with {int(kernel.sum())} cells')

    def by_kernel(cells):
        return float(people[binary_dilation(cells, structure=kernel)[inside]].sum())

    def by_buffer(shapes):
        return float(people[a.compute_within_mask(shapes, px, py)].sum())

    def pct(value):
        return round(value / total * 100, 1)

    rows = []
    for source, layer in SOURCES.items():
        parks = pyogrio.read_dataframe(work / f'parks_{PROVINCE}_{layer}.gpkg')
        for min_ha in (0.0, 0.5):
            kept = parks[parks['area_ha'] >= min_ha]
            geoms = kept.to_crs(a.WGS84_CRS).geometry
            ten = features.rasterize(geoms, out_shape=shape10, transform=fine, dtype='uint8').astype(bool)
            touched = features.rasterize(geoms, out_shape=shape10, transform=fine, dtype='uint8',
                                         all_touched=True).astype(bool)
            cells = to_cells(ten)
            polygon, pixels = by_buffer(kept), by_buffer(as_shapes(ten, fine))
            cell_shape, final = by_buffer(as_shapes(cells, grid)), by_kernel(cells)
            rows.append({
                'province': PROVINCE, 'source': source, 'min_ha': min_ha,
                'u601_filter': 'not_applicable' if source == 'OSM' else 'osm_overlap_10pct',
                'parks': len(kept), 'park_area_ha': round(kept['area_ha'].sum(), 1),
                'park_cells': int(cells.sum()), 'cells_area_ha': round(cells.sum() * sx * sy / 1e4, 1),
                'population_total': round(total, 2),
                'polygon_population': round(polygon, 2), 'polygon_pct': pct(polygon),
                'grid_population': round(final, 2), 'grid_pct': pct(final),
                'grid_minus_polygon_points': round((final - polygon) / total * 100, 1),
                'step_10m_pixels_points': round((pixels - polygon) / total * 100, 2),
                'step_max_to_cells_points': round((cell_shape - pixels) / total * 100, 2),
                'step_kernel_points': round((final - cell_shape) / total * 100, 2),
                'grid_pct_if_touched_pixels_count': pct(by_kernel(to_cells(touched)))})
            print('  ', *rows[-1].values())
    if args.worldcover:
        with rasterio.open(args.worldcover) as src:
            west, north = grid.c, grid.f
            box = (west, north + shape10[0] * fine.e, west + shape10[1] * fine.a, north)
            w = from_bounds(*box, transform=src.transform)
            print(f'   WorldCover pixel {src.res[0]:.10f} deg, window offset from its grid '
                  f'{w.col_off % 1:.3f}, {w.row_off % 1:.3f} pixels')
            classes = src.read(1, window=w, out_shape=shape10, resampling=Resampling.nearest)
        trees = to_cells(classes == TREE_CLASS)
        value = by_kernel(trees)
        print(f'   tree proxy (b) here: {value:.0f} of {total:.0f} ({pct(value)}%), tree cells in the province '
              f'{int((trees & inside).sum())}')
    with open(HERE / 'out' / 'c29-park-grid-results.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()

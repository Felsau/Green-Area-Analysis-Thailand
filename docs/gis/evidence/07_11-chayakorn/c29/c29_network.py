#!/usr/bin/env python3
"""Evaluate walking distance along the OSM road network to parks in Bangkok.

Optional task C29-4: compares 300 m OSM road-network walking accessibility against
the straight-line 300 m accessibility computed by c29_access.py for BangkokMetropolis.

Method:
1. Walkable graph: Read OSM ways from the Thailand .osm.pbf extract with pyosmium,
   keeping ways whose nodes fall within the province boundary (optionally clipped
   to --bbox) buffered by 1 km. Include highway in {footway, path, pedestrian,
   steps, living_street, residential, service, unclassified, tertiary, tertiary_link,
   secondary, secondary_link, primary, primary_link, trunk, trunk_link, track,
   cycleway}; drop motorway, motorway_link, construction, proposed, foot=no, and
   access=private/no (unless foot=yes). Build an undirected graph with edge lengths
   in metres in EPSG:32647.
2. Park entry nodes: For each park source (LDD, OSM, LDD+OSM) and each size
   threshold (all, >=0.5 ha, >=1 ha), identify graph nodes inside a park polygon
   or within 20 m of its boundary using shapely.STRtree (dwithin=20 m).
3. Multi-source shortest distance: Run scipy.sparse.csgraph.dijkstra with
   indices=entry_nodes, min_only=True, limit=300.0 to get shortest network
   distance from any park entry node to every graph node up to 300 m.
4. Population snapping: Snap each WorldPop 2020 pixel centroid inside the province
   to its nearest graph node using scipy.spatial.cKDTree in EPSG:32647. Total
   network distance = snap distance + node distance; reachable if <= 300 m.
   Pixels with snap distance > 100 m count as unreachable (unsnapped) and are
   reported separately as count and population.
5. Output CSV: Write province, source, size, pop_total, pop_within_network,
   pct_within_network, pop_within_straight (recomputed as in c29_access.py on
   the same pixels), pct_within_straight, ratio_network_to_straight, parks,
   entry_nodes, graph_nodes, graph_edges, unsnapped_pixels, unsnapped_pop.
6. Logging: Log step timings and counts/percentages in ASCII-safe form to both
   the log file and stdout.
"""

from __future__ import annotations

import argparse
import glob
import logging
import os
import sys
import time
from typing import Mapping, Sequence

import geopandas as gpd
import numpy as np
import osmium
import pandas as pd
import pyogrio
import pyproj
import rasterio
from rasterio.windows import Window, from_bounds
import scipy.sparse as sp
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
import shapely
from shapely.ops import transform as shapely_transform


TARGET_CRS = "EPSG:32647"
WGS84_CRS = "EPSG:4326"
BUFFER_DIST_M = 300.0
GRAPH_BOUNDARY_BUFFER_M = 1000.0
ENTRY_BUFFER_M = 20.0
MAX_SNAP_DIST_M = 100.0
MIN_EDGE_LEN_M = 1e-6

SIZE_THRESHOLDS: list[tuple[str, float]] = [
    ("all", 0.0),
    ("0.5ha", 0.5),
    ("1ha", 1.0),
]

WALKABLE_HIGHWAYS: frozenset[str] = frozenset(
    {
        "footway",
        "path",
        "pedestrian",
        "steps",
        "living_street",
        "residential",
        "service",
        "unclassified",
        "tertiary",
        "tertiary_link",
        "secondary",
        "secondary_link",
        "primary",
        "primary_link",
        "trunk",
        "trunk_link",
        "track",
        "cycleway",
    }
)

DEFAULT_PARKS: list[str] = [
    "out/parks_BangkokMetropolis_LDD.gpkg",
    "out/parks_BangkokMetropolis_OSM.gpkg",
    "out/parks_BangkokMetropolis_LDD+OSM.gpkg",
]


def resolve_default_pbf(folder: str = "downloads/osm") -> str | None:
    """Locate the default .osm.pbf file inside downloads/osm if present."""
    matches = sorted(glob.glob(os.path.join(folder, "*.osm.pbf")))
    return matches[0] if matches else None


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    default_pbf = resolve_default_pbf()
    parser = argparse.ArgumentParser(
        description=(
            "Compare 300 m OSM road-network walking distance to parks against "
            "straight-line 300 m accessibility in Bangkok."
        )
    )
    parser.add_argument(
        "--pbf",
        default=default_pbf,
        help="Path to Thailand .osm.pbf file (default: .osm.pbf in downloads/osm).",
    )
    parser.add_argument(
        "--boundary",
        default="thailand_main.json",
        help="Path to GeoJSON province boundaries (NAME_1, EPSG:4326).",
    )
    parser.add_argument(
        "--province",
        default="BangkokMetropolis",
        help="Province name matching NAME_1 in --boundary.",
    )
    parser.add_argument(
        "--worldpop",
        default="downloads/worldpop/tha_ppp_2020.tif",
        help="Path to WorldPop 2020 GeoTIFF raster (EPSG:4326).",
    )
    parser.add_argument(
        "--parks",
        nargs="+",
        default=DEFAULT_PARKS,
        help="Merged park GeoPackage paths (one row per park).",
    )
    parser.add_argument(
        "--out",
        default="out/c29-network-results.csv",
        help="Output CSV path.",
    )
    parser.add_argument(
        "--log",
        default="out/c29-network-run.log",
        help="Output log file path.",
    )
    parser.add_argument(
        "--max-snap-m",
        type=float,
        default=MAX_SNAP_DIST_M,
        help="Pixels farther than this from the nearest graph node count as unreachable. "
             "100 m is our own choice (not from a source); use inf for no limit.",
    )
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        default=None,
        metavar=("MINX", "MINY", "MAXX", "MAXY"),
        help="Optional test bounding box (minx miny maxx maxy in EPSG:4326).",
    )
    return parser.parse_args(argv)


def setup_logger(log_path: str) -> logging.Logger:
    """Configure an ASCII-safe logger writing to both stdout and log_path."""
    parent = os.path.dirname(log_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    # Ensure cp874 / narrow Windows consoles never crash on unencodable chars.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass

    logger = logging.getLogger("c29_network")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    file_handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)
    return logger


def safe_ascii(text: object) -> str:
    """Convert text to ASCII-safe string for console and log compatibility."""
    return str(text).encode("ascii", errors="replace").decode("ascii")


# copied from c29_access.py
def load_province_boundary(
    boundaries_gdf: gpd.GeoDataFrame,
    province: str,
    to_32647: pyproj.Transformer,
) -> tuple[shapely.Geometry, shapely.Geometry]:
    """Return province polygon in EPSG:4326 and EPSG:32647."""
    subset = boundaries_gdf[boundaries_gdf["NAME_1"] == province]
    if subset.empty:
        raise ValueError(f"Province {province!r} not found in boundaries NAME_1.")
    geom_4326 = shapely.unary_union(subset.geometry.values)
    if not shapely.is_valid(geom_4326):
        geom_4326 = shapely.make_valid(geom_4326)

    geom_32647 = shapely_transform(to_32647.transform, geom_4326)
    if not shapely.is_valid(geom_32647):
        geom_32647 = shapely.make_valid(geom_32647)
    return geom_4326, geom_32647


# copied from c29_access.py
def extract_province_population(
    worldpop_path: str,
    prov_geom_4326: shapely.Geometry,
    to_32647: pyproj.Transformer,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Read WorldPop window for province and return (x_32647, y_32647, pop, total_pop)."""
    minx, miny, maxx, maxy = prov_geom_4326.bounds
    with rasterio.open(worldpop_path) as src:
        raw_win = from_bounds(minx, miny, maxx, maxy, transform=src.transform)
        row_off = max(0, int(np.floor(raw_win.row_off)))
        col_off = max(0, int(np.floor(raw_win.col_off)))
        row_stop = min(src.height, int(np.ceil(raw_win.row_off + raw_win.height)))
        col_stop = min(src.width, int(np.ceil(raw_win.col_off + raw_win.width)))

        if row_stop <= row_off or col_stop <= col_off:
            empty = np.array([], dtype=np.float64)
            return empty, empty, empty, 0.0

        win = Window.from_slices((row_off, row_stop), (col_off, col_stop))
        arr = src.read(1, window=win).astype(np.float64)
        win_transform = src.window_transform(win)
        nodata = src.nodata

    if nodata is not None and not np.isnan(nodata):
        arr[arr == nodata] = 0.0
    arr[~np.isfinite(arr)] = 0.0
    arr[arr < 0.0] = 0.0

    cols = np.arange(win.width, dtype=np.float64) + 0.5
    rows = np.arange(win.height, dtype=np.float64) + 0.5
    cc, rr = np.meshgrid(cols, rows)

    lon = win_transform.c + cc * win_transform.a + rr * win_transform.b
    lat = win_transform.f + cc * win_transform.d + rr * win_transform.e

    lon_flat = lon.ravel()
    lat_flat = lat.ravel()
    pop_flat = arr.ravel()

    shapely.prepare(prov_geom_4326)
    in_prov = shapely.contains_xy(prov_geom_4326, lon_flat, lat_flat)
    if not np.any(in_prov):
        empty = np.array([], dtype=np.float64)
        return empty, empty, empty, 0.0

    lon_in = lon_flat[in_prov]
    lat_in = lat_flat[in_prov]
    pop_in = pop_flat[in_prov]

    px_32647, py_32647 = to_32647.transform(lon_in, lat_in)
    px_32647 = np.asarray(px_32647, dtype=np.float64)
    py_32647 = np.asarray(py_32647, dtype=np.float64)
    total_pop = float(np.sum(pop_in, dtype=np.float64))
    return px_32647, py_32647, pop_in, total_pop


# copied from c29_access.py
def compute_within_mask(
    kept_parks: gpd.GeoDataFrame,
    px_32647: np.ndarray,
    py_32647: np.ndarray,
) -> np.ndarray:
    """Return boolean mask of pixel centres inside 300 m buffer union of kept parks."""
    if kept_parks.empty or len(px_32647) == 0:
        return np.zeros(len(px_32647), dtype=bool)
    buffered = kept_parks.geometry.buffer(BUFFER_DIST_M).values
    buf_union = shapely.unary_union(buffered)
    shapely.prepare(buf_union)
    return shapely.contains_xy(buf_union, px_32647, py_32647)


def clip_boundary_to_bbox(
    geom_4326: shapely.Geometry,
    bbox: Sequence[float] | None,
    to_32647: pyproj.Transformer,
) -> tuple[shapely.Geometry, shapely.Geometry]:
    """Optionally clip EPSG:4326 boundary to (minx, miny, maxx, maxy) and project."""
    clipped_4326 = geom_4326
    if bbox is not None:
        minx, miny, maxx, maxy = (float(v) for v in bbox)
        if minx >= maxx or miny >= maxy:
            raise ValueError(f"Invalid --bbox (expected minx < maxx and miny < maxy): {bbox}")
        clipped_4326 = geom_4326.intersection(shapely.box(minx, miny, maxx, maxy))
        if clipped_4326.is_empty:
            raise ValueError(f"Province boundary intersection with --bbox {bbox} is empty.")
        if not shapely.is_valid(clipped_4326):
            clipped_4326 = shapely.make_valid(clipped_4326)

    clipped_32647 = shapely_transform(to_32647.transform, clipped_4326)
    if not shapely.is_valid(clipped_32647):
        clipped_32647 = shapely.make_valid(clipped_32647)
    return clipped_4326, clipped_32647


def is_walkable_tags(tags: Mapping[str, str]) -> bool:
    """Return True if an OSM way's tags match the walkable road-network rules."""
    highway = tags.get("highway")
    if highway is None:
        return False
    highway_norm = highway.strip().lower()
    if highway_norm not in WALKABLE_HIGHWAYS:
        return False

    foot = tags.get("foot")
    foot_norm = foot.strip().lower() if foot is not None else ""
    if foot_norm == "no":
        return False

    access = tags.get("access")
    access_norm = access.strip().lower() if access is not None else ""
    if access_norm in ("private", "no") and foot_norm != "yes":
        return False

    return True


class WalkableWayHandler(osmium.SimpleHandler):
    """Stream OSM ways from PBF and retain walkable candidates inside bbox."""

    def __init__(self, bbox_4326: tuple[float, float, float, float]) -> None:
        super().__init__()
        self.minx, self.miny, self.maxx, self.maxy = bbox_4326
        self.ways_scanned = 0
        self.ways_walkable = 0
        self.candidate_ways: list[tuple[list[int], list[float], list[float]]] = []

    def way(self, w: osmium.osm.Way) -> None:
        self.ways_scanned += 1
        if not is_walkable_tags(w.tags):
            return
        self.ways_walkable += 1

        refs: list[int] = []
        lons: list[float] = []
        lats: list[float] = []
        any_in_bbox = False

        minx, miny, maxx, maxy = self.minx, self.miny, self.maxx, self.maxy
        for n in w.nodes:
            loc = n.location
            if not loc.valid():
                continue
            lon = loc.lon
            lat = loc.lat
            refs.append(n.ref)
            lons.append(lon)
            lats.append(lat)
            if not any_in_bbox and (minx <= lon <= maxx and miny <= lat <= maxy):
                any_in_bbox = True

        if any_in_bbox and len(refs) >= 2:
            self.candidate_ways.append((refs, lons, lats))


def build_walkable_graph(
    edges: np.ndarray,
    node_coords: np.ndarray,
) -> tuple[sp.csr_matrix, np.ndarray, int]:
    """Build an undirected CSR graph with Euclidean edge lengths in metres.

    Args:
        edges: Integer array of shape (M, 2) with 0-based node indices (u, v).
        node_coords: Float array of shape (N, 2) in EPSG:32647 metres.

    Returns:
        (adj_csr, node_coords, n_unique_undirected_edges).
    """
    coords = np.asarray(node_coords, dtype=np.float64)
    n_nodes = len(coords)
    if n_nodes == 0 or len(edges) == 0:
        return sp.csr_matrix((n_nodes, n_nodes), dtype=np.float64), coords, 0

    edges_arr = np.asarray(edges, dtype=np.int64)
    if edges_arr.ndim != 2 or edges_arr.shape[1] != 2:
        raise ValueError(f"Expected edges shape (M, 2), got {edges_arr.shape}")

    u = edges_arr[:, 0]
    v = edges_arr[:, 1]
    valid = u != v
    if not np.any(valid):
        return sp.csr_matrix((n_nodes, n_nodes), dtype=np.float64), coords, 0

    u = u[valid]
    v = v[valid]

    a = np.minimum(u, v)
    b = np.maximum(u, v)
    dx = coords[b, 0] - coords[a, 0]
    dy = coords[b, 1] - coords[a, 1]
    lengths = np.hypot(dx, dy)
    # scipy.sparse.csgraph.dijkstra treats explicit zeros as absent edges.
    lengths = np.maximum(lengths, MIN_EDGE_LEN_M)

    # Deduplicate parallel undirected edges keeping the shortest length.
    keys = a * np.int64(n_nodes) + b
    order = np.argsort(keys, kind="mergesort")
    keys_s = keys[order]
    a_s = a[order]
    b_s = b[order]
    len_s = lengths[order]

    uniq_mask = np.empty(len(keys_s), dtype=bool)
    uniq_mask[0] = True
    uniq_mask[1:] = keys_s[1:] != keys_s[:-1]
    starts = np.flatnonzero(uniq_mask)

    a_u = a_s[starts]
    b_u = b_s[starts]
    len_u = np.minimum.reduceat(len_s, starts)
    n_unique_edges = int(len(a_u))

    rows = np.concatenate([a_u, b_u])
    cols = np.concatenate([b_u, a_u])
    data = np.concatenate([len_u, len_u])
    graph = sp.csr_matrix((data, (rows, cols)), shape=(n_nodes, n_nodes), dtype=np.float64)
    return graph, coords, n_unique_edges


def load_osm_walkable_graph(
    pbf_path: str,
    boundary_32647: shapely.Geometry,
    to_32647: pyproj.Transformer,
    to_4326: pyproj.Transformer,
    buffer_m: float = GRAPH_BOUNDARY_BUFFER_M,
) -> tuple[sp.csr_matrix, np.ndarray, int, dict[str, int]]:
    """Read walkable OSM ways within boundary buffered by 1 km and build CSR graph."""
    if not os.path.exists(pbf_path):
        raise FileNotFoundError(f"OSM PBF file not found: {pbf_path}")

    buf_32647 = boundary_32647.buffer(buffer_m)
    buf_4326 = shapely_transform(to_4326.transform, buf_32647)
    if not shapely.is_valid(buf_4326):
        buf_4326 = shapely.make_valid(buf_4326)

    handler = WalkableWayHandler(buf_4326.bounds)
    handler.apply_file(pbf_path, locations=True)

    stats = {
        "ways_scanned": handler.ways_scanned,
        "ways_walkable": handler.ways_walkable,
        "ways_in_bbox": len(handler.candidate_ways),
    }
    if not handler.candidate_ways:
        empty_coords = np.empty((0, 2), dtype=np.float64)
        return sp.csr_matrix((0, 0), dtype=np.float64), empty_coords, 0, stats

    node_lon: dict[int, float] = {}
    node_lat: dict[int, float] = {}
    for refs, lons, lats in handler.candidate_ways:
        for nid, lon, lat in zip(refs, lons, lats):
            if nid not in node_lon:
                node_lon[nid] = lon
                node_lat[nid] = lat

    all_nids = np.fromiter(node_lon.keys(), dtype=np.int64, count=len(node_lon))
    all_lons = np.fromiter(node_lon.values(), dtype=np.float64, count=len(node_lon))
    all_lats = np.fromiter(node_lat.values(), dtype=np.float64, count=len(node_lat))

    shapely.prepare(buf_4326)
    in_buf = shapely.contains_xy(buf_4326, all_lons, all_lats)
    kept_nids = all_nids[in_buf]
    kept_lons = all_lons[in_buf]
    kept_lats = all_lats[in_buf]

    if len(kept_nids) == 0:
        empty_coords = np.empty((0, 2), dtype=np.float64)
        return sp.csr_matrix((0, 0), dtype=np.float64), empty_coords, 0, stats

    nid_to_idx = {int(nid): idx for idx, nid in enumerate(kept_nids.tolist())}
    raw_u: list[int] = []
    raw_v: list[int] = []
    for refs, _, _ in handler.candidate_ways:
        prev_idx = nid_to_idx.get(refs[0])
        for nid in refs[1:]:
            curr_idx = nid_to_idx.get(nid)
            if prev_idx is not None and curr_idx is not None and prev_idx != curr_idx:
                raw_u.append(prev_idx)
                raw_v.append(curr_idx)
            prev_idx = curr_idx

    if not raw_u:
        empty_coords = np.empty((0, 2), dtype=np.float64)
        return sp.csr_matrix((0, 0), dtype=np.float64), empty_coords, 0, stats

    u_arr = np.asarray(raw_u, dtype=np.int64)
    v_arr = np.asarray(raw_v, dtype=np.int64)
    used_nodes, inverse = np.unique(np.concatenate([u_arr, v_arr]), return_inverse=True)
    n_seg = len(u_arr)
    compact_edges = np.column_stack([inverse[:n_seg], inverse[n_seg:]])

    xs, ys = to_32647.transform(kept_lons[used_nodes], kept_lats[used_nodes])
    node_coords = np.column_stack([np.asarray(xs, dtype=np.float64), np.asarray(ys, dtype=np.float64)])

    graph, node_coords, n_edges = build_walkable_graph(compact_edges, node_coords)
    return graph, node_coords, n_edges, stats


def find_park_entry_nodes(
    node_coords: np.ndarray,
    parks_gdf: gpd.GeoDataFrame,
    entry_buffer_m: float = ENTRY_BUFFER_M,
    node_tree: shapely.STRtree | None = None,
) -> np.ndarray:
    """Return sorted unique graph node indices inside or within 20 m of park polygons."""
    if len(node_coords) == 0 or parks_gdf.empty:
        return np.array([], dtype=np.int64)

    if node_tree is None:
        node_tree = shapely.STRtree(shapely.points(node_coords))

    park_geoms = parks_gdf.geometry.values
    _, node_indices = node_tree.query(park_geoms, predicate="dwithin", distance=entry_buffer_m)
    if len(node_indices) == 0:
        return np.array([], dtype=np.int64)
    return np.unique(node_indices).astype(np.int64)


def compute_network_node_distances(
    graph: sp.csr_matrix,
    entry_nodes: np.ndarray,
    max_dist_m: float = BUFFER_DIST_M,
) -> np.ndarray:
    """Compute multi-source shortest network distance from entry_nodes up to max_dist_m."""
    n_nodes = graph.shape[0]
    if n_nodes == 0 or len(entry_nodes) == 0:
        return np.full(n_nodes, np.inf, dtype=np.float64)

    dist = dijkstra(
        csgraph=graph,
        directed=False,
        indices=entry_nodes,
        min_only=True,
        limit=max_dist_m,
    )
    return np.asarray(dist, dtype=np.float64)


def snap_population_to_graph(
    px_32647: np.ndarray,
    py_32647: np.ndarray,
    node_coords: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Snap each population centroid in EPSG:32647 to its nearest graph node."""
    n_pixels = len(px_32647)
    if n_pixels == 0:
        return np.array([], dtype=np.float64), np.array([], dtype=np.int64)
    if len(node_coords) == 0:
        return np.full(n_pixels, np.inf, dtype=np.float64), np.zeros(n_pixels, dtype=np.int64)

    tree = cKDTree(node_coords)
    pixel_xy = np.column_stack([px_32647, py_32647])
    snap_dist, nearest_node = tree.query(pixel_xy)
    return np.asarray(snap_dist, dtype=np.float64), np.asarray(nearest_node, dtype=np.int64)


def classify_population_network(
    snap_dist: np.ndarray,
    nearest_node: np.ndarray,
    node_dist: np.ndarray,
    max_walk_m: float = BUFFER_DIST_M,
    max_snap_m: float = MAX_SNAP_DIST_M,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Classify pixels as reachable within max_walk_m or unsnapped (snap > max_snap_m)."""
    n_pixels = len(snap_dist)
    unsnapped_mask = snap_dist > max_snap_m
    network_dist = np.full(n_pixels, np.inf, dtype=np.float64)

    snapped = ~unsnapped_mask
    if np.any(snapped) and len(node_dist) > 0:
        network_dist[snapped] = snap_dist[snapped] + node_dist[nearest_node[snapped]]

    within_network_mask = snapped & (network_dist <= max_walk_m)
    return within_network_mask, unsnapped_mask, network_dist


def evaluate_accessibility(
    parks_gdf: gpd.GeoDataFrame,
    px_32647: np.ndarray,
    py_32647: np.ndarray,
    pop_in: np.ndarray,
    graph: sp.csr_matrix,
    node_coords: np.ndarray,
    snap_dist: np.ndarray,
    nearest_node: np.ndarray,
    node_tree: shapely.STRtree | None = None,
    max_walk_m: float = BUFFER_DIST_M,
    max_snap_m: float = MAX_SNAP_DIST_M,
    entry_buffer_m: float = ENTRY_BUFFER_M,
) -> dict[str, object]:
    """Evaluate network and straight-line park accessibility on identical pixels."""
    entry_nodes = find_park_entry_nodes(
        node_coords=node_coords,
        parks_gdf=parks_gdf,
        entry_buffer_m=entry_buffer_m,
        node_tree=node_tree,
    )
    node_dist = compute_network_node_distances(
        graph=graph,
        entry_nodes=entry_nodes,
        max_dist_m=max_walk_m,
    )
    within_net_mask, unsnapped_mask, network_dist = classify_population_network(
        snap_dist=snap_dist,
        nearest_node=nearest_node,
        node_dist=node_dist,
        max_walk_m=max_walk_m,
        max_snap_m=max_snap_m,
    )
    within_str_mask = compute_within_mask(parks_gdf, px_32647, py_32647)

    pop_total = float(np.sum(pop_in, dtype=np.float64)) if len(pop_in) > 0 else 0.0
    pop_within_net = (
        float(np.sum(pop_in[within_net_mask], dtype=np.float64)) if len(pop_in) > 0 else 0.0
    )
    pop_within_str = (
        float(np.sum(pop_in[within_str_mask], dtype=np.float64)) if len(pop_in) > 0 else 0.0
    )
    unsnapped_pixels = int(np.sum(unsnapped_mask))
    unsnapped_pop = (
        float(np.sum(pop_in[unsnapped_mask], dtype=np.float64)) if len(pop_in) > 0 else 0.0
    )

    pct_net = (pop_within_net / pop_total) * 100.0 if pop_total > 0.0 else 0.0
    pct_str = (pop_within_str / pop_total) * 100.0 if pop_total > 0.0 else 0.0
    ratio = (pop_within_net / pop_within_str) if pop_within_str > 0.0 else 0.0

    return {
        "parks": int(len(parks_gdf)),
        "entry_nodes": int(len(entry_nodes)),
        "pop_total": pop_total,
        "pop_within_network": pop_within_net,
        "pct_within_network": pct_net,
        "pop_within_straight": pop_within_str,
        "pct_within_straight": pct_str,
        "ratio_network_to_straight": ratio,
        "unsnapped_pixels": unsnapped_pixels,
        "unsnapped_pop": unsnapped_pop,
        "within_network_mask": within_net_mask,
        "within_straight_mask": within_str_mask,
        "unsnapped_mask": unsnapped_mask,
        "network_dist": network_dist,
    }


def infer_park_source(path: str, province: str) -> str:
    """Derive source label (LDD, OSM, LDD+OSM) from park GeoPackage filename."""
    stem = os.path.splitext(os.path.basename(path))[0]
    prefix = f"parks_{province}_"
    if stem.startswith(prefix):
        return stem[len(prefix) :]
    if "LDD+OSM" in stem:
        return "LDD+OSM"
    if "_" in stem:
        return stem.rsplit("_", 1)[-1]
    return stem


def load_parks_gpkg(path: str, logger: logging.Logger) -> gpd.GeoDataFrame:
    """Load a merged parks GeoPackage in EPSG:32647 and ensure area_ha exists."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Park GeoPackage not found: {path}")

    gdf = pyogrio.read_dataframe(path)
    cols = [safe_ascii(c) for c in gdf.columns]
    logger.info("Loaded parks from %s: rows=%d, columns=%s", safe_ascii(path), len(gdf), cols)

    if gdf.crs is None:
        gdf = gdf.set_crs(TARGET_CRS)
    elif gdf.crs.to_string() != TARGET_CRS:
        gdf = gdf.to_crs(TARGET_CRS)

    gdf = gdf[gdf.geometry.notna() & (~gdf.geometry.is_empty)].copy()

    if "area_ha" in gdf.columns:
        gdf["area_ha"] = pd.to_numeric(gdf["area_ha"], errors="coerce").fillna(0.0)
    elif "AREA_HA" in gdf.columns:
        gdf["area_ha"] = pd.to_numeric(gdf["AREA_HA"], errors="coerce").fillna(0.0)
    elif "area_m2" in gdf.columns:
        gdf["area_ha"] = pd.to_numeric(gdf["area_m2"], errors="coerce").fillna(0.0) / 10000.0
    else:
        gdf["area_ha"] = gdf.geometry.area / 10000.0
        logger.info("Computed area_ha from geometry area for %s", safe_ascii(path))

    return gdf.reset_index(drop=True)


def run_pipeline(args: argparse.Namespace, logger: logging.Logger) -> pd.DataFrame:
    """Execute the full network-vs-straight-line comparison pipeline."""
    t_total = time.perf_counter()

    if not args.pbf:
        raise FileNotFoundError(
            "No --pbf provided and no .osm.pbf file found in downloads/osm."
        )

    to_32647 = pyproj.Transformer.from_crs(WGS84_CRS, TARGET_CRS, always_xy=True)
    to_4326 = pyproj.Transformer.from_crs(TARGET_CRS, WGS84_CRS, always_xy=True)

    # Step 0: Boundary and WorldPop 2020 population extraction.
    t0 = time.perf_counter()
    boundaries_gdf = pyogrio.read_dataframe(args.boundary)
    if boundaries_gdf.crs is None:
        boundaries_gdf = boundaries_gdf.set_crs(WGS84_CRS)
    elif boundaries_gdf.crs.to_string() != WGS84_CRS:
        boundaries_gdf = boundaries_gdf.to_crs(WGS84_CRS)

    prov_4326, prov_32647 = load_province_boundary(boundaries_gdf, args.province, to_32647)
    if args.bbox is not None:
        prov_4326, prov_32647 = clip_boundary_to_bbox(prov_4326, args.bbox, to_32647)
        logger.info("Applied test --bbox (EPSG:4326): %s", list(args.bbox))

    px_32647, py_32647, pop_in, pop_total = extract_province_population(
        args.worldpop, prov_4326, to_32647
    )
    n_pixels = len(px_32647)
    logger.info(
        "Step 0 [boundary+worldpop]: province=%s, pixels=%d, pop_total=%.2f, elapsed=%.2fs",
        safe_ascii(args.province),
        n_pixels,
        pop_total,
        time.perf_counter() - t0,
    )

    # Step 1: Build walkable OSM graph inside boundary + 1 km buffer.
    t1 = time.perf_counter()
    graph, node_coords, n_edges, pbf_stats = load_osm_walkable_graph(
        pbf_path=args.pbf,
        boundary_32647=prov_32647,
        to_32647=to_32647,
        to_4326=to_4326,
        buffer_m=GRAPH_BOUNDARY_BUFFER_M,
    )
    n_nodes = len(node_coords)
    logger.info(
        "Step 1 [osm_graph]: ways_scanned=%d, walkable=%d, in_bbox=%d, "
        "graph_nodes=%d, graph_edges=%d, elapsed=%.2fs",
        pbf_stats["ways_scanned"],
        pbf_stats["ways_walkable"],
        pbf_stats["ways_in_bbox"],
        n_nodes,
        n_edges,
        time.perf_counter() - t1,
    )

    # Step 2: Prebuild node STRtree and snap WorldPop pixels to graph.
    t2 = time.perf_counter()
    node_tree = shapely.STRtree(shapely.points(node_coords)) if n_nodes > 0 else None
    snap_dist, nearest_node = snap_population_to_graph(px_32647, py_32647, node_coords)
    unsnapped_mask = snap_dist > args.max_snap_m
    unsnapped_pixels = int(np.sum(unsnapped_mask))
    unsnapped_pop = (
        float(np.sum(pop_in[unsnapped_mask], dtype=np.float64)) if n_pixels > 0 else 0.0
    )
    unsnapped_px_pct = (unsnapped_pixels / n_pixels) * 100.0 if n_pixels > 0 else 0.0
    unsnapped_pop_pct = (unsnapped_pop / pop_total) * 100.0 if pop_total > 0.0 else 0.0
    logger.info(
        "Step 2 [snap_pixels]: unsnapped_pixels=%d/%d (%.2f%%), "
        "unsnapped_pop=%.2f/%.2f (%.2f%%), elapsed=%.2fs",
        unsnapped_pixels,
        n_pixels,
        unsnapped_px_pct,
        unsnapped_pop,
        pop_total,
        unsnapped_pop_pct,
        time.perf_counter() - t2,
    )

    # Step 3: Evaluate each park source and size threshold.
    rows: list[dict[str, object]] = []
    filter_geom = prov_32647.buffer(BUFFER_DIST_M) if args.bbox is not None else None
    if filter_geom is not None:
        shapely.prepare(filter_geom)

    for park_path in args.parks:
        source = infer_park_source(park_path, args.province)
        parks_all = load_parks_gpkg(park_path, logger)
        if filter_geom is not None and not parks_all.empty:
            keep_mask = shapely.intersects(parks_all.geometry.values, filter_geom)
            parks_all = parks_all[keep_mask].reset_index(drop=True)
            logger.info(
                "Filtered %s parks to bbox+300m: %d parks kept",
                safe_ascii(source),
                len(parks_all),
            )

        for size_label, min_ha in SIZE_THRESHOLDS:
            t_case = time.perf_counter()
            kept_parks = parks_all[parks_all["area_ha"] >= min_ha]
            metrics = evaluate_accessibility(
                parks_gdf=kept_parks,
                px_32647=px_32647,
                py_32647=py_32647,
                pop_in=pop_in,
                graph=graph,
                node_coords=node_coords,
                snap_dist=snap_dist,
                nearest_node=nearest_node,
                node_tree=node_tree,
                max_walk_m=BUFFER_DIST_M,
                max_snap_m=args.max_snap_m,
                entry_buffer_m=ENTRY_BUFFER_M,
            )

            row = {
                "province": args.province,
                "source": source,
                "size": size_label,
                "max_snap_m": args.max_snap_m,
                "pop_total": round(float(metrics["pop_total"]), 2),
                "pop_within_network": round(float(metrics["pop_within_network"]), 2),
                "pct_within_network": round(float(metrics["pct_within_network"]), 2),
                "pop_within_straight": round(float(metrics["pop_within_straight"]), 2),
                "pct_within_straight": round(float(metrics["pct_within_straight"]), 2),
                "ratio_network_to_straight": round(
                    float(metrics["ratio_network_to_straight"]), 4
                ),
                "parks": int(metrics["parks"]),
                "entry_nodes": int(metrics["entry_nodes"]),
                "graph_nodes": int(n_nodes),
                "graph_edges": int(n_edges),
                "unsnapped_pixels": int(metrics["unsnapped_pixels"]),
                "unsnapped_pop": round(float(metrics["unsnapped_pop"]), 2),
            }
            rows.append(row)

            entry_pct = (row["entry_nodes"] / n_nodes) * 100.0 if n_nodes > 0 else 0.0
            logger.info(
                "Result [%s | %s]: parks=%d, entry_nodes=%d (%.2f%%), "
                "net=%.2f (%.2f%%), straight=%.2f (%.2f%%), ratio=%.4f, "
                "unsnapped_px=%d (%.2f%%), unsnapped_pop=%.2f (%.2f%%), elapsed=%.2fs",
                safe_ascii(source),
                size_label,
                row["parks"],
                row["entry_nodes"],
                entry_pct,
                row["pop_within_network"],
                row["pct_within_network"],
                row["pop_within_straight"],
                row["pct_within_straight"],
                row["ratio_network_to_straight"],
                row["unsnapped_pixels"],
                unsnapped_px_pct,
                row["unsnapped_pop"],
                unsnapped_pop_pct,
                time.perf_counter() - t_case,
            )

    columns = [
        "province",
        "source",
        "size",
        "max_snap_m",
        "pop_total",
        "pop_within_network",
        "pct_within_network",
        "pop_within_straight",
        "pct_within_straight",
        "ratio_network_to_straight",
        "parks",
        "entry_nodes",
        "graph_nodes",
        "graph_edges",
        "unsnapped_pixels",
        "unsnapped_pop",
    ]
    df = pd.DataFrame(rows, columns=columns)

    out_dir = os.path.dirname(args.out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    df.to_csv(args.out, index=False, encoding="utf-8")

    logger.info(
        "Completed in %.2fs. CSV written to %s",
        time.perf_counter() - t_total,
        safe_ascii(args.out),
    )
    return df


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    logger = setup_logger(args.log)
    run_pipeline(args, logger)


if __name__ == "__main__":
    main()

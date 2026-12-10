"""Synthetic unit tests for c29_network.py (no external data required)."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
from shapely.geometry import box

from c29_network import (
    TARGET_CRS,
    build_walkable_graph,
    evaluate_accessibility,
    is_walkable_tags,
    snap_population_to_graph,
)


def _make_synthetic_case():
    """Create a tiny synthetic park, road graph, and 3-pixel population grid in EPSG:32647.

    Park: square [0, 100] x [0, 100] (1.0 ha).
    Graph nodes:
      0: (100, 50)  - on park boundary (entry node)
      1: (350, 50)  - 250 m east of node 0 along road
      2: (150, 50)  - 50 m east of node 0 (> 20 m from park)
      3: (150, 350) - 300 m north of node 2
      4: (50, 350)  - 100 m west of node 3 (total road distance from node 0 = 450 m;
                      straight-line distance to park top edge y=100 is 250 m)
    Pixels:
      A: (350, 50), pop=100  -> 250 m along road (within)
      B: (50, 350), pop=200  -> 250 m straight-line, 450 m by road (not within network, within straight)
      C: (-150, 50), pop=50  -> nearest node is 250 m away (> 100 m snap limit -> unsnapped)
    """
    parks_gdf = gpd.GeoDataFrame(
        {"area_ha": [1.0]},
        geometry=[box(0.0, 0.0, 100.0, 100.0)],
        crs=TARGET_CRS,
    )
    node_coords = np.array(
        [
            [100.0, 50.0],
            [350.0, 50.0],
            [150.0, 50.0],
            [150.0, 350.0],
            [50.0, 350.0],
        ],
        dtype=np.float64,
    )
    edges = np.array(
        [
            [0, 1],
            [0, 2],
            [2, 3],
            [3, 4],
        ],
        dtype=np.int64,
    )
    px = np.array([350.0, 50.0, -150.0], dtype=np.float64)
    py = np.array([50.0, 350.0, 50.0], dtype=np.float64)
    pop = np.array([100.0, 200.0, 50.0], dtype=np.float64)
    return parks_gdf, node_coords, edges, px, py, pop


def test_network_vs_straight_and_unsnapped():
    """Verify 250 m road pixel within, 450 m detour pixel excluded, and >100 m snap unsnapped."""
    parks_gdf, node_coords, edges, px, py, pop = _make_synthetic_case()

    graph, coords, n_edges = build_walkable_graph(edges, node_coords)
    assert len(coords) == 5
    assert n_edges == 4

    snap_dist, nearest_node = snap_population_to_graph(px, py, coords)
    res = evaluate_accessibility(
        parks_gdf=parks_gdf,
        px_32647=px,
        py_32647=py,
        pop_in=pop,
        graph=graph,
        node_coords=coords,
        snap_dist=snap_dist,
        nearest_node=nearest_node,
    )

    # Pixel A: within network & straight; Pixel B: within straight only; Pixel C: unsnapped.
    assert res["within_network_mask"].tolist() == [True, False, False]
    assert res["within_straight_mask"].tolist() == [True, True, True]
    assert res["unsnapped_mask"].tolist() == [False, False, True]

    assert res["parks"] == 1
    assert res["entry_nodes"] == 1
    assert res["pop_total"] == 350.0
    assert res["pop_within_network"] == 100.0
    assert res["pop_within_straight"] == 350.0
    assert res["unsnapped_pixels"] == 1
    assert res["unsnapped_pop"] == 50.0
    assert np.isclose(res["ratio_network_to_straight"], 100.0 / 350.0)


def test_parallel_edges_keep_minimum_length():
    """Parallel edges between the same two nodes must keep the shorter length, not sum them."""
    node_coords = np.array([[0.0, 0.0], [100.0, 0.0]], dtype=np.float64)
    edges = np.array([[0, 1], [1, 0]], dtype=np.int64)
    graph, _, n_edges = build_walkable_graph(edges, node_coords)
    assert n_edges == 1
    assert np.isclose(graph[0, 1], 100.0)
    assert np.isclose(graph[1, 0], 100.0)


def test_walkable_tag_filters():
    """Check OSM highway, foot, and access filtering rules."""
    assert is_walkable_tags({"highway": "footway"})
    assert is_walkable_tags({"highway": "residential"})
    assert is_walkable_tags({"highway": "service", "access": "private", "foot": "yes"})
    assert not is_walkable_tags({"highway": "motorway"})
    assert not is_walkable_tags({"highway": "motorway_link"})
    assert not is_walkable_tags({"highway": "construction"})
    assert not is_walkable_tags({"highway": "proposed"})
    assert not is_walkable_tags({"highway": "footway", "foot": "no"})
    assert not is_walkable_tags({"highway": "service", "access": "private"})
    assert not is_walkable_tags({"highway": "path", "access": "no"})
    assert not is_walkable_tags({"highway": "service", "access": "private", "foot": "no"})

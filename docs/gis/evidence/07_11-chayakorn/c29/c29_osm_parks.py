#!/usr/bin/env python3
"""Extract usable park and garden polygons from an OSM PBF file into GeoPackage."""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

import geopandas as gpd
import osmium
import shapely
from shapely import wkb as shapely_wkb


DROPPED_ACCESS_VALUES = frozenset({"private", "no"})


def match_park_tag(tags: osmium.osm.TagList) -> tuple[str, str] | None:
    """Return (tag_key, tag_value) if tags match target park/garden definitions."""
    leisure = tags.get("leisure")
    if leisure in ("park", "garden"):
        return ("leisure", leisure)
    landuse = tags.get("landuse")
    if landuse == "recreation_ground":
        return ("landuse", landuse)
    return None


def normalize_access(tags: osmium.osm.TagList) -> str | None:
    """Return trimmed access tag value, or None if absent."""
    raw = tags.get("access")
    if raw is None:
        return None
    return raw.strip()


class ParkExtractorHandler(osmium.SimpleHandler):
    """Osmium handler collecting usable park areas and diagnostic counts."""

    def __init__(self) -> None:
        super().__init__()
        self.wkbfab = osmium.geom.WKBFactory()
        self.records: list[dict[str, Any]] = []
        self.geometries: list[shapely.Geometry] = []

        self.nodes_with_tags = 0
        self.unclosed_ways_with_tags = 0
        self.dropped_access: dict[str, int] = {
            "node": 0,
            "unclosed_way": 0,
            "way": 0,
            "relation": 0,
        }
        self.invalid_geometries = 0
        self.kept_per_tag: dict[str, int] = {
            "leisure=park": 0,
            "leisure=garden": 0,
            "landuse=recreation_ground": 0,
        }
        self.kept_by_osm_type: dict[str, int] = {
            "way": 0,
            "relation": 0,
        }

    def node(self, n: osmium.osm.Node) -> None:
        """Count point features that carry target park/garden tags."""
        matched = match_park_tag(n.tags)
        if matched is None:
            return
        self.nodes_with_tags += 1
        access = normalize_access(n.tags)
        if access is not None and access.lower() in DROPPED_ACCESS_VALUES:
            self.dropped_access["node"] += 1

    def way(self, w: osmium.osm.Way) -> None:
        """Count unclosed ways that carry target park/garden tags."""
        matched = match_park_tag(w.tags)
        if matched is None:
            return
        if not w.is_closed():
            self.unclosed_ways_with_tags += 1
            access = normalize_access(w.tags)
            if access is not None and access.lower() in DROPPED_ACCESS_VALUES:
                self.dropped_access["unclosed_way"] += 1

    def area(self, a: osmium.osm.Area) -> None:
        """Build multipolygon geometries for closed ways and multipolygon relations."""
        matched = match_park_tag(a.tags)
        if matched is None:
            return

        osm_type = "way" if a.from_way() else "relation"
        access = normalize_access(a.tags)
        if access is not None and access.lower() in DROPPED_ACCESS_VALUES:
            self.dropped_access[osm_type] += 1
            return

        try:
            raw_wkb = self.wkbfab.create_multipolygon(a)
            geom = shapely_wkb.loads(raw_wkb, hex=isinstance(raw_wkb, str))
        except Exception:
            self.invalid_geometries += 1
            return

        if geom.is_empty or not shapely.is_valid(geom):
            self.invalid_geometries += 1
            return

        tag_key, tag_value = matched
        tag_label = f"{tag_key}={tag_value}"
        name = a.tags.get("name")

        self.records.append(
            {
                "osm_type": osm_type,
                "osm_id": int(a.orig_id()),
                "tag_key": tag_key,
                "tag_value": tag_value,
                "access": access,
                "name": name,
            }
        )
        self.geometries.append(geom)
        self.kept_per_tag[tag_label] = self.kept_per_tag.get(tag_label, 0) + 1
        self.kept_by_osm_type[osm_type] += 1

    def build_geodataframe(self) -> gpd.GeoDataFrame:
        """Return extracted park polygons as an EPSG:4326 GeoDataFrame."""
        columns = ["osm_type", "osm_id", "tag_key", "tag_value", "access", "name"]
        if not self.records:
            empty = {col: [] for col in columns}
            return gpd.GeoDataFrame(empty, geometry=[], crs="EPSG:4326")
        return gpd.GeoDataFrame(
            self.records,
            geometry=self.geometries,
            crs="EPSG:4326",
        )[columns + ["geometry"]]

    def build_counts(self) -> dict[str, Any]:
        """Return summary statistics dictionary for JSON serialization."""
        return {
            "nodes_with_tags": self.nodes_with_tags,
            "unclosed_ways_with_tags": self.unclosed_ways_with_tags,
            "dropped_access_private_or_no": dict(self.dropped_access),
            "invalid_geometries": self.invalid_geometries,
            "kept_polygons_total": len(self.records),
            "kept_polygons_per_tag": dict(self.kept_per_tag),
            "kept_polygons_by_osm_type": dict(self.kept_by_osm_type),
        }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Extract usable OSM park polygons and tag counts from a PBF file."
    )
    parser.add_argument("--pbf", required=True, help="Path to input .osm.pbf file.")
    parser.add_argument(
        "--out", required=True, help="Path to output GeoPackage (layer 'parks')."
    )
    parser.add_argument(
        "--counts", required=True, help="Path to output JSON counts file."
    )
    return parser.parse_args()


def ensure_parent_dir(path: str) -> None:
    """Create parent directory for an output path if non-empty."""
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)


def main() -> None:
    """Run OSM park extraction and write GeoPackage and JSON outputs."""
    args = parse_args()

    handler = ParkExtractorHandler()
    handler.apply_file(args.pbf, locations=True)

    gdf = handler.build_geodataframe()
    ensure_parent_dir(args.out)
    gdf.to_file(args.out, layer="parks", driver="GPKG", engine="pyogrio")

    counts = handler.build_counts()
    ensure_parent_dir(args.counts)
    with open(args.counts, "w", encoding="utf-8") as fh:
        json.dump(counts, fh, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()

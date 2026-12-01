"""C22: margin of the test's legacy_edge square to the legacy validator's limit, for given OCHA provinces.

The two tests build legacy_edge with edge_cases() from the outline assess() reads (OCHA after 054) and expect the
pre-v2 validator to accept it. That validator reads the GADM outline buffered by 0.002 degree
(ldd_provider.validate_legacy_v1). Margin = how far the farthest corner of legacy_edge still lies inside that buffer:
  margin_deg = 0.002 - max distance (degrees, EPSG:4326) from a corner to the GADM outline
  margin_m   = distance in metres (UTM 47) from that farthest corner to the edge of GADM.buffer(0.002)
Nothing is edited; OCHA_PROVINCE is set in memory only.
Usage: python -I -B c22_margin.py <clone>\green-area-backend <province>...
"""
import json
import sys
from pathlib import Path

B = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(B), str(B / 'tests')]
import test_ldd_policy_native as t  # noqa: E402
from gis_worker import ldd_provider as ldd  # noqa: E402
from fiona.transform import transform_geom  # noqa: E402
from shapely.geometry import Point, mapping, shape  # noqa: E402

base = {f['properties']['name']: f['geometry'] for f in ldd._asset('province_boundaries.json', ldd.BOUNDARY_SHA256)['features']}
for name in sys.argv[2:]:
    ocha = t.outline_of(name)
    edge = t.edge_cases(ocha)['legacy_edge']
    edge4326 = shape(transform_geom('EPSG:32647', 'EPSG:4326', mapping(edge)))
    gadm = shape(base[name])
    corners = [Point(c) for c in edge4326.exterior.coords[:-1]]
    far = max(corners, key=lambda p: gadm.distance(p))
    far_deg = gadm.distance(far)
    limit = gadm.buffer(0.002)
    limit_m = shape(transform_geom('EPSG:4326', 'EPSG:32647', mapping(limit)))
    far_m = shape(transform_geom('EPSG:4326', 'EPSG:32647', mapping(far)))
    inside = limit.covers(edge4326)
    margin_m = limit_m.exterior.distance(far_m) if limit_m.geom_type == 'Polygon' else min(g.exterior.distance(far_m) for g in limit_m.geoms)
    print(json.dumps({'province': name, 'legacy_edge_farthest_deg_from_gadm': round(far_deg, 7),
                      'margin_deg': round(0.002 - far_deg, 7), 'margin_m': round(margin_m if inside else -margin_m, 2),
                      'inside_gadm_0002_buffer': inside,
                      'legacy_edge_distance_m_from_ocha': round(ocha['exact'].distance(edge), 1)}, ensure_ascii=False))

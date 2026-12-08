"""Build gis_worker/province_boundaries_ldd.json from real LDD province packages.

The LDD validator checks every parcel against a province boundary. The first asset
(province_boundaries.json, GADM level 1) is coarse: Bangkok has 161 vertices and differs from
the official outline by 3.3 % of its area, which made 133 of 11,073 real parcels "outside the
province". Each LDD package ships the producer's own province layer (<name>_Pro.shp or
prov_<name>.shp). This tool copies the base asset and replaces the geometry of every province
for which a package supplies that layer. Other provinces keep their GADM geometry unchanged.

  * The output is deterministic: features keep the base order, keys are sorted, coordinates are
    snapped to 1e-8 degrees (about 1 mm). Run it twice and the bytes are the same.
  * A package is matched to a province by overlap with the GADM outline, never by file name. It
    must overlap one province by at least 80 % (IoU) and no other by more than 20 %.
  * Each replaced feature records the SHA256 of the ZIP and of the layer's .shp it came from.
  * The boundary comes from the data producer, not from an independent source.

Provinces without a package layer: --ocha-zip replaces every remaining GADM outline with the OCHA
cod-ab-tha ADM1 polygon (HDX tha_admin_boundaries.shp.zip, layer tha_admin1.shp), the C12 method:

  * The OCHA polygon is matched to the GADM outline by overlap (same IoU rule as packages), never by name.
  * It is projected to the province's UTM zone (ldd_policy.metric_crs at the GADM centroid longitude),
    simplified with simplify(--ocha-simplify-m, preserve_topology=True), projected back to EPSG:4326 and
    rounded to DECIMALS. The result must be valid and non-empty in EPSG:4326 and in both UTM zones the
    validator may project it to; nothing is repaired.
  * The feature keeps only {name, source: ocha-cod-ab, adm1_pcode}.
  * Started from an asset that is already built (--ldd-asset), the package outlines are copied unchanged.
    Built from the C17 asset with the C12 OCHA ZIP and 25 m, the output is byte-identical to the C12 file
    (SHA256 f08e0a55...), metadata included; the generator string is kept as C12 wrote it for that reason.
    That holds with the Windows wheels C12 used (Python 3.11.9, shapely 2.2.0 / GEOS 3.14.1, fiona 1.10.1 /
    GDAL 3.9.1). The pinned Linux image (fiona 1.10.1 / GDAL 3.9.2) rounds 11 coordinates in 9 provinces to the
    neighbouring 1e-8 degree and gives another SHA256, so rebuild the pinned asset natively, not with the image.

Untrusted input: run inside the pinned GIS worker image with no network and read-only mounts, see
run_build_ldd_boundaries.ps1. Nothing is written except --out and --report.

  python3 -I -B build_ldd_boundaries.py --base /app/gis_worker/province_boundaries.json \
      --packages /data --out /out/province_boundaries_ldd.json [--report /out/report.json] [--verify]
  python3 -I -B build_ldd_boundaries.py --ldd-asset /in/province_boundaries_ldd.json \
      --ocha-zip /ocha/tha_admin_boundaries.shp.zip --ocha-simplify-m 25 --out /out/province_boundaries_ldd.json

--verify also reads each package's land-use layer and counts the parcels outside the new
boundary (inside / within 225 m / beyond), as a check that the layer and its CRS are the right ones.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

sys.path.insert(0, '/app')

import shapely  # noqa: E402
from fiona.io import ZipMemoryFile  # noqa: E402
from fiona.transform import transform_geom  # noqa: E402
from shapely.geometry import mapping, shape  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from gis_worker import ldd_policy as policy  # noqa: E402

DECIMALS = 8                  # about 1 mm; the default the committed asset was built with, see --decimals
GRID = 10.0 ** -DECIMALS
SOURCE_LDD = 'ldd-package'
SOURCE_GADM = 'gadm-approx'
SOURCE_OCHA = 'ocha-cod-ab'
MIN_IOU, MAX_OTHER_IOU = 0.80, 0.20
VERSION = 'ldd-boundaries-v1'
OCHA_LAYER = 'tha_admin1.shp'
OCHA_PCODE_FIELD = 'adm1_pcode'
# Kept exactly as the C12 file wrote it, so the rebuilt asset has the SHA256 that migration 056 pins.
OCHA_GENERATOR = 'c12_ocha_simplify.py (C7 asset with the 36 gadm-approx outlines replaced)'
UTM_ZONES = ('EPSG:32647', 'EPSG:32648')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def is_province_layer(name):
    base = PurePosixPath(name).name.casefold()
    return base.endswith('.shp') and (base.endswith('_pro.shp') or base.startswith('prov_'))


def flat_archive(archive, infos, shp_name):
    """The layer's components alone, under fixed ASCII names (member names in these ZIPs are legacy-encoded Thai)."""
    stem = str(PurePosixPath(shp_name).with_suffix('')).casefold()
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as z:
        for info in infos:
            p = PurePosixPath(info.filename)
            if p.suffix.lower() in policy.LAYER_SUFFIXES and str(p.with_suffix('')).casefold() == stem:
                z.writestr(zipfile.ZipInfo('layer' + p.suffix.lower(), date_time=(1980, 1, 1, 0, 0, 0)), archive.read(info))
    return out.getvalue()


def read_layer(blob):
    """(crs string, iterator of shapely geometries) of an in-memory single-layer ZIP; attributes are not decoded."""
    memory = ZipMemoryFile(blob)
    collection = memory.open('layer.shp', encoding='latin-1')
    crs = collection.crs.to_string() if collection.crs else None
    return memory, collection, crs


def official_outline(blob):
    memory, collection, crs = read_layer(blob)
    try:
        parts = [shape(transform_geom(crs, 'EPSG:4326', f['geometry'])) for f in collection if f['geometry']]
    finally:
        collection.close()
        memory.close()
    outline = unary_union(parts)
    if not outline.is_valid:
        outline = shapely.make_valid(outline)
    outline = shapely.set_precision(outline, GRID)
    polygons = [g for g in getattr(outline, 'geoms', [outline]) if g.geom_type in ('Polygon', 'MultiPolygon') and not g.is_empty]
    outline = unary_union(polygons)
    if outline.is_empty or outline.geom_type not in ('Polygon', 'MultiPolygon') or not outline.is_valid:
        raise ValueError('boundary is not a valid polygon after snapping')
    return crs, outline


def rounded(geometry):
    """GeoJSON-style dict with coordinates rounded to DECIMALS, lists not tuples."""
    def walk(value):
        if isinstance(value, (list, tuple)):
            return [walk(v) for v in value]
        return round(float(value), DECIMALS)
    data = mapping(geometry)
    return {'type': data['type'], 'coordinates': walk(data['coordinates'])}


def vertices(geometry):
    return int(len(shapely.get_coordinates(geometry)))


def iou(a, b):
    union = a.union(b).area
    return a.intersection(b).area / union if union else 0.0


def verify_land_use(archive, infos, outline_4326):
    layer = policy.select_land_use_layer([i.filename for i in infos])
    if layer is None:
        return {'error': 'no single land-use layer'}
    blob = flat_archive(archive, infos, layer)
    memory, collection, crs = read_layer(blob)
    try:
        boundary = shape(transform_geom('EPSG:4326', crs, mapping(outline_4326)))
        minor = boundary.buffer(policy.BOUNDARY_MINOR_M)
        for g in (boundary, minor):
            shapely.prepare(g)
        counts = {'parcels': 0, 'inside': 0, 'within_minor': 0, 'beyond_minor': 0}
        total = outside = 0.0
        for feature in collection:
            if not feature['geometry']:
                continue
            g = shape(feature['geometry'])
            if not g.is_valid:
                g = shapely.make_valid(g)
            counts['parcels'] += 1
            total += g.area
            if boundary.covers(g):
                counts['inside'] += 1
            else:
                outside += g.difference(boundary).area
                counts['within_minor' if minor.covers(g) else 'beyond_minor'] += 1
        counts['layer_crs'] = crs
        counts['outside_area_share'] = round(outside / total, 8) if total else None
        return counts
    finally:
        collection.close()
        memory.close()


def read_ocha_adm1(zip_path):
    """[(adm1_pcode, GeoJSON-like geometry)] of tha_admin1.shp inside the OCHA ZIP, read in place (EPSG:4326 required)."""
    import fiona
    with zipfile.ZipFile(zip_path) as archive:
        if sum(1 for i in archive.infolist() if i.filename == OCHA_LAYER) != 1:
            raise ValueError('%s not found once in %s' % (OCHA_LAYER, zip_path.name))
    with fiona.open('zip://%s!%s' % (zip_path.as_posix(), OCHA_LAYER)) as src:
        if src.crs is None or src.crs.to_epsg() != 4326:
            raise ValueError('OCHA layer is not EPSG:4326: %s' % src.crs)
        return [(f['properties'][OCHA_PCODE_FIELD], f['geometry']) for f in src]


def ocha_outline(source_geometry, utm, tolerance_m):
    """The C12 simplification: UTM, simplify(preserve_topology=True), back to EPSG:4326, rounded."""
    projected = shape(transform_geom('EPSG:4326', utm, source_geometry))
    simplified = projected.simplify(tolerance_m, preserve_topology=True)
    back = shape(transform_geom(utm, 'EPSG:4326', mapping(simplified)))
    geometry = rounded(back)
    for crs in ('EPSG:4326',) + UTM_ZONES:
        g = shape(geometry) if crs == 'EPSG:4326' else shape(transform_geom('EPSG:4326', crs, geometry))
        if g.is_empty or not g.is_valid:
            raise ValueError('simplified outline is not valid in %s' % crs)
    return geometry


def replace_gadm_with_ocha(asset, zip_path, tolerance_m):
    """Replace every gadm-approx feature in place; returns the report rows. Stops on any unmatched outline."""
    candidates = [(code, geometry, shape(geometry)) for code, geometry in read_ocha_adm1(zip_path)]
    rows, used = [], set()
    for feature in asset['features']:
        if feature['properties']['source'] != SOURCE_GADM:
            continue
        name = feature['properties']['name']
        gadm = shape(feature['geometry'])
        scores = sorted(((iou(gadm, g), code) for code, _, g in candidates if gadm.intersects(g)), reverse=True)
        if not scores or scores[0][0] < MIN_IOU or (len(scores) > 1 and scores[1][0] > MAX_OTHER_IOU):
            raise ValueError('no unique OCHA match for %s: %s' % (name, [(round(s, 3), c) for s, c in scores[:2]]))
        score, code = scores[0]
        if code in used:
            raise ValueError('OCHA polygon %s matched twice' % code)
        used.add(code)
        utm = policy.metric_crs('EPSG:4326', gadm.centroid.x)
        source_geometry = next(g for c, g, _ in candidates if c == code)
        geometry = ocha_outline(source_geometry, utm, tolerance_m)
        feature['properties'] = {'name': name, 'source': SOURCE_OCHA, 'adm1_pcode': code}
        feature['geometry'] = geometry
        rows.append({'province': name, 'adm1_pcode': code, 'iou_with_gadm': round(score, 4), 'utm': utm,
                     'vertices_gadm': vertices(gadm), 'vertices_ocha': vertices(shape(geometry))})
    metadata = asset['metadata']
    metadata['generator'] = OCHA_GENERATOR
    metadata['sources'][SOURCE_OCHA] = ('OCHA cod-ab-tha ADM1 (HDX tha_admin_boundaries.shp.zip, CC BY-IGO); '
                                        'simplified %s m in UTM, preserve_topology' % tolerance_m)
    metadata['ocha_simplify_m'] = tolerance_m
    return rows


def main(argv=None):
    global DECIMALS, GRID
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--base', type=Path)
    parser.add_argument('--packages', type=Path)
    parser.add_argument('--ldd-asset', type=Path, help='start from this built asset instead of --base/--packages')
    parser.add_argument('--ocha-zip', type=Path, help='replace the remaining GADM outlines with OCHA cod-ab-tha ADM1')
    parser.add_argument('--ocha-simplify-m', type=int, default=25, help='simplify tolerance in metres for --ocha-zip (C12: 25)')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--decimals', type=int, default=DECIMALS, help='coordinate precision in decimal places of a degree (8 = about 1 mm)')
    args = parser.parse_args(argv)
    DECIMALS, GRID = args.decimals, 10.0 ** -args.decimals
    if args.ldd_asset:
        if args.base or args.packages or args.verify or not args.ocha_zip:
            parser.error('--ldd-asset goes with --ocha-zip only (no --base, --packages or --verify)')
        ldd_bytes = args.ldd_asset.read_bytes()
        asset = json.loads(ldd_bytes)
        replaced = replace_gadm_with_ocha(asset, args.ocha_zip, args.ocha_simplify_m)
        write_asset(asset, args.out, args.report, {'ldd_asset_sha256': sha256(ldd_bytes),
                                                   'ocha_zip_sha256': sha256(args.ocha_zip.read_bytes()),
                                                   'ocha_simplify_m': args.ocha_simplify_m, 'ocha': replaced})
        return
    if not (args.base and args.packages):
        parser.error('--base and --packages are required unless --ldd-asset is given')

    base_bytes = args.base.read_bytes()
    base = json.loads(base_bytes)
    base_shapes = {f['properties']['name']: shape(f['geometry']) for f in base['features']}
    found, report = {}, []
    for path in sorted(args.packages.glob('*.zip'), key=lambda p: p.name):
        entry = {'package': ascii(path.name)}
        report.append(entry)
        raw = path.read_bytes()
        entry['package_sha256'] = sha256(raw)
        try:
            archive = zipfile.ZipFile(io.BytesIO(raw))
            infos = [i for i in archive.infolist() if not i.is_dir()]
        except zipfile.BadZipFile:
            entry['skipped'] = 'not a readable ZIP'
            continue
        layers = [i.filename for i in infos if is_province_layer(i.filename)]
        if len(layers) != 1:
            entry['skipped'] = 'province layers found: %d' % len(layers)
            continue
        blob = flat_archive(archive, infos, layers[0])
        try:
            crs, outline = official_outline(blob)
        except Exception as exc:  # noqa: BLE001 - report and continue
            entry['skipped'] = 'unreadable boundary: ' + type(exc).__name__
            continue
        scores = sorted(((iou(outline, g), name) for name, g in base_shapes.items() if outline.intersects(g)), reverse=True)
        if not scores or scores[0][0] < MIN_IOU or (len(scores) > 1 and scores[1][0] > MAX_OTHER_IOU):
            entry['skipped'] = 'no unique province match: %s' % [(round(s, 3), n) for s, n in scores[:2]]
            continue
        score, name = scores[0]
        if name in found:
            entry['skipped'] = 'second package for %s' % name
            continue
        member = next(i for i in infos if i.filename == layers[0])
        year = re.search(r'25\d\d', path.name)
        found[name] = {'geometry': rounded(outline), 'package_sha256': entry['package_sha256'],
                       'shp_sha256': sha256(archive.read(member)), 'data_year_be': int(year.group(0)) if year else None,
                       'source_crs': crs}
        entry.update(province=name, iou_with_gadm=round(score, 4), source_crs=crs, vertices_gadm=vertices(base_shapes[name]),
                     vertices_official=vertices(outline), area_ratio_official_to_gadm=round(outline.area / base_shapes[name].area, 4))
        if args.verify:
            entry['land_use_check'] = verify_land_use(archive, infos, outline)

    features = []
    for feature in base['features']:
        name = feature['properties']['name']
        if name in found:
            f = found[name]
            props = {'name': name, 'source': SOURCE_LDD, 'package_sha256': f['package_sha256'], 'shp_sha256': f['shp_sha256'],
                     'data_year_be': f['data_year_be'], 'source_crs': f['source_crs']}
            features.append({'type': 'Feature', 'properties': props, 'geometry': f['geometry']})
        else:
            features.append({'type': 'Feature', 'properties': {'name': name, 'source': SOURCE_GADM, 'gid_1': feature['properties'].get('GID_1')},
                             'geometry': feature['geometry']})
    asset = {'type': 'FeatureCollection', 'name': 'province_boundaries_ldd', 'crs': base['crs'],
             'metadata': {'version': VERSION, 'base_asset': 'province_boundaries.json', 'base_asset_sha256': sha256(base_bytes),
                          'generator': 'dev/gis_local/build_ldd_boundaries.py', 'coordinate_grid_degrees': GRID,
                          'sources': {SOURCE_GADM: 'GADM 4.1 level 1 as simplified in the base asset; approximate',
                                      SOURCE_LDD: 'province layer shipped inside the LDD land-use package of that province; '
                                                  'supplied by the data producer, not independently verified'}},
             'features': features}
    ocha = replace_gadm_with_ocha(asset, args.ocha_zip, args.ocha_simplify_m) if args.ocha_zip else None
    summary = write_asset(asset, args.out, args.report, {'replaced': sorted(found), 'packages': report,
                                                        **({'ocha': ocha} if ocha is not None else {})})
    print('replaced=%d kept_gadm=%d' % (len(found), len(summary['kept_gadm'])))
    for entry in report:
        print(' ', entry.get('province') or '-', '|', entry.get('skipped') or ('iou %.3f vertices %d->%d area x%.3f crs %s' % (
            entry['iou_with_gadm'], entry['vertices_gadm'], entry['vertices_official'], entry['area_ratio_official_to_gadm'], entry['source_crs'])),
              '|', entry.get('land_use_check', ''))


def write_asset(asset, out, report_path, extra):
    # No newline at all: a hash-pinned asset must not change when Git converts line endings on a Windows checkout.
    data = json.dumps(asset, ensure_ascii=True, separators=(',', ':'), sort_keys=True).encode('ascii')
    out.write_bytes(data)
    features = asset['features']
    summary = {'asset_sha256': sha256(data), 'bytes': len(data), 'features': len(features),
               'sources': {s: sum(1 for f in features if f['properties']['source'] == s)
                           for s in sorted({f['properties']['source'] for f in features})},
               'kept_gadm': sorted(f['properties']['name'] for f in features if f['properties']['source'] == SOURCE_GADM),
               **extra}
    if report_path:
        report_path.write_text(json.dumps(summary, ensure_ascii=True, indent=1), encoding='ascii')
    print(json.dumps({k: summary[k] for k in ('asset_sha256', 'bytes', 'features', 'sources')}))
    return summary


if __name__ == '__main__':
    main()

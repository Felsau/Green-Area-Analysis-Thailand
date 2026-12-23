"""Check of the C29-2b filter with OSM names (made after tag C29-2b; report only, no rule or number is changed).

For each of the 126 Bangkok U601 parks of 0.5 ha or more, list what OSM maps inside it: objects with a
leisure, tourism, amenity, shop, landuse or sport tag, or a name (roads, stops and waterways left out),
including park points and parks dropped for access=private/no. This is OSM data, not a look at pictures.

Remark, from the share of the park that each kind of object covers (rule in remark(); hand-read cases in READ):
  YES      a public park, garden or recreation ground with a name covers 50% or more
  NO       another use covers 50% or more, or 20% or more with under 10% park
  UNKNOWN  anything else, also parks where OSM has nothing

Usage (raw data is not committed; W = folder with the downloads):
  python c29_u601_osm_names.py --pbf W/thailand-latest.osm.pbf --ldd W/LU_BKK_2566.zip --osm W/osm_parks.gpkg \
      --boundaries W/thailand_main.json --worldpop W/tha_ppp_2020.tif --work-dir W/out

Writes out/c29-u601-osm-names.csv and out/c29-u601-osm-names-whatif.csv next to this script. The first run
reads the PBF (about 5 minutes) and keeps the objects in --work-dir (not committed). OSM contributors, ODbL.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import geopandas as gpd
import osmium
import pyogrio
import pyproj
import shapely
from shapely import wkb

import c29_access as a
import c29_u601_filter as f

KEYS = ('leisure', 'tourism', 'amenity', 'shop', 'landuse', 'sport')
NOT_PLACES = ('highway', 'railway', 'public_transport', 'waterway', 'route')


class Objects(osmium.SimpleHandler):
    """Every OSM object in the box that has one of KEYS, or a name and is not a road, a stop or a waterway."""

    def __init__(self, box):
        super().__init__()
        self.box, self.fab, self.rows, self.bad = box, osmium.geom.WKBFactory(), [], 0

    def wanted(self, tags):
        return any(k in tags for k in KEYS) or ('name' in tags and not any(k in tags for k in NOT_PLACES))

    def add(self, kind, osm_id, tags, raw):
        geom = wkb.loads(raw, hex=isinstance(raw, str))
        if geom.intersects(self.box):
            self.rows.append({'osm_type': kind, 'osm_id': int(osm_id), 'geometry': geom,
                              'tags': json.dumps({t.k: t.v for t in tags}, ensure_ascii=False, sort_keys=True)})

    def node(self, n):
        x0, y0, x1, y1 = self.box.bounds
        if len(n.tags) and x0 <= n.location.lon <= x1 and y0 <= n.location.lat <= y1 and self.wanted(n.tags):
            self.add('node', n.id, n.tags, self.fab.create_point(n))

    def way(self, w):
        if not w.is_closed() and self.wanted(w.tags):
            try:
                self.add('line', w.id, w.tags, self.fab.create_linestring(w))
            except (RuntimeError, osmium.InvalidLocationError):
                self.bad += 1

    def area(self, o):
        if self.wanted(o.tags):
            try:
                self.add('way' if o.from_way() else 'relation', o.orig_id(), o.tags, self.fab.create_multipolygon(o))
            except (RuntimeError, osmium.InvalidLocationError):
                self.bad += 1


def read_osm(pbf, box, cache):
    if not cache.exists():
        handler = Objects(box)
        handler.apply_file(str(pbf), locations=True)
        print(f'OSM objects in the Bangkok box: {len(handler.rows)}, geometry not usable: {handler.bad}')
        gpd.GeoDataFrame(handler.rows, crs=a.WGS84_CRS).to_file(cache, layer='objects', driver='GPKG', engine='pyogrio')
    return gpd.read_file(cache, layer='objects', engine='pyogrio')


KINDS = ('park', 'park_private', 'shop', 'attraction', 'sport', 'sport_private', 'other_use', 'water')
YES, NO, UNKNOWN = 'น่าจะเป็นสวนสาธารณะ', 'น่าจะไม่ใช่', 'บอกไม่ได้'  # likely a park, likely not, cannot tell
# Cases where the names say more than the shares do. Read by the AI assistant, not by a person.
READ = {
    'P002': (NO, 'แปลงเดียว 225 ha คลุมย่านเมือง: ตลาด โชว์รูม ร้านอาหาร หมู่บ้าน โรงเรียน และวัด · '
                 'สวนใน OSM ที่อยู่ข้างในรวมกันไม่ถึง 1% ของพื้นที่'),
    'P003': (UNKNOWN, 'แหล่งน้ำ 75.6 ha ใน OSM คลุม 44% · จุดข้างในคือลานกางเต็นท์ชื่อ "บ่อดิน หนองจอก" '
                      'และร้านอาหารบ่อตกปลา · ไม่มีแท็กสวน'),
    'P023': (NO, 'Bangkok Arena สนามกีฬาในร่ม · รอบตรวจด้วยตาเห็นว่าเป็นฮอลล์จัดงาน'),
    'P045': (UNKNOWN, 'ศูนย์กีฬาของเขต · รอบตรวจด้วยตาพบว่าคนทั่วไปเข้าได้ แต่นิยามของ C29 ไม่นับศูนย์กีฬาเป็นสวน'),
    'P074': (UNKNOWN, 'OSM ติดแท็ก leisure=park แต่ชื่อเดียวกับโครงการอาคารชุดที่อยู่ติดกัน อาจเป็นพื้นที่ส่วนกลางของโครงการ'),
    'P093': (UNKNOWN, 'OSM ไม่มีข้อมูลตรงนี้ · รอบตรวจด้วยตาเห็นเป็นลานสุขภาพและกีฬาที่คนทั่วไปเข้าได้'),
}
PUBLIC_SPORT = ('P045', 'P093')       # open to the public in the 10-parcel eye check
MARKET_PARCEL = 10456                 # row_index of the Chatuchak market parcel in that check


def kind(t):
    private = t.get('access') in ('private', 'no')
    leisure, amenity, landuse, tourism = (t.get(k) for k in ('leisure', 'amenity', 'landuse', 'tourism'))
    if leisure in ('park', 'garden') or landuse == 'recreation_ground':
        return 'park_private' if private else 'park'
    if tourism in ('zoo', 'theme_park') or leisure == 'water_park':
        return 'attraction'
    if 'shop' in t or landuse in ('retail', 'commercial') or tourism in ('hotel', 'motel') or amenity in (
            'marketplace', 'food_court', 'restaurant', 'fast_food', 'cafe', 'cinema', 'exhibition_centre'):
        return 'shop'
    if leisure in ('sports_centre', 'stadium', 'track', 'golf_course', 'pitch'):
        return 'sport_private' if private else 'sport'
    if 'office' in t or amenity in ('school', 'bus_station', 'place_of_worship') or landuse in (
            'industrial', 'institutional', 'military', 'civic_admin', 'construction', 'farmyard'):
        return 'other_use'
    return 'water' if t.get('natural') == 'water' else ''


def remark(share, park_has_name):
    other = share['not_park']
    if share['park'] >= 50 and park_has_name:
        return YES
    if share['park'] < 50 and other >= 50 or share['park'] < 10 and other >= 20:
        return NO
    return UNKNOWN


def label(t, share=None):
    name = t.get('name', '')
    if t.get('name:en') and t['name:en'] != name:
        name = f"{name} / {t['name:en']}" if name else t['name:en']
    tags = ' '.join(f'{k}={t[k]}' for k in (*KEYS, 'access', 'natural', 'building', 'office') if k in t)
    return f"{name or '(no name)'} [{tags}]" + ('' if share is None else f' {share:.0f}%')


def describe(park, objects, tags, kinds, tree):
    """Shares of the park by kind of object, and the main objects as text."""
    at = [j for j in tree.query(park, predicate='intersects') if 'boundary' not in tags[j]
          and objects.geometry.iloc[j].area < 20 * park.area]
    cut = {j: objects.geometry.iloc[j].intersection(park) for j in at}
    share = {j: cut[j].area / park.area * 100 for j in at}

    def cover(*names):
        parts = [cut[j] for j in at if kinds[j] in names]
        return shapely.unary_union(parts).area / park.area * 100 if parts else 0.0

    shares = {k: cover(k) for k in KINDS}
    shares['not_park'] = cover('shop', 'attraction', 'sport_private', 'other_use')
    order = sorted(at, key=lambda j: (-share[j], objects['osm_id'].iloc[j]))
    main = [j for j in order if share[j] >= 5 or 'name' in tags[j] and share[j] >= 0.5][:6]
    main += [j for j in order if j not in main and 'name' in tags[j] and kinds[j]][:max(0, 3 - len(main))]
    odd = [j for j in order if kinds[j] == 'park_private'
           or kinds[j] == 'park' and objects['osm_type'].iloc[j] in ('node', 'line')]
    return {'shares': shares, 'count': len(at),
            'park_has_name': any(kinds[j] == 'park' and share[j] >= 5 and 'name' in tags[j] for j in at),
            'main': ' | '.join(label(tags[j], share[j]) for j in main),
            'odd': ' | '.join(label(tags[j]) for j in odd[:8])}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('pbf', 'ldd', 'osm', 'boundaries', 'worldpop', 'work-dir'):
        ap.add_argument('--' + name, required=True)
    args = ap.parse_args()
    out = Path(__file__).resolve().parent / 'out'
    to_utm = pyproj.Transformer.from_crs(a.WGS84_CRS, a.TARGET_CRS, always_xy=True)
    to_ll = pyproj.Transformer.from_crs(a.TARGET_CRS, a.WGS84_CRS, always_xy=True)
    bounds = pyogrio.read_dataframe(args.boundaries).to_crs(a.WGS84_CRS)
    prov_ll, prov = a.load_province_boundary(bounds, f.PROVINCE, to_utm)

    # The same 126 parks, in the same order, as c29_u601_filter.py; checked against its table.
    raw = a.load_ldd_u601(args.ldd, need_des_th=False)
    ldd_all = a.merge_parks(a.collect_valid_polygons(raw.geometry.values))
    small = ldd_all[ldd_all['area_ha'] < f.MIN_HA]
    ldd = ldd_all[ldd_all['area_ha'] >= f.MIN_HA].sort_values('area_ha', ascending=False).reset_index(drop=True)
    with open(out / 'c29-u601-filter-parks.csv', encoding='utf-8', newline='') as fh:
        table = list(csv.DictReader(fh))
    assert [f'{x:.4f}' for x in ldd['area_ha']] == [f"{float(r['area_ha']):.4f}" for r in table]
    ldd['park_id'], ldd['keep'] = [r['park_id'] for r in table], [r['decision'] == 'keep' for r in table]

    objects = read_osm(args.pbf, shapely.box(100.32, 13.48, 100.95, 13.97), Path(args.work_dir) /
                       'osm_objects_bangkok.gpkg').to_crs(a.TARGET_CRS)
    objects['geometry'] = shapely.make_valid(objects.geometry.values)
    x0, y0, x1, y1 = gpd.GeoSeries(ldd.geometry, crs=a.TARGET_CRS).to_crs(a.WGS84_CRS).total_bounds
    assert x0 > 100.32 and y0 > 13.48 and x1 < 100.95 and y1 < 13.97
    tags = [json.loads(t) for t in objects['tags']]
    kinds, tree = [kind(t) for t in tags], shapely.STRtree(objects.geometry.values)
    rows = []
    for p in ldd.itertuples():
        d = describe(p.geometry, objects, tags, kinds, tree)
        verdict, why = READ.get(p.park_id, (remark(d['shares'], d['park_has_name']), ''))
        rows.append({'park_id': p.park_id, 'decision': 'keep' if p.keep else 'cut', 'area_ha': round(p.area_ha, 4),
                     'remark': verdict, 'remark_from': 'read' if p.park_id in READ else 'rule',
                     'main_osm_objects': d['main'], 'park_points_or_private': d['odd'], 'objects': d['count'],
                     **{f'{k}_pct': round(v, 1) for k, v in d['shares'].items()}, 'note': why})
    f.write_csv(out / 'c29-u601-osm-names.csv', rows, bom=True)
    ldd['remark'] = [r['remark'] for r in rows]
    for keep, name in ((True, 'keep'), (False, 'cut')):
        for v in (YES, NO, UNKNOWN):
            part = ldd[(ldd['keep'] == keep) & (ldd['remark'] == v)]
            print(f'{name} {v}: {len(part)} parks, {part["area_ha"].sum():.1f} ha')

    # What the main figure would be. The figure of C29 does not change.
    px, py, pop, total = a.extract_province_population(args.worldpop, prov_ll, to_utm)
    parks = a.load_osm_parks_for_province(args.osm, prov, to_ll)
    in_p005 = ldd.loc[ldd['park_id'] == 'P005', 'geometry'].iloc[0]
    zoo_parks = [g for g in parks if g.intersection(in_p005).area >= 0.5 * g.area]
    osm_fixed = [g for g in parks if g.intersection(in_p005).area < 0.5 * g.area]
    market = raw.loc[raw['row_index'] == MARKET_PARCEL].geometry.iloc[0]
    kept = ldd['keep']
    fixed = kept & (ldd['remark'] != NO) | ~kept & (ldd['remark'] == YES)
    no_market = [g.difference(market) for g in ldd.loc[fixed, 'geometry']]
    unknown = ldd['remark'] == UNKNOWN
    cases = [
        ('0 the C29 rule (main figure)', ldd.loc[kept, 'geometry'], parks),
        ('1 remarks applied: parks marked NO removed, parks marked YES added', ldd.loc[fixed, 'geometry'], parks),
        ('2 = 1, and the Chatuchak market parcel removed from P004', no_market, parks),
        (f'3 = 2, and {len(zoo_parks)} OSM parks inside Safari World removed', no_market, osm_fixed),
        ('4 = 3, and the kept unknown parks removed from LDD', [g.difference(market) for g in ldd.loc[
            fixed & ~unknown, 'geometry']], osm_fixed),
        ('5 = 1, and the two public sports grounds P045 and P093 added', ldd.loc[
            fixed | ldd['park_id'].isin(PUBLIC_SPORT), 'geometry'], parks),
        ('6 = 1, and every cut unknown park added (upper end)', ldd.loc[fixed | ~kept & unknown, 'geometry'], parks),
    ]
    result = []
    for name, geoms, osm in cases:
        polygons = a.collect_valid_polygons([*geoms, *small.geometry.values])
        row = {'case': name, 'ldd_parks': len(geoms), 'ldd_area_ha': round(sum(g.area for g in geoms) / 1e4, 1)}
        for source, merged in (('ldd', a.merge_parks(polygons)),
                               ('ldd_osm', a.merge_parks([*polygons, *a.collect_valid_polygons(osm)]))):
            r = f.result_row(source, f.MIN_HA, merged, px, py, pop, total)
            row |= {f'{source}_population_within': r['population_within'], f'{source}_pct_within': r['pct_within']}
        result.append(row)
        print(*row.values(), sep=' | ')
    with open(out / 'c29-u601-filter-sensitivity.csv', encoding='utf-8', newline='') as fh:
        rule = next(r for r in csv.DictReader(fh) if r['threshold_pct'] == '10')
    assert str(result[0]['ldd_osm_population_within']) == rule['ldd_osm_population_within'], (result[0], rule)
    f.write_csv(out / 'c29-u601-osm-names-whatif.csv', result)


if __name__ == '__main__':
    main()

import { activeLddView, clipToDistrict, mainClass } from './activeLdd';
import { publishedLddFixture } from '../testFixtures/publishedSnapshots';

const box = (x0, y0, x1, y1, properties = {}) => ({ type: 'Feature', properties,
  geometry: { type: 'Polygon', coordinates: [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]] } });

test('main class reads every published file layout and never guesses', () => {
  expect(mainClass({ classification: 'A', LUL1_CODE: 'U' })).toBe('A');
  expect(mainClass({ LUL1_CODE: ' F ' })).toBe('F');
  expect(mainClass({ LUL1_CODE: 4 })).toBe('W');
  for (const bad of [{}, { LUL1_CODE: '' }, { LUL1_CODE: 0 }, { LUL1_CODE: 9 }, { LUL1_CODE: 'X' }]) expect(mainClass(bad)).toBeNull();
});

test('district clip keeps inside parcels whole, cuts crossing ones and drops the rest', () => {
  const district = box(100, 13, 100.1, 13.1);
  const inside = box(100.02, 13.02, 100.03, 13.03, { id: 'in' }), half = box(100.09, 13.02, 100.11, 13.03, { id: 'half' });
  const result = clipToDistrict([inside, half, box(100.2, 13, 100.3, 13.1, { id: 'far' })], district);
  expect(result.map(f => f.properties.id)).toEqual(['in', 'half']);
  expect(result[0]).toBe(inside);
  expect(result[1].properties.kept_ratio).toBeCloseTo(0.5, 3);
});

test('a parcel in a hole or a notch of the district is outside although its box is inside', () => {
  const district = box(100, 13, 100.1, 13.1);
  district.geometry.coordinates.push([[100.04, 13.04], [100.04, 13.08], [100.08, 13.08], [100.08, 13.04], [100.04, 13.04]]);
  expect(clipToDistrict([box(100.05, 13.05, 100.06, 13.06)], district)).toEqual([]);
});

test('a district made of several pieces keeps parcels in each piece', () => {
  const district = { type: 'Feature', properties: {}, geometry: { type: 'MultiPolygon',
    coordinates: [box(100, 13, 100.1, 13.1).geometry.coordinates, box(101, 13, 101.1, 13.1).geometry.coordinates] } };
  expect(clipToDistrict([box(101.02, 13.02, 101.03, 13.03), box(100.5, 13.02, 100.6, 13.03)], district)).toHaveLength(1);
});

test('province summary uses the verified areas in the file and names the edition year', () => {
  const bundle = publishedLddFixture(); bundle.summary.area_by_main_m2 = { U: 3e6, A: 1e6, F: 0, W: 0, M: 0 };
  const { summary, year, scope } = activeLddView(bundle);
  expect([year, scope, summary.data_year, summary.data_year_ce, summary.total_km2]).toEqual([2026, null, 2569, 2026, 4]);
  expect(summary.classes.map(c => [c.code, c.share_pct, c.area_km2])).toEqual([['U', 75, 3], ['A', 25, 1], ['F', 0, 0], ['W', 0, 0], ['M', 0, 0]]);
});

test('district summary counts only the kept share of the verified parcel areas', () => {
  const bundle = publishedLddFixture(), district = { ...box(100, 13, 100.1, 13.1), properties: { name: 'D' } };
  bundle.geometry.features = [box(100.02, 13.02, 100.03, 13.03, { classification: 'A', area_m2: 1e6 }),
    box(100.09, 13.02, 100.11, 13.03, { classification: 'U', area_m2: 2e6 })];
  const { summary, scope } = activeLddView(bundle, district);
  expect(scope).toBe('D'); expect(summary.total_km2).toBeCloseTo(2, 1);
  expect(summary.classes.find(c => c.code === 'U').share_pct).toBeCloseTo(50, 0);
});

test('a district without any parcel reports zero, not NaN', () => {
  const { summary } = activeLddView(publishedLddFixture(), { ...box(10, 10, 11, 11), properties: { name: 'D' } });
  expect(summary.total_km2).toBe(0); expect(summary.classes.every(c => c.share_pct === 0)).toBe(true);
});

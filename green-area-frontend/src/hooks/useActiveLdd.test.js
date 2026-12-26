import { act, renderHook, waitFor } from '@testing-library/react';
import { useActiveLdd } from './useActiveLdd';
import { gisConfigured, gisRequest } from '../utils/gisClient';
import { publishedLddFixture } from '../testFixtures/publishedSnapshots';
vi.mock('../utils/gisClient', () => ({ gisConfigured: vi.fn(), gisRequest: vi.fn() }));

const P = 'Bangkok Metropolis';
let server;
beforeEach(() => {
  server = { seed: 'a', latest: undefined, broken: null };
  gisConfigured.mockReset().mockReturnValue(true);
  gisRequest.mockReset().mockImplementation(async (path, { query }) => {
    if (server.broken === path) throw new Error('down');
    const { geometry, ...summary } = publishedLddFixture(server.seed);
    if (path === '/published-ldd/latest') return server.latest || { province: query.province, data_year: 2026, snapshot_id: summary.snapshot_id };
    return path.endsWith('/geometry') ? geometry : summary;
  });
});
const paths = () => gisRequest.mock.calls.map(c => c[0]);
const setup = (props = {}) => renderHook(({ province, district, wanted }) => useActiveLdd(province, district, wanted),
  { initialProps: { province: P, district: null, wanted: false, ...props } });

test('GIS off sends no request at all', async () => {
  gisConfigured.mockReturnValue(false); const { result } = setup({ wanted: true });
  await act(async () => {}); act(() => { window.dispatchEvent(new Event('focus')); });
  expect(result.current).toMatchObject({ status: 'off', inUse: false, view: null }); expect(gisRequest).not.toHaveBeenCalled();
});
test('parcels are downloaded only when they are wanted', async () => {
  const { result, rerender } = setup(); expect(result.current.status).toBe('checking');
  await waitFor(() => expect(result.current.inUse).toBe(true)); expect(paths()).toEqual(['/published-ldd/latest']);
  rerender({ province: P, district: null, wanted: true });
  await waitFor(() => expect(result.current.view).not.toBeNull());
  expect(result.current.view.features).toHaveLength(3); expect(result.current.loading).toBe(false);
});
test('no active edition leaves Dynamic World in place', async () => {
  server.latest = { data_year: null, snapshot_id: null }; const { result } = setup({ wanted: true });
  await waitFor(() => expect(result.current.status).toBe('none'));
  expect(result.current.inUse).toBe(false); expect(paths()).toEqual(['/published-ldd/latest']);
});
test.each(['/published-ldd/latest', '/published-ldd', '/published-ldd/geometry'])('failure of %s falls back and says so', async path => {
  server.broken = path; const { result } = setup({ wanted: true });
  await waitFor(() => expect(result.current.status).toBe('error'));
  expect(result.current).toMatchObject({ inUse: false, view: null, loading: false });
});
test('a bundle of another snapshot is refused', async () => {
  server.latest = { data_year: 2026, snapshot_id: 'f'.repeat(64) }; const { result } = setup({ wanted: true });
  await waitFor(() => expect(result.current.status).toBe('error')); expect(result.current.view).toBeNull();
});
test('coming back to the tab does not download the same edition again; a new edition replaces it', async () => {
  const { result } = setup({ wanted: true }); await waitFor(() => expect(result.current.view).not.toBeNull());
  await act(async () => { window.dispatchEvent(new Event('focus')); });
  expect(paths().filter(p => p.endsWith('/geometry'))).toHaveLength(1); expect(result.current.view.snapshot_id).toBe('a'.repeat(64));
  server.seed = 'b'; await act(async () => { window.dispatchEvent(new Event('gis-ldd-publication-change')); });
  await waitFor(() => expect(result.current.view?.snapshot_id).toBe('b'.repeat(64)));
});
test('a withdrawn edition leaves the map on the next check', async () => {
  const { result } = setup({ wanted: true }); await waitFor(() => expect(result.current.view).not.toBeNull());
  server.latest = { data_year: null, snapshot_id: null };
  await act(async () => { window.dispatchEvent(new Event('focus')); });
  await waitFor(() => expect(result.current.status).toBe('none')); expect(result.current.view).toBeNull();
});
test('changing province drops the old parcels in the same render and resets the user choice', async () => {
  const { result, rerender } = setup({ wanted: true }); await waitFor(() => expect(result.current.view).not.toBeNull());
  act(() => result.current.setPreferDynamicWorld(true)); expect(result.current).toMatchObject({ inUse: false, view: null });
  server.latest = { data_year: null, snapshot_id: null };
  rerender({ province: 'Tak', district: null, wanted: true }); expect(result.current).toMatchObject({ status: 'checking', view: null });
  await waitFor(() => expect(result.current.status).toBe('none')); expect(result.current.preferDynamicWorld).toBe(false);
});
test('only the question about the active edition waits for a sleeping server', async () => {
  const { result } = setup({ wanted: true }); await waitFor(() => expect(result.current.view).not.toBeNull());
  expect(gisRequest.mock.calls.filter(([, options]) => options.wake).map(c => c[0])).toEqual(['/published-ldd/latest']);
});

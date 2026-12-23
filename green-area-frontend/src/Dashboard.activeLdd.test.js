import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import Dashboard from './Dashboard';
import { gisConfigured, gisRequest } from './utils/gisClient';
import { fetchWithRetry } from './utils/fetchRetry';
import { publishedLddFixture } from './testFixtures/publishedSnapshots';
// ใช้ hook และตัวสร้างชั้นแผนที่ของจริง จำลองแค่เครือข่ายกับ WebGL
vi.mock('./utils/gisClient', () => ({ gisConfigured: vi.fn(), gisRequest: vi.fn() }));
vi.mock('./utils/fetchRetry', async original => ({ ...(await original()), fetchWithRetry: vi.fn() }));
vi.mock('@deck.gl/react', () => ({ default: ({ children, layers }) => <div data-testid="deckgl" data-layers={layers.map(l => l.id).join(',')}>{children}</div> }));
const layer = vi.hoisted(() => class { constructor(props) { this.props = props; this.id = props.id; } });
vi.mock('@deck.gl/layers', () => ({ GeoJsonLayer: layer, BitmapLayer: layer, ScatterplotLayer: layer, TextLayer: layer, IconLayer: layer, PathLayer: layer, PolygonLayer: layer, LineLayer: layer }));
vi.mock('@deck.gl/geo-layers', () => ({ TileLayer: layer }));
vi.mock('@deck.gl/extensions', () => ({ ClipExtension: class {}, CollisionFilterExtension: class {} }));
vi.mock('@deck.gl/core', () => ({ FlyToInterpolator: class {}, WebMercatorViewport: class { getBounds() { return [0, 0, 1, 1]; } } }));
vi.mock('react-map-gl/maplibre', () => ({ default: () => null }));

const auth = { user: { id: 'test', email: 'local@example.invalid' }, profile: { role: 'user', display_name: 'Local' }, signOut: vi.fn() };
const province = { type: 'FeatureCollection', features: [{ type: 'Feature', properties: { name: 'Bangkok Metropolis' },
  geometry: { type: 'Polygon', coordinates: [[[100.4, 13.6], [100.6, 13.6], [100.6, 13.8], [100.4, 13.8], [100.4, 13.6]]] } }] };
let latest;
const reply = body => ({ ok: true, status: 200, json: async () => body });
const tileCalls = () => fetchWithRetry.mock.calls.map(c => String(c[0])).filter(u => u.includes('landuse-tiles'));
const analysisCalls = () => fetchWithRetry.mock.calls.map(c => String(c[0])).filter(u => u.includes('/analysis/landuse/'));
const layers = () => screen.getByTestId('deckgl').getAttribute('data-layers');
beforeEach(() => {
  window.history.replaceState(null, '', '/?p=Bangkok%20Metropolis');
  const { geometry, ...summary } = publishedLddFixture(); summary.summary.area_by_main_m2 = { U: 1e6, A: 3e6, F: 0, W: 0, M: 0 };
  latest = async () => ({ data_year: 2026, snapshot_id: summary.snapshot_id });
  gisConfigured.mockReset().mockReturnValue(true);
  gisRequest.mockReset().mockImplementation(async path => path.endsWith('/latest') ? latest() : path.endsWith('/geometry') ? geometry : path === '/published-ldd' ? summary : null);
  fetchWithRetry.mockReset().mockImplementation(async raw => {
    const url = String(raw);
    if (url.includes('landuse-tiles')) return reply({ tile_url: 'https://tiles/{z}', source_label: 'Dynamic World', data_year: 2025,
      categories: [{ code: 'U', name_th: 'ชุมชน', color: 'e5534b' }] });
    if (url.includes('/monthly')) return reply({ monthly: [] });
    if (url.includes('/ndvi/')) return reply({ year: 2025, ndvi_mean: 0.4, ndvi_min: 0.1, ndvi_max: 0.8, green_area_pct: 40 });
    if (url.includes('/lst/')) return reply({ year: 2025, lst_mean: 33, lst_min: 28, lst_max: 40 });
    return { ok: false, status: 503, json: async () => ({}) };
  });
});
async function openLanduse() {
  render(<Dashboard thailandData={province} loading={false} theme="light" onToggleTheme={vi.fn()} auth={auth} onGoHome={vi.fn()} onCookieSettings={vi.fn()} onOpenPolicy={vi.fn()} />);
  fireEvent.click(await screen.findByRole('button', { name: 'ที่ดิน' }));
}

const openCard = async () => { fireEvent.click(await screen.findByRole('button', { name: /การใช้ที่ดิน · 5 ประเภทหลัก/ })); return screen.findByText('วิเคราะห์สัดส่วน'); };

test('an active edition replaces only the land-use layer and never asks GEE for it', async () => {
  await openLanduse(); await waitFor(() => expect(layers()).toContain('active-ldd-'));
  expect(layers()).not.toContain('raster-overlay'); expect(layers()).toContain('province'); expect(tileCalls()).toEqual([]);
  expect(screen.getByLabelText('คำอธิบายประเภทการใช้ที่ดิน')).toHaveTextContent('กรมพัฒนาที่ดิน (LDD) · ฉบับปี พ.ศ. 2569');
  expect(screen.getByRole('button', { name: 'วาดพื้นที่วิเคราะห์เอง' })).toBeEnabled();
  expect(screen.getByRole('button', { name: 'พื้นที่ที่บันทึกไว้' })).toBeEnabled();
});
test('the summary card follows the same source, and one switch moves the map and the card together', async () => {
  await openLanduse(); await waitFor(() => expect(layers()).toContain('active-ldd-'));
  const analyse = await openCard(); fireEvent.click(analyse);
  expect(await screen.findByLabelText(/สัดส่วนการใช้ที่ดิน: .*75%/)).toBeInTheDocument(); expect(analysisCalls()).toEqual([]);
  fireEvent.click(screen.getByText('Dynamic World', { selector: '[aria-label="แหล่งข้อมูลชั้นที่ดิน"] button' }));
  await waitFor(() => expect(layers()).toContain('raster-overlay-landuse')); expect(layers()).not.toContain('active-ldd-');
  expect(tileCalls()).toHaveLength(1); expect(screen.queryByLabelText(/สัดส่วนการใช้ที่ดิน: /)).not.toBeInTheDocument();
  fireEvent.click(analyse); await waitFor(() => expect(analysisCalls()[0]).toContain('source=dynamic_world'));
});
test.each([['none', async () => ({ data_year: null, snapshot_id: null })], ['unreadable', async () => { throw new Error('409'); }]])(
  'an edition that is %s falls back to Dynamic World', async (kind, answer) => {
    latest = answer; await openLanduse(); await waitFor(() => expect(layers()).toContain('raster-overlay-landuse'));
    expect(screen.getByLabelText('คำอธิบายประเภทการใช้ที่ดิน')).toHaveTextContent('Dynamic World');
    // แจ้งที่คำอธิบายสีบนแผนที่ด้วย เพราะการ์ดด้านข้างพับอยู่เป็นค่าเริ่มต้น
    const notes = () => screen.queryAllByText(/อ่านข้อมูล LDD ที่เปิดใช้ไม่ได้/).length;
    expect(notes()).toBe(kind === 'unreadable' ? 1 : 0); await openCard();
    expect(notes()).toBe(kind === 'unreadable' ? 2 : 0);
  });
test('with GIS off the map asks for Dynamic World exactly as before and sends no GIS request', async () => {
  gisConfigured.mockReturnValue(false); await openLanduse(); await waitFor(() => expect(layers()).toContain('raster-overlay-landuse'));
  expect(tileCalls()).toHaveLength(1); expect(gisRequest).not.toHaveBeenCalled();
  expect(screen.queryByRole('group', { name: 'แหล่งข้อมูลชั้นที่ดิน' })).not.toBeInTheDocument();
});

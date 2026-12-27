// แนวโน้มผูกกับพื้นที่ที่เลือก: ใช้ Dashboard กับ hook ของจริง จำลองแค่เครือข่ายกับ WebGL
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import Dashboard from './Dashboard';
import { API_BASE } from './constants';
import { fetchWithRetry } from './utils/fetchRetry';

vi.mock('./utils/fetchRetry', async original => ({ ...(await original()), fetchWithRetry: vi.fn() }));
vi.mock('@deck.gl/react', () => ({ default: ({ children }) => <div data-testid="deckgl">{children}</div> }));
const layer = vi.hoisted(() => class { constructor(props) { this.props = props; this.id = props.id; } });
vi.mock('@deck.gl/layers', () => ({ GeoJsonLayer: layer, BitmapLayer: layer, ScatterplotLayer: layer, TextLayer: layer, IconLayer: layer, PathLayer: layer, PolygonLayer: layer, LineLayer: layer }));
vi.mock('@deck.gl/geo-layers', () => ({ TileLayer: layer }));
vi.mock('@deck.gl/extensions', () => ({ ClipExtension: class {}, CollisionFilterExtension: class {} }));
vi.mock('@deck.gl/core', () => ({ FlyToInterpolator: class {}, WebMercatorViewport: class { getBounds() { return [0, 0, 1, 1]; } } }));
vi.mock('react-map-gl/maplibre', () => ({ default: () => null }));
vi.mock('./utils/mapLayers', () => ({ buildMapLayers: () => [] }));   // jsdom ไม่มี canvas สำหรับป้ายชื่ออำเภอ

const geometry = { type: 'Polygon', coordinates: [[[98, 16], [99, 16], [99, 17], [98, 17], [98, 16]]] };
const collection = (properties) => ({ type: 'FeatureCollection', features: [{ type: 'Feature', properties, geometry }] });
const reply = body => ({ ok: true, status: 200, json: async () => body });

test('อำเภอที่เลือกถูกใช้ในคำขอ และล้างอำเภอแล้วค่าของอำเภอไม่ค้างใต้ชื่อจังหวัด', async () => {
  window.history.replaceState(null, '', '/?p=Tak&d=MaeSot&tab=trend');
  const realFetch = globalThis.fetch;
  globalThis.fetch = vi.fn(async () => reply(collection({ province: 'Tak', name: 'MaeSot', name_th: 'แม่สอด' })));
  fetchWithRetry.mockImplementation(async raw => {
    const url = String(raw);
    if (url.includes('/timeseries/')) return reply({ years: [], summary: {}, missing: {}, excluded_years: [], forecast: {} });
    if (url.includes('/monthly')) return reply({ monthly: [] });
    if (url.includes('/ndvi/')) return reply({ ndvi_mean: 0.4, green_area_pct: 40 });
    if (url.includes('/lst/')) return reply({ lst_mean: 33 });
    return { ok: false, status: 503, json: async () => ({}) };
  });
  try {
    render(<Dashboard thailandData={collection({ name: 'Tak' })} loading={false} theme="light" onToggleTheme={vi.fn()}
      auth={{ user: { id: 'u' }, profile: { role: 'user' }, signOut: vi.fn() }}
      onGoHome={vi.fn()} onCookieSettings={vi.fn()} onOpenPolicy={vi.fn()} />);
    await waitFor(() => expect(window.location.search).toContain('d=MaeSot'));
    fetchWithRetry.mockClear();
    fireEvent.click(await screen.findByRole('button', { name: 'ดูแนวโน้ม' }));
    expect(await screen.findByText('อำเภอแม่สอด จังหวัดตาก')).toBeInTheDocument();
    const asked = fetchWithRetry.mock.calls.map(c => String(c[0]).replace(API_BASE, ''));
    expect(asked.filter(u => u.startsWith('/ndvi/Tak/districts/MaeSot?year='))).toHaveLength(3);
    expect(asked.some(u => u.startsWith('/analysis/timeseries/Tak?') && u.includes('district_name=MaeSot'))).toBe(true);
    expect(screen.getByRole('table')).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('tab')[0]);
    fireEvent.click(await screen.findByRole('button', { name: 'ล้างอำเภอ' }));
    fireEvent.click(screen.getByRole('tab', { name: 'แนวโน้ม' }));
    await waitFor(() => expect(window.location.search).not.toContain('d=MaeSot'));
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'ดูแนวโน้ม' })).toBeEnabled();
  } finally { globalThis.fetch = realFetch; }
});

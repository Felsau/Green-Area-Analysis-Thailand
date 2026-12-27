// Smoke test for the dashboard shell. App.test.js can no longer reach it —
// Dashboard is lazy-loaded behind the auth gate, so App's tests stop at the
// landing/sign-in screens. This mounts it directly with a fake signed-in
// `auth`, which is what catches a broken import or a hook wired to the wrong
// prop after the split out of App.js.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import Dashboard from './Dashboard';
import { INITIAL_VIEW_STATE } from './constants';

// WebGL/mapping libs don't run under jsdom — same stubs App.test.js uses.
// deck เก็บ props ล่าสุดที่ส่งให้แผนที่ เพื่อดูตำแหน่งและจำลองรายงานจาก deck.gl
const { deck } = vi.hoisted(() => ({ deck: { props: null } }));
vi.mock('@deck.gl/react', () => ({
  __esModule: true,
  default: (props) => { deck.props = props; return <div data-testid="deckgl">{props.children}</div>; },
}));
vi.mock('@deck.gl/layers', () => ({
  GeoJsonLayer: class {},
  BitmapLayer: class {},
  ScatterplotLayer: class {},
  TextLayer: class {},
}));
vi.mock('@deck.gl/geo-layers', () => ({ TileLayer: class {} }));
vi.mock('@deck.gl/extensions', () => ({ ClipExtension: class {} }));
vi.mock('@deck.gl/core', () => ({
  FlyToInterpolator: class {},
  WebMercatorViewport: class { getBounds() { return [0, 0, 1, 1]; } },
}));
vi.mock('@turf/turf', () => ({ area: () => 0, bbox: () => [0, 0, 0, 0] }));
vi.mock('react-map-gl/maplibre', () => ({ __esModule: true, default: () => null }));
// ป้ายชื่ออำเภอวาดด้วย canvas ซึ่ง jsdom ไม่มี
vi.mock('./utils/mapLayers/districtLayers', () => ({ districtLayers: () => [] }));

const auth = {
  user: { id: 'u1', email: 'test@example.com' },
  profile: { display_name: 'ผู้ทดสอบ', role: 'user' },
  signOut: vi.fn(),
};

const renderDashboard = (props = {}) => render(
  <Dashboard
    thailandData={{ type: 'FeatureCollection', features: [] }}
    loading={false}
    theme="light"
    onToggleTheme={vi.fn()}
    auth={auth}
    onGoHome={vi.fn()}
    onCookieSettings={vi.fn()}
    onOpenPolicy={vi.fn()}
    {...props}
  />
);

beforeEach(() => {
  window.history.replaceState(null, '', '/');  // ล้าง deep-link param จากเทสต์ก่อนหน้า
});

test('mounts the map canvas and the sidebar', async () => {
  renderDashboard();
  expect(await screen.findByTestId('deckgl')).toBeInTheDocument();
  // แถบเครื่องมือบนแผนที่ = ตัวบอกว่า render ผ่านครบทั้งต้นไม้ ไม่ได้หยุดกลางทาง
  expect(screen.getByRole('button', { name: 'วาดพื้นที่วิเคราะห์เอง' })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'พื้นที่ที่บันทึกไว้' })).toBeInTheDocument();
});

test('round-trips the ?tab= deep link through state and back into the URL', async () => {
  // แท็บบนแถบข้างจะ render ก็ต่อเมื่อเลือกจังหวัดแล้ว จึงยืนยันที่ URL แทน:
  // ตัว reader อ่าน ?tab= เข้า state แล้ว writer เขียนกลับ — ถ้า reader พัง
  // sidebarTab จะเป็น 'stats' (ค่า default) แล้ว writer จะล้าง query ทิ้งทั้งอัน
  window.history.replaceState(null, '', '/?tab=recommend');
  renderDashboard();
  await screen.findByTestId('deckgl');
  await waitFor(() => expect(window.location.search).toBe('?tab=recommend'));
});

test('เปิดจากลิงก์ ?p=: แผนที่ไปที่จังหวัดนั้น แม้แผนที่จะพร้อมทีหลังและรายงานตำแหน่งเริ่มต้นกลับมา', async () => {
  window.history.replaceState(null, '', '/?p=Chiang+Mai');
  renderDashboard({
    thailandData: { type: 'FeatureCollection',
                    features: [{ type: 'Feature', properties: { name: 'Chiang Mai' }, geometry: null }] },
  });
  await screen.findByTestId('deckgl');
  // turf ถูก mock ให้ bbox เป็น 0 ทุกค่า → ศูนย์กลาง 0,0 และซูมสูงสุดของการเลือกจังหวัด (10)
  const province = { longitude: 0, latitude: 0, zoom: 10 };
  await waitFor(() => expect(deck.props.viewState).toMatchObject(province));
  // deck.gl รายงานตำแหน่งที่ตัวเองเริ่มด้วย ตอนพร้อมใช้งานและตอนได้ขนาดจริง
  for (const size of [{ width: 300, height: 150 }, { width: 1208, height: 686 }]) {
    act(() => { deck.props.onViewStateChange({
      viewState: { ...INITIAL_VIEW_STATE, ...size }, interactionState: { isDragging: false } }); });
    expect(deck.props.viewState).toMatchObject(province);
  }
});

test('แท็บแนะนำจุดปลูก: ประวัติการปลูกตามจังหวัดที่เลือก ชื่ออำเภอเป็นไทย ผู้ดูแลระบบลบได้', async () => {
  window.history.replaceState(null, '', '/?p=Nan&tab=recommend');
  Element.prototype.scrollIntoView = vi.fn();  // jsdom ไม่มี ช่องค้นหาจังหวัดเรียกใช้
  const record = {
    id: 1, province: 'Nan', district: 'Pua', location: { lat: 19.1, lng: 100.9 }, species: 'สัก', quantity: 20,
    planting_date: '2026-08-12', tree_age: null, created_at: '2026-08-12T03:00:00Z', mine: false,
  };
  const reply = (json) => Promise.resolve({ ok: true, status: 200, json: async () => json });
  global.fetch.mockImplementation((url) => {
    if (url.includes('/planting-records?province=Nan')) return reply({ data: [record], total: 1 });
    if (url.includes('/planting-records')) return reply({ data: [], total: 0 });
    if (url === '/thailand_districts.json') {
      return reply({ features: [{ properties: { province: 'Nan', name: 'Pua', name_th: 'ปัว' } }] });
    }
    return reply({ annual: [], monthly: [], count: 0, data: {} });
  });
  renderDashboard({
    auth: { ...auth, profile: { ...auth.profile, role: 'admin' } },
    thailandData: { type: 'FeatureCollection',
                    features: ['Nan', 'Phuket'].map(name => ({ type: 'Feature', properties: { name }, geometry: null })) },
  });
  expect(await screen.findByText(/อำเภอปัว/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'ลบบันทึก สัก 20 ต้น' })).toBeInTheDocument();

  const search = screen.getByPlaceholderText('ค้นหาหรือเลือกจังหวัด…');
  fireEvent.change(search, { target: { value: 'Phuket' } });
  fireEvent.keyDown(search, { key: 'Enter' });
  expect(await screen.findByText('ยังไม่มีบันทึกการปลูกในจังหวัดนี้')).toBeInTheDocument();
  expect(screen.queryByText(/สัก/)).not.toBeInTheDocument();
});

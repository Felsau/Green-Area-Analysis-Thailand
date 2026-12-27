// Smoke test for the dashboard shell. App.test.js can no longer reach it —
// Dashboard is lazy-loaded behind the auth gate, so App's tests stop at the
// landing/sign-in screens. This mounts it directly with a fake signed-in
// `auth`, which is what catches a broken import or a hook wired to the wrong
// prop after the split out of App.js.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import Dashboard from './Dashboard';
import { INITIAL_VIEW_STATE, LATEST_FULL_YEAR } from './constants';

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

Element.prototype.scrollIntoView = () => {};  // jsdom ไม่มี แต่รายการในช่องค้นหาจังหวัดเรียกใช้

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

// ผ่าน Dashboard จริงตั้งแต่ hook ถึงแท็บ: ถ้าลืมส่งค่าใดค่าหนึ่งต่อกัน กล่องหรือปุ่มจะหายไปเฉย ๆ
test('เปรียบเทียบ: บอกจังหวัดที่ไม่มีข้อมูล แล้ววิเคราะห์ให้จากปุ่มเดียว', async () => {
  const analysed = new Set(['Tak']);
  const json = (body) => ({ ok: true, status: 200, headers: { get: () => null }, json: async () => body });
  vi.spyOn(global, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost');
    const province = url.pathname.match(/^\/ndvi\/([^/]+)$/)?.[1];
    if (province) { analysed.add(decodeURIComponent(province)); return json({ year: LATEST_FULL_YEAR, ndvi_mean: 0.5 }); }
    if (url.pathname === '/compare') {
      const year = Number(url.searchParams.get('year'));
      return json({ year, data: url.searchParams.get('provinces').split(',').map(q => (analysed.has(q)
        ? { province: q, available: true, ndvi_mean: 0.5, green_area_pct: 60 } : { province: q, available: false })) });
    }
    return json({ type: 'FeatureCollection', features: [], annual: [], data: {} });
  });
  window.history.replaceState(null, '', '/?p=Tak&tab=compare');
  renderDashboard({ thailandData: { type: 'FeatureCollection', features: ['Tak', 'Nan'].map(name => (
    { type: 'Feature', properties: { name }, geometry: null })) } });
  fireEvent.click(await screen.findByRole('button', { name: '+ เพิ่ม ตาก' }));
  fireEvent.change(screen.getByPlaceholderText('ค้นหาหรือเลือกจังหวัด…'), { target: { value: 'น่าน' } });
  fireEvent.mouseDown(await screen.findByRole('option', { name: /น่าน/ }));
  fireEvent.click(await screen.findByRole('button', { name: '+ เพิ่ม น่าน' }));
  analysed.delete('Nan');   // การเปิดดูจังหวัดทำให้มีข้อมูลแล้ว ย้อนให้เหมือนปีที่ยังไม่มีใครเปิดดู
  fireEvent.click(screen.getByRole('button', { name: 'เปรียบเทียบ 2 จังหวัด' }));
  expect(await screen.findByText(`ยังไม่มีข้อมูลปี ${LATEST_FULL_YEAR}`)).toBeInTheDocument();
  expect(screen.getByText(`ผลเปรียบเทียบ ปี ${LATEST_FULL_YEAR}`)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'วิเคราะห์จังหวัดที่ขาด' }));
  await waitFor(() => expect(screen.queryByText(`ยังไม่มีข้อมูลปี ${LATEST_FULL_YEAR}`)).not.toBeInTheDocument());
  expect(analysed.has('Nan')).toBe(true);
  global.fetch.mockRestore();
});

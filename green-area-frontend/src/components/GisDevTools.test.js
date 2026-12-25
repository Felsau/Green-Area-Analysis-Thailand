import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import GisManagement from './GisManagement';
import { gisConfigured, gisRequest } from '../utils/gisClient';

// C32 item 4: the four developer tools show only when VITE_GIS_DEV_TOOLS is 'true'.
// (a) synthetic data option and Offline Synthetic jobs, (b) fixture choice, (c) manifest field, (d) V1/V2 note.
vi.mock('../utils/gisClient', async original => ({ ...await original(), gisConfigured: vi.fn(() => true), gisRequest: vi.fn() }));
const ds = { id: '10000000-0000-4000-8000-000000000001', title: 'ทดสอบ LDD', province: 'Bangkok Metropolis', data_year: 2026, month: 0, kind: 'ldd_shapefile', purpose: 'landuse', revision: 3, active_edition_id: null };
const v1 = { id: '20000000-0000-4000-8000-000000000002', dataset_id: ds.id, state: 'draft', input_revision: 4, input_hash: 'a'.repeat(64),
  manifest: { schema_version: 1, provider: 'synthetic', fixture_id: 'test-fixture', sha256: 'b'.repeat(64), data_kind: 'polygon' } };
const officer = { admin: false, officer: true, activation_enabled: false, processing_enabled: true,
  capabilities: ['read_catalog','create_dataset','edit_draft','clone_edition','enqueue_validation','eligible_retry'] };
const page = data => ({ data, next_cursor: null, has_more: false });
const writes = () => gisRequest.mock.calls.filter(([, options]) => options?.method);
function respond(path, options = {}, modes) {
  if (options.method) return Promise.resolve({ id: 'new-item' });
  if (path === '/processing-options') return Promise.resolve({ districts: [], live_enabled: false, ...(modes ? { modes } : {}) });
  if (path === '/provinces') return Promise.resolve(page([{ name_en: ds.province, name_th: 'กรุงเทพมหานคร' }]));
  if (path === '/datasets') return Promise.resolve(page([ds]));
  if (path === `/datasets/${ds.id}`) return Promise.resolve(ds);
  if (path === `/datasets/${ds.id}/editions`) return Promise.resolve(page([v1]));
  return Promise.resolve(page([]));
}
function show(modes) {
  gisRequest.mockImplementation((path, options) => respond(path, options, modes));
  render(<GisManagement access={{ me: officer, allowed: true, refresh: vi.fn(), loading: false }} userId="user" onBack={vi.fn()} />);
}
async function openDataset() {
  fireEvent.click(await screen.findByRole('button', { name: ds.title }));
  return screen.findByRole('region', { name: 'ชุดข้อมูลที่เลือก' });
}
async function openProcessingForm() {
  fireEvent.click(screen.getByRole('tab', { name: 'ประมวลผล NDVI/LST' }));
  // The button stays disabled until /provinces resolves; a click before that is lost.
  const button = await screen.findByRole('button', { name: 'สร้างงานประมวลผล NDVI/LST' });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  return screen.findByRole('dialog');
}
beforeEach(() => { vi.clearAllMocks(); gisConfigured.mockReturnValue(true); });
afterEach(() => { vi.unstubAllEnvs(); });

test('C32-4 by default the dataset page has no manifest, fixture or V1/V2 tools', async () => {
  show();
  const detail = await openDataset();
  await within(detail).findByText(/ฉบับข้อมูล 1 ในหน้านี้/);
  expect(within(detail).queryByRole('button', { name: 'สร้าง Edition' })).toBeNull();
  expect(within(detail).queryByText('การสร้างฉบับด้วย Manifest ใช้สำหรับข้อมูลจำลองที่ลงทะเบียนไว้เท่านั้น')).toBeNull();
  expect(within(detail).queryByRole('button', { name: 'แก้ Manifest' })).toBeNull();
  expect(within(detail).queryByText(/Worker Native ปัจจุบัน/)).toBeNull();
});

test('C32-4 with VITE_GIS_DEV_TOOLS=true the dataset page shows the manifest, fixture and V1/V2 tools', async () => {
  vi.stubEnv('VITE_GIS_DEV_TOOLS', 'true');
  show();
  const detail = await openDataset();
  await within(detail).findByText(/ฉบับข้อมูล 1 ในหน้านี้/);
  expect(within(detail).getByRole('button', { name: 'สร้าง Edition' })).toBeInTheDocument();
  expect(within(detail).getByText('การสร้างฉบับด้วย Manifest ใช้สำหรับข้อมูลจำลองที่ลงทะเบียนไว้เท่านั้น')).toBeInTheDocument();
  expect(within(detail).getByRole('button', { name: 'แก้ Manifest' })).toBeInTheDocument();
  expect(within(detail).getByText(/Worker Native ปัจจุบัน/)).toBeInTheDocument();
  fireEvent.click(within(detail).getByRole('button', { name: 'สร้าง Edition' }));
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText(/ยังไม่มี API สำหรับเลือก Fixture อัตโนมัติ/)).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Manifest JSON (Synthetic V1/V2)')).toBeInTheDocument();
});

test('C32-4 by default the processing form offers no synthetic source and cannot send a synthetic job', async () => {
  show();
  const dialog = await openProcessingForm();
  expect(await within(dialog).findByRole('note')).toHaveTextContent('ยังไม่มีแหล่งข้อมูลจริงที่พร้อมใช้');
  expect(within(dialog).queryByRole('option', { name: 'ข้อมูลจำลอง' })).toBeNull();
  expect(within(dialog).queryByLabelText('ชุดข้อมูลจำลอง')).toBeNull();
  fireEvent.change(within(dialog).getByLabelText('จังหวัดประมวลผล'), { target: { value: ds.province } });
  fireEvent.click(within(dialog).getByRole('button', { name: 'ตรวจทานคำสั่ง' }));
  expect(within(dialog).getByRole('alert')).toHaveTextContent('ยังไม่มีแหล่งข้อมูลจริงที่พร้อมใช้');
  expect(screen.queryByRole('button', { name: 'ยืนยันดำเนินการ' })).toBeNull();
  expect(writes()).toHaveLength(0);
});

test('C32-4 by default a backend that offers GEE leaves only the GEE source', async () => {
  show(['offline_synthetic', 'gee_dashboard']);
  const dialog = await openProcessingForm();
  const source = await within(dialog).findByLabelText('แหล่งข้อมูล');
  expect([...source.options].map(o => o.value)).toEqual(['gee_dashboard']);
  expect(within(dialog).getByRole('note')).toHaveTextContent('ภาพดาวเทียมจริงใน Google Earth Engine');
});

test('C32-4 with VITE_GIS_DEV_TOOLS=true the processing form offers the synthetic source and test data', async () => {
  vi.stubEnv('VITE_GIS_DEV_TOOLS', 'true');
  show(['offline_synthetic', 'gee_dashboard']);
  const dialog = await openProcessingForm();
  const source = await within(dialog).findByLabelText('แหล่งข้อมูล');
  expect([...source.options].map(o => o.value)).toEqual(['offline_synthetic', 'gee_dashboard']);
  expect(within(dialog).getByLabelText('ชุดข้อมูลจำลอง')).toBeInTheDocument();
  expect(within(dialog).getByRole('note')).toHaveTextContent('ข้อมูลจำลองเท่านั้น');
});

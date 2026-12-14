import { fireEvent, render, screen, within } from '@testing-library/react';
import GisManagement from './GisManagement';
import { gisConfigured, gisRequest } from '../utils/gisClient';

// C27-2: the set panel counts only parts that are not withdrawn.
vi.mock('../utils/gisClient', async original => ({ ...await original(), gisConfigured: vi.fn(() => true), gisRequest: vi.fn() }));
const ds = { id: '10000000-0000-4000-8000-000000000001', title: 'ทดสอบ LDD', province: 'Bangkok Metropolis', data_year: 2026, month: 0, kind: 'ldd_shapefile', purpose: 'landuse', revision: 3, active_edition_id: null };
const officer = { admin: false, officer: true, activation_enabled: false, ldd_upload_enabled: true,
  capabilities: ['read_catalog','create_dataset','edit_draft','clone_edition','enqueue_validation','eligible_retry'] };
const page = data => ({ data, next_cursor: null, has_more: false });
const access = me => ({ me, allowed: true, refresh: vi.fn(), loading: false });
// Same shape as gis.ldd_set_status in migration 057: part_status lists every set_part, withdrawn ones included.
const setStatus = (parts, partStatus, withdrawn) => ({ parts, set_parts: partStatus.filter(p => p.status === 'counted').map(p => p.set_part),
  total_area_m2: 0, outside_area_m2: 0, share: null, share_max: 0.02, min_m2: 1000, flagged: partStatus.some(p => p.status === 'pending'),
  reasons: partStatus.some(p => p.status === 'pending') ? ['SET_PART_PENDING'] : [], part_status: partStatus, failed_files: [], withdrawn_parts: withdrawn });
function respond(path, options = {}, status) {
  if (options.method) return Promise.resolve({ id: 'new-item' });
  if (path === `/datasets/${ds.id}/ldd-set-status`) return Promise.resolve(status());
  if (path === '/provinces') return Promise.resolve(page([{ name_en: ds.province, name_th: 'กรุงเทพมหานคร' }]));
  if (path === '/datasets') return Promise.resolve(page([ds]));
  if (path === `/datasets/${ds.id}`) return Promise.resolve(ds);
  return Promise.resolve(page([]));
}
async function openDataset() {
  render(<GisManagement access={access(officer)} userId="user" onBack={vi.fn()} />);
  fireEvent.click(await screen.findByRole('button', { name: ds.title }));
  await screen.findByText('ฉบับข้อมูล (หน้านี้)');
}
beforeEach(() => { vi.clearAllMocks(); gisConfigured.mockReturnValue(true); });

test('C27-2 set panel counts parts that are not withdrawn and shows the withdrawn count apart', async () => {
  const status = () => setStatus(2, [
    { set_part: 'north', status: 'counted', edition_id: '20000000-0000-4000-8000-000000000002', uploaded_at: '2026-05-01T00:00:00Z' },
    { set_part: 'south', status: 'counted', edition_id: '20000000-0000-4000-8000-000000000003', uploaded_at: '2026-05-02T00:00:00Z' },
    { set_part: 'west', status: 'withdrawn', edition_id: null, uploaded_at: null },
  ], ['west']);
  gisRequest.mockImplementation((path, options) => respond(path, options, status));
  await openDataset();
  const panel = await screen.findByRole('region', { name: 'สถานะชุดข้อมูล LDD หลายไฟล์' });
  expect(within(panel).getByText(/^จำนวนส่วนในชุด:/)).toHaveTextContent('จำนวนส่วนในชุด: 2 ส่วน (ถอนแล้ว 1 ส่วน) · นับรวมในชุดแล้ว 2 ส่วน');
});

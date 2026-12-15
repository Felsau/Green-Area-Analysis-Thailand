import { act, fireEvent, render, screen, within } from '@testing-library/react';
import GisManagement from './GisManagement';
import { gisConfigured, gisRequest } from '../utils/gisClient';

// C27-2 regression guard: the set panel reloads by itself after an upload succeeds.
// The C27 symptom (panel stays hidden until a manual refresh) did not reproduce in vitest or on T0,
// so this test passes on bcc2915 too; it only guards against a future regression.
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

test('C27-2 set panel reloads by itself after an upload succeeds', async () => {
  let uploaded = false;
  const status = () => uploaded
    ? setStatus(0, [{ set_part: 'east-1', status: 'pending', edition_id: '20000000-0000-4000-8000-000000000009', uploaded_at: '2026-05-03T00:00:00Z' }], [])
    : setStatus(0, [], []);
  gisRequest.mockImplementation((path, options = {}) => {
    if (options.method && path === `/datasets/${ds.id}/ldd-uploads`) { uploaded = true; return Promise.resolve({ id: '20000000-0000-4000-8000-000000000009', state: 'draft' }); }
    return respond(path, options, status);
  });
  await openDataset();
  expect(screen.queryByRole('region', { name: 'สถานะชุดข้อมูล LDD หลายไฟล์' })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'อัปโหลด LDD ZIP', exact: true }));
  const file = new File(['PK mock'], 'LU_x_2568.zip', { type: 'application/zip' });
  fireEvent.change(await screen.findByLabelText('ไฟล์ LDD Shapefile ZIP'), { target: { files: [file] } });
  fireEvent.change(screen.getByLabelText('แหล่งที่มาของข้อมูล'), { target: { value: 'LDD 2568' } });
  const NativeFormData = globalThis.FormData;
  const spy = vi.spyOn(globalThis, 'FormData').mockImplementation(function(form) {
    const data = new NativeFormData(form); data.set('file', file); return data;
  });
  fireEvent.submit(screen.getByRole('dialog').querySelector('form'));
  spy.mockRestore();
  const confirmButton = await screen.findByRole('button', { name: 'ยืนยันดำเนินการ' });
  await act(async () => { fireEvent.click(confirmButton); });
  // No click on "รีเฟรชรายการ" or any other refresh control.
  const panel = await screen.findByRole('region', { name: 'สถานะชุดข้อมูล LDD หลายไฟล์' });
  expect(within(panel).getByText('east-1')).toBeInTheDocument();
});

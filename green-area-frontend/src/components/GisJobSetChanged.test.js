import { fireEvent, render, screen, within } from '@testing-library/react';
import GisManagement from './GisManagement';
import { gisConfigured, gisRequest } from '../utils/gisClient';

// C25-3: a prepare job failed because the set changed. Migration 057 stores the job as error_code
// 'transient', the attempt as 'invalid_data', and the attempt's validation_report carries
// GIS_SET_CHANGED_DURING_PREPARE. The page must say that, not "a temporary system problem".
vi.mock('../utils/gisClient', async original => ({ ...await original(), gisConfigured: vi.fn(() => true), gisRequest: vi.fn() }));
const MESSAGE = 'มีส่วนของชุดถูกเพิ่ม แก้ หรือถอนระหว่างที่ระบบเตรียมข้อมูล กรุณากดขอลองใหม่';
const ds = { id: '10000000-0000-4000-8000-000000000001', title: 'ทดสอบ LDD', province: 'Bangkok Metropolis', data_year: 2026, month: 0, kind: 'ldd_shapefile', purpose: 'landuse', revision: 3, active_edition_id: null };
const ed = { id: '20000000-0000-4000-8000-000000000002', dataset_id: ds.id, state: 'validated', input_revision: 4, input_hash: 'a'.repeat(64), manifest: null };
const job = { id: '30000000-0000-4000-8000-000000000003', edition_id: ed.id, parent_job_id: null, kind: 'prepare_ldd_edition', input_revision: 4,
  input_hash: ed.input_hash, state: 'failed', attempt_count: 2, progress: 0, error_code: 'transient' };
const other = { ...job, id: '30000000-0000-4000-8000-000000000004', attempt_count: 1 };
// The fail_report built by gis.ldd_prepare_worker in 057, as gis_read('attempts') returns it.
const setChangedReport = { schema_version: 1, method_version: 'ldd-geometry-area-v2', valid: false, error_code: 'GIS_SET_CHANGED_DURING_PREPARE',
  dataset_id: ds.id, edition_id: ed.id, job_id: job.id, validation_result_id: '40000000-0000-4000-8000-000000000004',
  source_sha256: 'b'.repeat(64), input_hash: ed.input_hash, input_revision: 4, artifacts: {} };
const attempt = (no, report) => ({ id: `5000000${no}-0000-4000-8000-000000000005`, job_id: job.id, attempt_no: no, state: 'failed', progress: 0,
  started_at: `2026-05-0${no}T00:00:00Z`, finished_at: `2026-05-0${no}T00:01:00Z`, validation_report: report, error_code: report ? 'invalid_data' : 'transient' });
const officer = { admin: false, officer: true, activation_enabled: false, capabilities: ['read_catalog','create_dataset','edit_draft','clone_edition','enqueue_validation','eligible_retry'] };
const page = data => ({ data, next_cursor: null, has_more: false });
const access = me => ({ me, allowed: true, refresh: vi.fn(), loading: false });
function serve(attempts) {
  gisRequest.mockImplementation(path => {
    if (path === '/provinces') return Promise.resolve(page([{ name_en: ds.province, name_th: 'กรุงเทพมหานคร' }]));
    if (path === '/datasets') return Promise.resolve(page([ds]));
    if (path === `/datasets/${ds.id}`) return Promise.resolve(ds);
    if (path === `/editions/${ed.id}`) return Promise.resolve(ed);
    if (path === '/jobs') return Promise.resolve(page([job, other]));
    if (path === `/jobs/${job.id}`) return Promise.resolve(job);
    if (path === `/jobs/${job.id}/attempts`) return Promise.resolve(page(attempts));
    return Promise.resolve(page([]));
  });
}
async function openJob() {
  render(<GisManagement access={access(officer)} userId="user" onBack={vi.fn()} />);
  fireEvent.click(screen.getByRole('tab', { name: 'งานและรายงาน', exact: true }));
  fireEvent.click(await screen.findByRole('button', { name: 'ดูงานตรวจสอบ 1' }));
  return screen.findByRole('region', { name: 'รายละเอียดงานและรายงาน' });
}
beforeEach(() => { vi.clearAllMocks(); gisConfigured.mockReturnValue(true); });

test('C25-3 job status line shows "มีส่วนของชุดถูกเพิ่ม แก้ หรือถอนระหว่างที่ระบบเตรียมข้อมูล กรุณากดขอลองใหม่" when the latest attempt reports it', async () => {
  serve([attempt(1, null), attempt(2, setChangedReport)]);
  const detail = await openJob();
  const line = await within(detail).findByText(MESSAGE, { selector: 'p' });
  expect(line.closest('article')).toBeNull();
  expect(within(detail).queryByText('ปัญหาชั่วคราวของระบบ', { selector: 'p' })).toBeNull();
  expect(within(detail).getByText(`รหัสผลตรวจ: ${MESSAGE}`)).toBeInTheDocument();
  expect(within(detail).getByRole('button', { name: 'ขอลองใหม่' })).toBeInTheDocument();
  // Attempts are read only for the job the user opened, not for every job in the list.
  const attemptReads = gisRequest.mock.calls.map(([path]) => path).filter(path => path.endsWith('/attempts'));
  expect(new Set(attemptReads)).toEqual(new Set([`/jobs/${job.id}/attempts`]));
});

test('C25-3 job status line stays a temporary problem when only an older attempt reported the set change', async () => {
  serve([attempt(1, setChangedReport), attempt(2, null)]);
  const detail = await openJob();
  expect(await within(detail).findByText('ปัญหาชั่วคราวของระบบ', { selector: 'p' })).toBeInTheDocument();
  expect(within(detail).getAllByText(`รหัสผลตรวจ: ${MESSAGE}`)).toHaveLength(1);
});

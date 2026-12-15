import { act, fireEvent, render, screen, within } from '@testing-library/react';
import GisManagement from './GisManagement';
import { gisConfigured, gisRequest } from '../utils/gisClient';

// C32 items 5-8: one Thai word per meaning, no developer words outside the technical boxes,
// one "validated but not activated" warning, and failed reports keep every reason.
vi.mock('../utils/gisClient', async original => ({ ...await original(), gisConfigured: vi.fn(() => true), gisRequest: vi.fn() }));
const ds = { id: '10000000-0000-4000-8000-000000000001', title: 'ทดสอบ LDD', province: 'Bangkok Metropolis', data_year: 2026, month: 0, kind: 'ldd_shapefile', purpose: 'landuse', revision: 3, active_edition_id: null };
const upload = { upload_id: '70000000-0000-4000-8000-000000000007', sha256: 'c'.repeat(64), byte_size: 1906, crs: 'EPSG:32647', encoding: 'cp874', created_at: '2026-05-01T00:00:00Z', source_label: 'กรมพัฒนาที่ดิน' };
const validated = { id: '20000000-0000-4000-8000-000000000002', dataset_id: ds.id, state: 'validated', input_revision: 4, input_hash: 'a'.repeat(64), validated_result_id: '80000000-0000-4000-8000-000000000008', manifest: { schema_version: 2 }, upload };
const draft = { ...validated, id: '20000000-0000-4000-8000-000000000003', state: 'draft', validated_result_id: null };
const failedReport = { provider_build: 'ldd-local-v1', upload_id: upload.upload_id, valid: false, error_code: 'MISSING_COMPONENT_PRJ',
  errors: [{ code: 'MISSING_COMPONENT_PRJ', count: 1 }, { code: 'SOURCE_HASH_MISMATCH', count: 1 }], checks: [], province: ds.province, data_year: 2026,
  crs: 'EPSG:32647', encoding: 'cp874', statistics: { feature_count: 2 }, warnings: [],
  audit: { policy_version: 'ldd-policy-v2', outcome: 'rejected', field_profile: 'ldd-lu-text-v1', declared_area_units: 'm2',
    feature_outcomes: { accepted: 0, accepted_with_warnings: 0, review_required: 0, rejected: 2 }, boundary: { minor: 0, review: 1, fatal: 0, outside_area_m2: 12.5 } } };
const job = { id: '30000000-0000-4000-8000-000000000003', edition_id: draft.id, state: 'failed', input_revision: 4, input_hash: draft.input_hash, attempt_count: 1, progress: 100, parent_job_id: null, error_code: 'invalid_data', result: { report: failedReport } };
const attempt = { id: '90000000-0000-4000-8000-000000000009', state: 'expired', attempt_no: 1, progress: 0, error_code: 'lease_expired', validation_report: failedReport };
const setStatus = { parts: 1, set_parts: ['north'], total_area_m2: 5000000, outside_area_m2: 12345.5, share: 0.0024691, share_max: 0.02, min_m2: 1000, flagged: true,
  reasons: ['SET_PART_FAILED'],
  part_status: [{ set_part: 'north', status: 'counted', edition_id: validated.id, uploaded_at: '2026-05-01T00:00:00Z' },
    { set_part: 'south', status: 'failed', edition_id: draft.id, uploaded_at: '2026-05-02T00:00:00Z' },
    { set_part: 'west', status: 'withdrawn', edition_id: null, uploaded_at: null }],
  failed_files: [{ set_part: 'south', edition_id: draft.id, job_id: job.id, job_error_code: 'invalid_data', report_error_code: 'MISSING_COMPONENT_PRJ', blocking: true }],
  withdrawn_parts: ['west'] };
const prepared = { status: 'verified_for_local_review', ready_for_publication: true, prepared: true, method_version: 'ldd-source-area-v1',
  job: { id: job.id, progress: 100, state: 'succeeded' }, attempts: [{}], geometry: { features: [] },
  summary: { feature_count: 2, total_area_m2: 6400, area_by_code_m2: { A101: 6400 }, metadata: { source_sha256: 'b'.repeat(64) } } };
const admin = { admin: true, officer: true, activation_enabled: false, processing_enabled: true, ldd_upload_enabled: true, ldd_prepare_enabled: true, ldd_publication_enabled: true,
  capabilities: ['read_catalog','create_dataset','edit_draft','clone_edition','enqueue_validation','eligible_retry','grant_officer','revoke_officer'] };
const page = data => ({ data, next_cursor: null, has_more: false });
function respond(path, options = {}) {
  if (options.method) return Promise.resolve({ id: 'new-item' });
  if (path === '/provinces') return Promise.resolve(page([{ name_en: ds.province, name_th: 'กรุงเทพมหานคร' }]));
  if (path === '/datasets') return Promise.resolve(page([ds]));
  if (path === `/datasets/${ds.id}`) return Promise.resolve(ds);
  if (path === `/datasets/${ds.id}/editions`) return Promise.resolve(page([validated, draft]));
  if (path === `/datasets/${ds.id}/ldd-set-status`) return Promise.resolve(setStatus);
  if (path === `/editions/${validated.id}/prepared`) return Promise.resolve(prepared);
  if (path === `/editions/${draft.id}`) return Promise.resolve(draft);
  if (path === '/jobs') return Promise.resolve(page([job]));
  if (path === `/jobs/${job.id}`) return Promise.resolve(job);
  if (path === `/jobs/${job.id}/attempts`) return Promise.resolve(page([attempt]));
  return Promise.resolve(page([]));
}
const FORBIDDEN = ['Dataset', 'dataset', 'Edition', 'edition', 'validated', 'Validated', 'active', 'Active', 'Manifest', 'manifest',
  'Synthetic', 'synthetic', 'Lease', 'Worker', 'worker', 'Retry', 'retry', 'Idempotency', 'Revision', 'revision', 'Field Profile', 'SHA256'];
const OLD_WARNINGS = ['ไม่ได้เปิดใช้อัตโนมัติ', 'ไม่เปิดใช้อัตโนมัติ', 'ยังไม่เท่ากับการเปิดใช้งาน', 'ไม่เปิดใช้ข้อมูลโดยอัตโนมัติ',
  'ตรวจผ่านไม่ได้เปิดใช้ข้อมูลอัตโนมัติ', 'ยังไม่ได้เปิดใช้ฉบับนี้', 'ยังไม่เปิดใช้บน Dashboard', 'ไม่มีการเปิดใช้ Edition อัตโนมัติ'];
const WARNING = 'ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้';

// Text a user can read without opening a technical box: drop technical boxes, hidden panels and the GIS officer section.
function visibleText() {
  const copy = document.body.cloneNode(true);
  copy.querySelectorAll('details.gis-technical, [hidden]').forEach(node => node.remove());
  copy.querySelectorAll('h2').forEach(h => { if (h.textContent === 'เจ้าหน้าที่ GIS') h.closest('section')?.remove(); });
  return copy.textContent;
}
// Status texts: status pills, the report outcome and prepare status lines, and the set table status cells.
function statusTexts() {
  const nodes = [...document.querySelectorAll('.gis-status')];
  document.querySelectorAll('p').forEach(p => { if (/^(จำแนกผล|สถานะ|ผล|ผลตรวจสอบ):/.test(p.textContent)) nodes.push(p); });
  document.querySelectorAll('[aria-label="สถานะชุดข้อมูล LDD หลายไฟล์"] td:nth-child(2)').forEach(td => nodes.push(td));
  return nodes.map(node => node.textContent);
}
function expectPlainThai(state) {
  const text = visibleText();
  for (const word of FORBIDDEN) expect(text.includes(word), `${state}: "${word}" is visible`).toBe(false);
  for (const status of statusTexts()) expect(status, `${state}: status "${status}"`).not.toMatch(/[฀-๿]\s*\([A-Za-z][^)]*\)/);
}
function show(me = admin) { render(<GisManagement access={{ me, allowed: true, refresh: vi.fn(), loading: false }} userId="user" onBack={vi.fn()} />); }
async function openDataset() {
  fireEvent.click(await screen.findByRole('button', { name: ds.title }));
  const detail = await screen.findByRole('region', { name: 'ชุดข้อมูลที่เลือก' });
  await within(detail).findByText('ฉบับข้อมูล 2 ในหน้านี้');
  await screen.findByRole('region', { name: 'สถานะชุดข้อมูล LDD หลายไฟล์' });
  return detail;
}
async function openJobReport() {
  fireEvent.click(screen.getByRole('tab', { name: 'งานและรายงาน' }));
  fireEvent.click(await screen.findByRole('button', { name: 'ดูงานตรวจสอบ 1' }));
  const detail = await screen.findByRole('region', { name: 'รายละเอียดงานและรายงาน' });
  await within(detail).findAllByText('จำแนกผล: ไม่ผ่าน');
  return detail;
}
beforeEach(() => { vi.clearAllMocks(); gisConfigured.mockReturnValue(true); gisRequest.mockImplementation(respond); });
afterEach(() => { vi.unstubAllEnvs(); });

test('C32-5/6 (c) home, dataset detail, upload form, confirmation, failed report and jobs show no developer words', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  expectPlainThai('home');

  const detail = await openDataset();
  fireEvent.click(within(detail.querySelector(`[data-edition-id="${validated.id}"]`)).getByRole('button', { name: 'เตรียมข้อมูล / ดูตัวอย่าง LDD' }));
  await within(detail).findByText(/ตรวจไฟล์จริงผ่าน พร้อมให้ตรวจทาน/);
  expectPlainThai('dataset detail');

  fireEvent.click(within(detail).getByRole('button', { name: 'อัปโหลด LDD ZIP' }));
  const form = await screen.findByRole('dialog');
  fireEvent.click(within(form).getByLabelText('เป็นส่วนหนึ่งของชุดจังหวัด'));
  await within(form).findByLabelText('ชื่อส่วนของชุด');
  expectPlainThai('upload form');
  fireEvent.click(within(form).getByRole('button', { name: 'ยกเลิก' }));

  fireEvent.click(within(detail).getByRole('button', { name: 'ส่งตรวจสอบ', exact: true }));
  await screen.findByRole('button', { name: 'ยืนยันดำเนินการ' });
  expectPlainThai('confirmation');
  fireEvent.click(screen.getByRole('button', { name: 'ยกเลิก' }));

  await openJobReport();
  expectPlainThai('failed report');
  expectPlainThai('jobs and reports');
});

test('C32-7 (b) the not-yet-activated warning shows once, beside the activation button', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  for (const old of OLD_WARNINGS) expect(document.body.textContent).not.toContain(old);
  await openDataset();
  expect(document.body.textContent.split(WARNING)).toHaveLength(2);
  const warning = screen.getByText(WARNING);
  expect(warning.closest('section')).toContainElement(screen.getByRole('button', { name: 'เปิดใช้ LDD (Local)' }));
  for (const old of OLD_WARNINGS) expect(document.body.textContent).not.toContain(old);
  fireEvent.click(screen.getByRole('button', { name: 'อัปโหลด LDD ZIP' }));
  await screen.findByRole('dialog');
  expect(document.body.textContent.split(WARNING)).toHaveLength(2);
  for (const old of OLD_WARNINGS) expect(document.body.textContent).not.toContain(old);
});

test('C32-8 (e) a failed report still shows every reason outside the technical boxes', async () => {
  show();
  const detail = await openDataset();
  const panel = within(screen.getByRole('region', { name: 'สถานะชุดข้อมูล LDD หลายไฟล์' }));
  const visible = node => expect(node.closest('details.gis-technical')).toBeNull();
  visible(panel.getByText('ชุดยังไม่พร้อม'));
  visible(panel.getByText('มีส่วนที่ล้มเหลวและยังไม่ถูกถอน'));
  visible(panel.getByText('ล้มเหลว'));
  visible(panel.getByText('MISSING_COMPONENT_PRJ'));
  visible(panel.getByText('บล็อกชุด จนกว่าจะถอนไฟล์นี้'));
  visible(panel.getByText('ส่วนที่ถูกถอน: west'));
  expect(panel.getByText(/พื้นที่นอกเขตจังหวัดทั้งชุด: 0\.25%/)).toHaveTextContent('12,345.5 ตร.ม.');
  expect(panel.getByText(/จำนวนส่วนในชุด: 2 ส่วน \(ถอนแล้ว 1 ส่วน\)/)).toBeInTheDocument();
  expect(detail).toBeInTheDocument();

  const report = await openJobReport();
  const r = within(report);
  visible(r.getAllByText('จำแนกผล: ไม่ผ่าน')[0]);
  visible(r.getAllByText('ผล: ไม่ผ่าน')[0]);
  visible(r.getAllByText('รหัสผลตรวจ: ขาดไฟล์ .prj')[0]);
  visible(r.getAllByText('ปัญหา: ขาดไฟล์ .prj (1)')[0]);
  visible(r.getAllByText('ปัญหา: ไฟล์ไม่ตรงกับต้นฉบับที่บันทึกไว้ (1)')[0]);
  visible(r.getAllByText(/แปลงที่ผ่าน 0 · ผ่านพร้อมข้อสังเกต 0 · ต้องตรวจสอบ 0 · ไม่ผ่าน 2/)[0]);
  expect(r.getAllByText(/พื้นที่นอกเขต 12\.5 ตร\.ม\./)[0]).toBeInTheDocument();
  expect(r.getAllByText(/ระบบขาดการติดต่อระหว่างตรวจ กรุณาลองใหม่/).length).toBeGreaterThan(0);
  await act(async () => {});
});

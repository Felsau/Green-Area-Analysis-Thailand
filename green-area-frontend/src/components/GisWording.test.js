import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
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
// The button stays disabled until /provinces resolves; a click before that is lost.
async function openCreateDataset() {
  const button = await screen.findByRole('button', { name: 'สร้างชุดข้อมูล' });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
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
  // C32-5 Local: the word table says "ใช้ทดสอบในเครื่องเท่านั้น" instead of (Local) / Local Sandbox.
  expect(text, `${state}: "(Local)" is visible`).not.toMatch(/\(Local\)/i);
  expect(text, `${state}: "Local Sandbox" is visible`).not.toMatch(/Local\s+Sandbox/i);
  // C32-5 round 6: no "Sandbox" of any kind (e.g. "Sandbox Gate") outside the technical boxes.
  expect(text, `${state}: "Sandbox" is visible`).not.toMatch(/Sandbox/i);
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

// Processing NDVI/LST data: one GEE job and one synthetic job, as /processing-jobs returns them.
const synthReport = { mode: 'offline_synthetic', synthetic: true, valid: true, artifact_sha256: 'd'.repeat(64),
  metadata: { metric: 'ndvi', province: ds.province, start_date: '2026-01-01', end_date: '2026-02-01', scale_m: 30, resolution: 30, units: 'unitless',
    fixture_id: 'synthetic-fixture-1', processing_version: 'synthetic-v1', cloud_mask: 'none', source_collections: ['COPERNICUS/S2_SR_HARMONIZED'] },
  statistics: { valid_pixels: 4, mean: 0.5, min: 0.1, max: 0.9 } };
const geeReport = { mode: 'gee_dashboard', synthetic: false, valid: true, cache: { table: 'ndvi_monthly' },
  metadata: { metric: 'ndvi', province: ds.province, month: 1, data_year: 2026, processing_version: 'gee-v1', cloud_mask: 's2cloudless',
    source_collections: ['COPERNICUS/S2_SR_HARMONIZED'], scale_m: 30, requested_on: '2026-12-01' },
  observation: { from_cache: false, image_count: 3 }, statistics: { mean: 0.41, min: 0.1, max: 0.8 } };
const procBase = { state: 'succeeded', progress: 100, attempt_count: 1, parent_job_id: null, input_revision: 1, input_hash: 'e'.repeat(64) };
const geeJob = { ...procBase, id: 'a1000000-0000-4000-8000-000000000001', mode: 'gee_dashboard', metadata: geeReport.metadata, result: { report: geeReport } };
const synthJob = { ...procBase, id: 'a2000000-0000-4000-8000-000000000002', mode: 'offline_synthetic', metadata: synthReport.metadata, result: { report: synthReport } };
function respondProcessing(path, options) {
  if (path === '/processing-jobs') return Promise.resolve(page([geeJob, synthJob]));
  if (path === `/processing-jobs/${geeJob.id}`) return Promise.resolve(geeJob);
  if (path === `/processing-jobs/${synthJob.id}`) return Promise.resolve(synthJob);
  if (path === `/processing-jobs/${synthJob.id}/attempts`) return Promise.resolve(page([{ id: 'a3000000-0000-4000-8000-000000000003', attempt_no: 1, state: 'succeeded', validation_report: synthReport }]));
  if (path === `/processing-jobs/${synthJob.id}/history`) return Promise.resolve(page([{ id: 'a4000000-0000-4000-8000-000000000004', operation: 'retry_requested', created_at: '2026-12-01T00:00:00Z' }]));
  return respond(path, options);
}

test('C32-5/6 (c) the NDVI/LST processing tab shows no developer words for GEE and synthetic jobs', async () => {
  gisRequest.mockImplementation(respondProcessing);
  show();
  fireEvent.click(await screen.findByRole('tab', { name: 'ประมวลผล NDVI/LST' }));
  await screen.findByRole('button', { name: 'ดูงานประมวลผล 2' });
  expectPlainThai('processing list');
  expect(screen.getByText(/^ข้อมูลจำลอง · NDVI/)).toBeInTheDocument();
  expect(screen.getByText(/^Google Earth Engine · NDVI/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ดูงานประมวลผล 2' }));
  const detail = await screen.findByRole('region', { name: 'รายละเอียดงานประมวลผล' });
  await within(detail).findByText(/retry_requested/);
  expect(within(detail).getAllByText('mean: 0.5')).toHaveLength(2);
  expectPlainThai('synthetic job detail');
  expect(within(detail).getAllByText('ผลประมวลผลจากข้อมูลจำลอง')).toHaveLength(2);
  fireEvent.click(screen.getByRole('button', { name: 'ดูงานประมวลผล 1' }));
  await screen.findByText('ผลประมวลผล Google Earth Engine');
  expectPlainThai('GEE job detail');
});

// GeoTIFF data: an uploaded NDVI edition that has been prepared and verified, as the API returns it.
const geo = { ...ds, id: '10000000-0000-4000-8000-0000000000aa', kind: 'geotiff', purpose: 'ndvi', title: 'ทดสอบ GeoTIFF' };
const geoEdition = { id: '20000000-0000-4000-8000-0000000000bb', dataset_id: geo.id, state: 'draft', input_revision: 1, input_hash: 'f'.repeat(64),
  manifest: { schema_version: 4, profile: 'ndvi_ready' }, upload: { ...upload, crs: 'EPSG:32647', encoding: null } };
const geoMeta = { method_version: 'geotiff-grid-celsius-v1', edition_id: geoEdition.id, province: ds.province, data_year: 2026, month: 0,
  source_profile: 'ndvi_ready', source_units: 'unitless', output_units: 'unitless', resolution: [30, 30], crs: 'EPSG:32647', nodata: -9999,
  kelvin_to_celsius_count: 0, valid_pixel_fraction: 0.75, source_sha256: 'c'.repeat(64) };
const geoPrepared = { status: 'verified_for_local_review', ready_for_review: true, ready_for_publication: false, validation_result_id: 'validation', prepared: true,
  job: { id: 'job', progress: 100 }, attempts: [{}],
  summary: { metadata: geoMeta, statistics: { mean: 0.4, min: 0, max: 0.9, units: 'unitless', valid_pixels: 3, nodata_pixels: 1, total_pixels: 4 }, preview: { png_base64: 'iVBORw0KGgo=' } } };
const geoReport = { provider_build: 'geotiff-local-v1', valid: false, error_code: 'GEOTIFF_BANDS_MISMATCH', province: ds.province, upload_id: upload.upload_id,
  artifact_sha256: 'c'.repeat(64), checks: ['tiff_signature'], warnings: [],
  metadata: { profile: 'ndvi_bands', crs: 'EPSG:32647', bands: ['B4'], resolution: [30, 30], dtype: 'uint16', nodata: 0, units: 'reflectance', output_units: 'unitless', scales: [1], offsets: [0] },
  statistics: { width: 2, height: 2, band_count: 1 } };
const geoJob = { ...job, edition_id: geoEdition.id, result: { report: geoReport } };
const geoMe = { ...admin, geotiff_upload_enabled: true, geotiff_prepare_enabled: true, geotiff_publication_enabled: true };
function respondGeo(path, options = {}) {
  if (options.method) return Promise.resolve({ id: 'new-item' });
  if (path === '/datasets') return Promise.resolve(page([geo]));
  if (path === `/datasets/${geo.id}`) return Promise.resolve(geo);
  if (path === `/datasets/${geo.id}/editions`) return Promise.resolve(page([geoEdition]));
  if (path === `/datasets/${geo.id}/ldd-set-status`) return Promise.reject(new Error('not an LDD dataset'));
  if (path === `/editions/${geoEdition.id}/geotiff-prepared`) return Promise.resolve(geoPrepared);
  if (path === `/editions/${geoEdition.id}/geotiff-publication`) return Promise.resolve({ certificate_id: 'certificate', validation_result_id: 'validation', catalog_prepared: true, identity: {} });
  if (path === `/editions/${geoEdition.id}`) return Promise.resolve(geoEdition);
  if (path === '/jobs') return Promise.resolve(page([geoJob]));
  if (path === `/jobs/${job.id}`) return Promise.resolve(geoJob);
  if (path === `/jobs/${job.id}/attempts`) return Promise.resolve(page([]));
  return respond(path, options);
}

test('C32-5/6 (c) GeoTIFF upload form, prepared preview, publication panel and report show no developer words', async () => {
  gisRequest.mockImplementation(respondGeo);
  show(geoMe);
  fireEvent.click(await screen.findByRole('button', { name: geo.title }));
  const detail = await screen.findByRole('region', { name: 'ชุดข้อมูลที่เลือก' });
  await within(detail).findByText('ฉบับข้อมูล 1 ในหน้านี้');
  const publication = await within(detail).findByRole('region', { name: 'แผงเปิดใช้ GeoTIFF ใช้ทดสอบในเครื่องเท่านั้น' });
  await waitFor(() => expect(within(publication).getByRole('button', { name: 'ถอน GeoTIFF (ไม่แทนที่)' })).toBeInTheDocument());
  await waitFor(() => expect(publication.querySelectorAll('p').length).toBeGreaterThan(1));
  fireEvent.click(within(detail).getByText('เตรียมข้อมูล / ดูตัวอย่าง GeoTIFF'));
  await within(detail).findByRole('img');
  expectPlainThai('GeoTIFF dataset detail');
  expect(within(publication).getByText(/มีใบรับรองผลเตรียมข้อมูล/)).toBeInTheDocument();

  fireEvent.click(within(detail).getByRole('button', { name: 'อัปโหลด GeoTIFF', exact: true }));
  const form = await screen.findByRole('dialog');
  await within(form).findByLabelText('ไฟล์ GeoTIFF');
  expectPlainThai('GeoTIFF upload form');
  expect(within(form).getByLabelText('ชนิดค่าในไฟล์')).toBeInTheDocument();
  fireEvent.click(within(form).getByRole('button', { name: 'ยกเลิก' }));

  fireEvent.click(screen.getByRole('tab', { name: 'งานและรายงาน' }));
  fireEvent.click(await screen.findByRole('button', { name: 'ดูงานตรวจสอบ 1' }));
  await screen.findByText(/^รายงาน GeoTIFF/);
  expectPlainThai('GeoTIFF report');
  expect(screen.getByText('รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น')).toBeInTheDocument();
  expect(screen.getByText('จำนวนหรือชื่อแบนด์ในไฟล์ไม่ตรงกับชนิดค่าในไฟล์ที่เลือก')).toBeInTheDocument();
});

test('C32-7 (b) the not-yet-activated warning shows once, beside the activation button', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  for (const old of OLD_WARNINGS) expect(document.body.textContent).not.toContain(old);
  await openDataset();
  expect(document.body.textContent.split(WARNING)).toHaveLength(2);
  const warning = screen.getByText(WARNING);
  expect(warning.closest('section')).toContainElement(screen.getByRole('button', { name: 'เปิดใช้ LDD (ใช้ทดสอบในเครื่องเท่านั้น)' }));
  expect(warning.closest('section')).toContainElement(screen.getByText('ขั้นที่ 4 · เปิดใช้ฉบับที่ตรวจผ่าน'));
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

// The failed report as the T0 worker wrote it for a ZIP without .prj (c32-after-3): check names, all six counts
// and the base/marker warning codes of gis_worker/ldd_provider.py.
const RAW_STATS = { feature_count: 0, total_area_m2: 0, unknown_area_m2: 0, unknown_code_count: 0, composite_feature_count: 0, geometry_error_count: 0 };
const RAW_CHECKS = ['source_hash_match', 'archive_safety'];
const RAW_WARNINGS = ['BOUNDARY_APPROXIMATE', 'DATA_YEAR_METADATA_DECLARED', 'LDD_POLICY_V2', 'FIELD_PROFILE_LDD_LU_TEXT_V1'];
const rawReport = { ...failedReport, errors: [{ code: 'MISSING_COMPONENT_PRJ', count: 1 }], checks: RAW_CHECKS, statistics: RAW_STATS,
  warnings: RAW_WARNINGS.map(code => ({ code, count: 1 })) };

test('C32-5 (c) a failed report keeps raw key names and warning codes inside the technical box only', async () => {
  gisRequest.mockImplementation((path, options) => path === `/jobs/${job.id}` ? Promise.resolve({ ...job, result: { report: rawReport } })
    : path === `/jobs/${job.id}/attempts` ? Promise.resolve(page([{ ...attempt, validation_report: rawReport }])) : respond(path, options));
  show();
  await screen.findByRole('button', { name: ds.title });
  const detail = await openJobReport();
  const reports = [...detail.querySelectorAll('.gis-report')];
  expect(reports.length).toBeGreaterThan(0);
  const raw = [...Object.keys(RAW_STATS), ...RAW_CHECKS, ...RAW_WARNINGS];
  for (const report of reports) {
    const outside = report.cloneNode(true);
    outside.querySelectorAll('details.gis-technical').forEach(node => node.remove());
    for (const word of raw) expect(outside.textContent, `"${word}" is outside the technical box`).not.toContain(word);
    const box = report.querySelector('details.gis-technical');
    expect(box).not.toBeNull();
    for (const [key, value] of Object.entries(RAW_STATS)) expect(box.textContent).toContain(`${key}: ${value}`);
    for (const word of [...RAW_CHECKS, ...RAW_WARNINGS]) expect(box.textContent).toContain(word);
    // C32-8: the reason and the parcel count line stay outside the box.
    expect(outside.textContent).toContain('รหัสผลตรวจ: ขาดไฟล์ .prj');
    expect(outside.textContent).toContain('ปัญหา: ขาดไฟล์ .prj (1)');
    expect(outside.textContent).toMatch(/แปลงที่ผ่าน 0 · ผ่านพร้อมข้อสังเกต 0 · ต้องตรวจสอบ 0 · ไม่ผ่าน 2/);
    expect(outside.textContent).toContain('ไฟล์ตรงกับต้นฉบับที่บันทึกไว้ตอนอัปโหลด');
    expect(outside.textContent).toContain('ข้อสังเกต: ปีข้อมูลมาจากที่ระบุไว้ในชุดข้อมูล ระบบไม่ได้อ่านหรือตรวจปีจากไฟล์');
  }
});

const STEPS = ['เลือกจังหวัดและปีของข้อมูล', 'อัปโหลดไฟล์ เดี่ยวหรือเป็นส่วนของชุด', 'ดูรายงานผลตรวจ', 'เปิดใช้ฉบับที่ตรวจผ่าน'];
const before = (a, b) => expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

test('C32-3 the page shows the four numbered steps in order, and each step labels its part of the page', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  const guide = within(screen.getByRole('tabpanel', { name: 'ชุดข้อมูล' })).getByRole('list', { name: 'ขั้นตอนจัดการชุดข้อมูล' });
  expect(within(guide).getAllByRole('listitem').map(li => li.textContent)).toEqual(STEPS.map((name, i) => `ขั้นที่ ${i + 1} ${name}`));

  await openDataset();
  const panel = within(screen.getByRole('tabpanel', { name: 'ชุดข้อมูล' }));
  const labels = STEPS.slice(0, 3).map((name, i) => panel.getByText(`ขั้นที่ ${i + 1} · ${name}`));
  labels.push(await panel.findByText(`ขั้นที่ 4 · ${STEPS[3]}`));
  before(guide, labels[0]);
  for (let i = 1; i < labels.length; i += 1) before(labels[i - 1], labels[i]);
  expect(within(screen.getByRole('region', { name: 'ชุดข้อมูลที่เลือก' })).getByRole('button', { name: 'อัปโหลด LDD ZIP' })).toBeInTheDocument();
  before(labels[1], screen.getByRole('button', { name: 'อัปโหลด LDD ZIP' }));
  before(screen.getByRole('button', { name: 'อัปโหลด LDD ZIP' }), labels[2]);
  expect(labels[3].closest('section')).toContainElement(screen.getByRole('button', { name: 'เปิดใช้ LDD (ใช้ทดสอบในเครื่องเท่านั้น)' }));

  fireEvent.click(screen.getByRole('tab', { name: 'งานและรายงาน' }));
  expect(within(screen.getByRole('tabpanel', { name: 'งานและรายงาน' })).getByText(`ขั้นที่ 3 · ${STEPS[2]}`)).toBeInTheDocument();
  // GIS officer and NDVI/LST processing stay separate tabs after the dataset and report steps.
  expect(screen.getAllByRole('tab').map(t => t.textContent)).toEqual(['ชุดข้อมูล', 'งานและรายงาน', 'ประมวลผล NDVI/LST', 'เจ้าหน้าที่ GIS']);
});

test('C32-3 (d) the create-dataset form hides the month for the yearly LDD profile and keeps it for GeoTIFF', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  await openCreateDataset();
  const form = await screen.findByRole('dialog');
  const profile = within(form).getByLabelText('ประเภทข้อมูล');
  expect(profile).toHaveValue('ldd_shapefile:landuse');
  expect(within(form).queryByLabelText(/เดือน/)).toBeNull();
  for (const value of ['geotiff:ndvi', 'geotiff:lst']) {
    fireEvent.change(profile, { target: { value } });
    expect(within(form).getByLabelText('เดือน GeoTIFF (0 = รายปี)')).toHaveValue(0);
  }
  fireEvent.change(within(form).getByLabelText('เดือน GeoTIFF (0 = รายปี)'), { target: { value: '3' } });
  fireEvent.change(within(form).getByLabelText('ชื่อชุดข้อมูล'), { target: { value: 'ชุด GeoTIFF' } });
  fireEvent.change(within(form).getByLabelText('จังหวัด'), { target: { value: ds.province } });
  fireEvent.click(within(form).getByText('ตรวจทานคำสั่ง'));
  fireEvent.click(await screen.findByRole('button', { name: 'ยืนยันดำเนินการ' }));
  await waitFor(() => expect(gisRequest).toHaveBeenCalledWith('/datasets', expect.objectContaining({ method: 'POST',
    body: expect.objectContaining({ kind: 'geotiff', purpose: 'lst', month: 3 }) })));

  await openCreateDataset();
  const again = await screen.findByRole('dialog');
  fireEvent.change(within(again).getByLabelText('ประเภทข้อมูล'), { target: { value: 'geotiff:ndvi' } });
  expect(within(again).getByLabelText('เดือน GeoTIFF (0 = รายปี)')).toBeInTheDocument();
  fireEvent.change(within(again).getByLabelText('ประเภทข้อมูล'), { target: { value: 'ldd_shapefile:landuse' } });
  expect(within(again).queryByLabelText(/เดือน/)).toBeNull();
  fireEvent.change(within(again).getByLabelText('ชื่อชุดข้อมูล'), { target: { value: 'ชุด LDD' } });
  fireEvent.change(within(again).getByLabelText('จังหวัด'), { target: { value: ds.province } });
  fireEvent.click(within(again).getByText('ตรวจทานคำสั่ง'));
  fireEvent.click(await screen.findByRole('button', { name: 'ยืนยันดำเนินการ' }));
  await waitFor(() => expect(gisRequest).toHaveBeenCalledWith('/datasets', expect.objectContaining({ method: 'POST',
    body: expect.objectContaining({ kind: 'ldd_shapefile', purpose: 'landuse', month: 0 }) })));
});

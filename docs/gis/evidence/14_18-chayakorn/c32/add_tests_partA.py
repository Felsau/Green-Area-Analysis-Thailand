import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
new_tests = r'''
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
  expect(screen.getByText(/^ข้อมูลจำลอง · NDVI/)).toBeInTheDocument();
  expect(screen.getByText(/^Google Earth Engine · NDVI/)).toBeInTheDocument();
  expectPlainThai('processing list');
  fireEvent.click(screen.getByRole('button', { name: 'ดูงานประมวลผล 2' }));
  const detail = await screen.findByRole('region', { name: 'รายละเอียดงานประมวลผล' });
  expect((await within(detail).findAllByText('ผลประมวลผลจากข้อมูลจำลอง')).length).toBe(2);
  await within(detail).findByText(/retry_requested/);
  expectPlainThai('synthetic job detail');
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
  await within(detail).findByRole('region', { name: 'เปิดใช้ GeoTIFF ใน Local Dashboard' });
  await within(detail).findByText(/มีใบรับรองผลเตรียมข้อมูล/);
  fireEvent.click(within(detail).getByText('เตรียมข้อมูล / ดูตัวอย่าง GeoTIFF'));
  await within(detail).findByRole('img');
  expectPlainThai('GeoTIFF dataset detail');

  fireEvent.click(within(detail).getByRole('button', { name: 'อัปโหลด GeoTIFF', exact: true }));
  const form = await screen.findByRole('dialog');
  await within(form).findByLabelText('ชนิดค่าในไฟล์');
  expectPlainThai('GeoTIFF upload form');
  fireEvent.click(within(form).getByRole('button', { name: 'ยกเลิก' }));

  fireEvent.click(screen.getByRole('tab', { name: 'งานและรายงาน' }));
  fireEvent.click(await screen.findByRole('button', { name: 'ดูงานตรวจสอบ 1' }));
  await screen.findByText('รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น');
  expect(screen.getByText('จำนวนหรือชื่อแบนด์ในไฟล์ไม่ตรงกับชนิดค่าในไฟล์ที่เลือก')).toBeInTheDocument();
  expectPlainThai('GeoTIFF report');
});

test('C32-7 (b) the not-yet-activated warning shows once, beside the activation button'''
edit(D + 'GisWording.test.js', [("\ntest('C32-7 (b) the not-yet-activated warning shows once, beside the activation button", new_tests)])
print('ok')

"""Round 6 test edits. CRLF-aware, each old text must occur once."""
import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit

ROOT = r'<green-area-c17>\green-area-frontend\src\components'

# Leader's test: same assertion, the new Thai wording for the closed activation setting.
edit(ROOT + r'\GisManagement.test.js', [
    ("expect(screen.getByText(/Sandbox Gate/)).toBeInTheDocument();",
     "expect(screen.getByText(/ถูกปิดไว้ในการตั้งค่าของเครื่องทดสอบ/)).toBeInTheDocument();"),
])

W = ROOT + r'\GisWording.test.js'
edit(W, [
    ("  expect(text, `${state}: \"Local Sandbox\" is visible`).not.toMatch(/Local\\s+Sandbox/i);\n",
     "  expect(text, `${state}: \"Local Sandbox\" is visible`).not.toMatch(/Local\\s+Sandbox/i);\n"
     "  // C32-5 round 6: no \"Sandbox\" of any kind (e.g. \"Sandbox Gate\") outside the technical boxes.\n"
     "  expect(text, `${state}: \"Sandbox\" is visible`).not.toMatch(/Sandbox/i);\n"),
    ("const STEPS = ['เลือกจังหวัดและปีของข้อมูล',",
     """// The failed report as the T0 worker wrote it for a ZIP without .prj (c32-after-3): check names, all six counts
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

const STEPS = ['เลือกจังหวัดและปีของข้อมูล',"""),
])
print('ok')

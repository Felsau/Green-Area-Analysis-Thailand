"""Round 6 part A edits (C32 item 5/8 follow-up). CRLF-aware, each old text must occur once."""
import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit

ROOT = r'<green-area-c17>\green-area-frontend\src'
GM = ROOT + r'\components\GisManagement.js'

HELP = ("    <p>ไฟล์ ZIP ต้องมี .shp .shx .dbf .prj ของชั้นการใช้ที่ดิน (ไฟล์ชื่อ LU_…) ระบบรับรูปแบบตารางของกรมพัฒนาที่ดินปี 2566–2568 ซึ่งมีรหัส LU_CODE ประเภทหลัก (LUL1_CODE หรือ LU_ID_L1) และพื้นที่ (Shape_Area หรือ AREA_SQM) ไม่ต้องแก้ชื่อคอลัมน์เอง ระบบอ่าน CRS จากไฟล์ .prj และอ่าน Encoding ภาษาไทยให้เองโดยอัตโนมัติ (จังหวัดส่วนใหญ่เป็น UTM 47N ที่เหลือเป็น 48N) เจ้าหน้าที่ต้องเปิดส่วนกำหนดเองก็ต่อเมื่อระบบแจ้งว่าอ่านไม่ได้ ถ้าเลือกเองแล้วไม่ตรงกับไฟล์ ระบบจะแจ้งกลับ ปีข้อมูลอ้างอิงจากชุดข้อมูล ไม่ได้เดาจากชื่อไฟล์</p>\n")
DETAILS_OPEN = "    <details><summary>กำหนด CRS และ Encoding เอง (เฉพาะเมื่อระบบอ่านไฟล์ไม่ได้)</summary>\n"
DETAILS_TAIL = ("      <Field label=\"Encoding ภาษาไทย\"><select name=\"encoding\"><option value=\"auto\">อ่านอัตโนมัติ (จาก .cpg หรือเดาจากตารางถ้าไม่มี .cpg)</option><option value=\"utf-8\">UTF-8</option><option value=\"cp874\">Windows-874</option><option value=\"tis-620\">TIS-620</option></select></Field>\n"
                "    </details>\n")

OLD_REPORT = """    {report.error_code && <p>รหัสผลตรวจ: {errors[report.error_code] || String(report.error_code).slice(0, 60)}</p>}
    <ul>{(Array.isArray(report.checks) ? report.checks : []).slice(0, 12).filter(x => typeof x === 'string').map(x => <li key={x}>{x.slice(0, 60)}</li>)}</ul>
    {(Array.isArray(report.errors) ? report.errors : []).slice(0, 20).map((e, i) => <p key={i}>ปัญหา: {errors[e.code] || String(e.code || '').slice(0, 60)} ({Number(e.count) || 0})</p>)}
    {report.upload_id && <p>จังหวัด: {String(report.province || '').slice(0, 120)} · ปี {report.data_year} · {String(report.crs || '').slice(0, 20)} · Encoding {String(report.encoding || '').slice(0, 20)}</p>}
    <details className="gis-technical"><summary>รายละเอียดทางเทคนิค</summary><p>{report.upload_id ? `รหัสไฟล์อัปโหลด: ${String(report.upload_id).slice(0, 36)}` : `ชุดข้อมูลทดสอบ: ${String(report.fixture_id || '—').slice(0, 60)}`}</p></details>
    {stats.filter(key => typeof report.statistics?.[key] === 'number').map(key => <p key={key}>{key}: {report.statistics[key]}</p>)}
    {(Array.isArray(report.warnings) ? report.warnings : []).slice(0, 16).map((w, i) => <p key={i}>ข้อสังเกต: {notes[w.code] || String(w.code || '').slice(0, 60)} ({Number(w.count) || 0})</p>)}
"""
NEW_REPORT = """    {report.error_code && <p>รหัสผลตรวจ: {errors[report.error_code] || String(report.error_code).slice(0, 60)}</p>}
    {checkList.length > 0 && <><p>ขั้นตรวจที่ผ่าน</p>
      <ul>{checkList.filter(x => checkText[x]).map(x => <li key={x}>{checkText[x]}</li>)}
        {checkList.some(x => !checkText[x]) && <li>การตรวจอื่นอีก {checkList.filter(x => !checkText[x]).length} รายการ (ดูชื่อในรายละเอียดทางเทคนิค)</li>}</ul></>}
    {(Array.isArray(report.errors) ? report.errors : []).slice(0, 20).map((e, i) => <p key={i}>ปัญหา: {errors[e.code] || String(e.code || '').slice(0, 60)} ({Number(e.count) || 0})</p>)}
    {report.upload_id && <p>จังหวัด: {String(report.province || '').slice(0, 120)} · ปี {report.data_year} · {String(report.crs || '').slice(0, 20)} · Encoding {String(report.encoding || '').slice(0, 20)}</p>}
    {warningList.map((w, i) => <p key={i}>ข้อสังเกต: {notes[w.code] ? `${notes[w.code]} (${Number(w.count) || 0})` : markerText(w.code)}</p>)}
    <details className="gis-technical"><summary>รายละเอียดทางเทคนิค</summary><p>{report.upload_id ? `รหัสไฟล์อัปโหลด: ${String(report.upload_id).slice(0, 36)}` : `ชุดข้อมูลทดสอบ: ${String(report.fixture_id || '—').slice(0, 60)}`}</p>
      {checkList.length > 0 && <p>ขั้นตรวจที่ผ่าน (รหัส): {checkList.join(', ')}</p>}
      {stats.filter(key => typeof report.statistics?.[key] === 'number').map(key => <p key={key}>{key}: {report.statistics[key]}</p>)}
      {warningList.map((w, i) => <p key={i}>รหัสข้อสังเกต: {String(w.code || '').slice(0, 60)} ({Number(w.count) || 0})</p>)}
    </details>
"""

OLD_RETURN = "  return <div className=\"gis-report\"><h4>รายงานการตรวจ</h4>\n"
NEW_RETURN = """  // C32-5: check names and report marker codes are written by gis_worker/ldd_provider.py (assess, CHECKS and the
  // base/markers list); each Thai line says what that code means there. Raw codes stay in the technical box.
  const checkText = { source_hash_match: 'ไฟล์ตรงกับต้นฉบับที่บันทึกไว้ตอนอัปโหลด',
    archive_safety: 'ZIP ผ่านการตรวจความปลอดภัย (ขนาด จำนวนไฟล์ ชื่อไฟล์ ชนิดไฟล์ การเข้ารหัส และอัตราการบีบอัด)',
    components: 'มีไฟล์ .shp .shx .dbf .prj ครบ และจำนวนแปลงในไฟล์ .shp .shx .dbf ตรงกัน',
    encoding: 'อ่านตัวอักษรในตารางได้ครบตาม Encoding', crs: 'ระบบพิกัดในไฟล์ .prj ตรงกับที่ระบุ',
    dataset_association: 'พบเส้นเขตของจังหวัดที่ชุดข้อมูลระบุ และตารางรหัสการใช้ที่ดินที่ใช้ตรวจถูกต้อง',
    attributes: 'คอลัมน์ตรงกับรูปแบบตารางของไฟล์ที่อนุมัติ', geometry: 'ไม่พบรูปแปลงที่ผิดพลาด',
    province_bounds: 'แปลงอยู่ในเขตจังหวัดตามเกณฑ์', ldd_codes: 'ไม่พบรหัสการใช้ที่ดินที่ระบบไม่รู้จัก' };
  const markers = { BOUNDARY_APPROXIMATE: 'ตรวจเขตจังหวัดด้วยเส้นเขตโดยประมาณ ไม่ใช่เส้นเขตจากผู้ผลิตข้อมูล',
    BOUNDARY_FROM_DATA_PRODUCER: 'ตรวจเขตจังหวัดด้วยเส้นเขตที่มากับข้อมูลของผู้ผลิตข้อมูล ซึ่งไม่ใช่แหล่งอิสระ',
    DATA_YEAR_METADATA_DECLARED: 'ปีข้อมูลมาจากที่ระบุไว้ในชุดข้อมูล ระบบไม่ได้อ่านหรือตรวจปีจากไฟล์',
    LDD_POLICY_V2: 'ตรวจด้วยเกณฑ์ตรวจไฟล์ LDD รุ่นที่ 2' };
  const markerText = code => markers[code] || (String(code || '').startsWith('FIELD_PROFILE_')
    ? 'จับคู่คอลัมน์ได้ตรงกับรูปแบบตารางของไฟล์ที่อนุมัติ' : 'ข้อสังเกตอื่น (ดูรหัสในรายละเอียดทางเทคนิค)');
  const checkList = (Array.isArray(report.checks) ? report.checks : []).slice(0, 12).filter(x => typeof x === 'string').map(x => x.slice(0, 60));
  const warningList = (Array.isArray(report.warnings) ? report.warnings : []).slice(0, 16);
  return <div className="gis-report"><h4>รายงานการตรวจ</h4>
"""

OLD_GATE = "การเปิดใช้ / ถอน / ย้อนกลับฉบับถูกปิดไว้ใน Sandbox Gate จึงยังไม่มีคำสั่งเหล่านี้ให้ใช้งาน"
NEW_GATE = "การเปิดใช้ / ถอน / ย้อนกลับฉบับถูกปิดไว้ในการตั้งค่าของเครื่องทดสอบ จึงยังไม่มีคำสั่งเหล่านี้ให้ใช้งาน"

edit(GM, [
    (DETAILS_OPEN, HELP + DETAILS_OPEN),
    (DETAILS_TAIL + HELP, DETAILS_TAIL),
    (OLD_RETURN, NEW_RETURN),
    (OLD_REPORT, NEW_REPORT),
    (OLD_GATE, NEW_GATE),
    ("title: 'เปิดใช้ฉบับใน Sandbox',", "title: 'เปิดใช้ฉบับ (ใช้ทดสอบในเครื่องเท่านั้น)',"),
    ("title: 'ถอนฉบับใน Sandbox',", "title: 'ถอนฉบับ (ใช้ทดสอบในเครื่องเท่านั้น)',"),
])

CSS = ROOT + r'\styles\gis.css'
edit(CSS, [
    (".gis-report { border-left:2px solid var(--rule); padding:4px 16px; margin:12px 0; font-size:var(--t-sm); }",
     ".gis-report { border-left:2px solid var(--rule); padding:4px 16px; margin:12px 0; font-size:var(--t-sm); }"
     ".gis-report ul { margin:4px 0 8px; padding-left:20px; }"),
])
print('ok')

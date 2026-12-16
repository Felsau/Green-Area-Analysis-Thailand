import sys, io; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
T = 'ใช้ทดสอบในเครื่องเท่านั้น'
edit(D + 'LddPublicationActions.js', [
('<section aria-label="เปิดใช้ LDD ใน Local Dashboard" className="gis-banner">', f'<section aria-label="แผงเปิดใช้ LDD {T}" className="gis-banner">'),
(">เปิดใช้ LDD (Local)</button>", f">เปิดใช้ LDD ({T})</button>"),
])
edit(D + 'GeoTiffPublicationActions.js', [
('aria-label="เปิดใช้ GeoTIFF ใน Local Dashboard">', f'aria-label="แผงเปิดใช้ GeoTIFF {T}">'),
(">เปิดใช้ GeoTIFF (Local)</button>", f">เปิดใช้ GeoTIFF ({T})</button>"),
])
edit(D + 'GisManagement.js', [
("การเปิดใช้ / ถอน / ย้อนกลับฉบับยังปิดอยู่ใน Local Sandbox ข้อมูลอัปโหลดจะไม่แทนที่ข้อมูลวิเคราะห์เดิม", f"การเปิดใช้ / ถอน / ย้อนกลับฉบับยังปิดอยู่ หน้านี้{T} ข้อมูลอัปโหลดจะไม่แทนที่ข้อมูลวิเคราะห์เดิม"),
("<p>ดำเนินการกับข้อมูลใน Local Sandbox เท่านั้น ระบบหลังบ้านจะตรวจสิทธิ์และสถานะล่าสุดอีกครั้ง</p>", f"<p>คำสั่งนี้{T} ระบบหลังบ้านจะตรวจสิทธิ์และสถานะล่าสุดอีกครั้ง</p>"),
('<span className="gis-kicker">GREENLENS / LOCAL SANDBOX</span>', f'<span className="gis-kicker">GREENLENS / {T}</span>'),
("<aside className=\"gis-banner\"><strong>Local Sandbox</strong>", f"<aside className=\"gis-banner\"><strong>{T}</strong>"),
("'ไฟล์ที่อัปโหลดใช้เฉพาะ Local Sandbox ไม่เปลี่ยนแหล่งข้อมูลระบบเดิม และไม่เชื่อม GEE'", "'ไฟล์ที่อัปโหลดใช้เฉพาะการทดสอบในเครื่อง ไม่เปลี่ยนแหล่งข้อมูลระบบเดิม และไม่เชื่อม GEE'"),
("หรือการตั้งค่าไม่ใช่ Local Target ที่อนุญาต</p>", "หรือการตั้งค่าไม่ใช่เครื่องทดสอบที่อนุญาต</p>"),
])
# tests: new names, same strength
for f, pairs in {
  'GisWording.test.js': [("name: 'เปิดใช้ GeoTIFF ใน Local Dashboard'", f"name: 'แผงเปิดใช้ GeoTIFF {T}'")],
  'GeoTiffPublicationActions.test.js': [("{name:'เปิดใช้ GeoTIFF (Local)'}", "{name:'เปิดใช้ GeoTIFF (ใช้ทดสอบในเครื่องเท่านั้น)'}")],
  'PublishedLddSummary.test.js': [("getByText('เปิดใช้ LDD (Local)')", f"getByText('เปิดใช้ LDD ({T})')")],
}.items():
  edit(D + f, pairs)
for f, n in (('GisWording.test.js', 2), ('LddPublicationActions.test.js', 2)):
  p = D + f; raw = io.open(p, 'rb').read(); old = "name: 'เปิดใช้ LDD (Local)'".encode(); assert raw.count(old) == n, (f, raw.count(old))
  io.open(p, 'wb').write(raw.replace(old, f"name: 'เปิดใช้ LDD ({T})'".encode()))
# (c): forbid "(Local)" and "Local Sandbox" outside technical boxes
edit(D + 'GisWording.test.js', [
("  for (const word of FORBIDDEN) expect(text.includes(word), `${state}: \"${word}\" is visible`).toBe(false);",
 "  for (const word of FORBIDDEN) expect(text.includes(word), `${state}: \"${word}\" is visible`).toBe(false);\n  // C32-5 Local: the word table says \"ใช้ทดสอบในเครื่องเท่านั้น\" instead of (Local) / Local Sandbox.\n  expect(text, `${state}: \"(Local)\" is visible`).not.toMatch(/\\(Local\\)/i);\n  expect(text, `${state}: \"Local Sandbox\" is visible`).not.toMatch(/Local\\s+Sandbox/i);"),
])
print('ok')

import sys; sys.path.insert(0, '.')
from edit_helper import edit
G = '<green-area-c17>/green-area-frontend/src/components/GisManagement.js'
LOST = 'ระบบขาดการติดต่อระหว่างตรวจ กรุณาลองใหม่'
TECH = 'รายละเอียดทางเทคนิค'
edit(G, [
# item 5: Lease/Worker never shown
("failed: 'ไม่สำเร็จ', expired: 'Lease หมดอายุ',", f"failed: 'ไม่สำเร็จ', expired: '{LOST}',"),
("lease_expired: 'Worker ขาดการติดต่อ',", f"lease_expired: '{LOST}',"),
# upload form
("ไฟล์ต้นฉบับแก้ไขหรือเขียนทับไม่ได้ ไม่เปิดใช้อัตโนมัติ</p>", "ไฟล์ต้นฉบับแก้ไขหรือเขียนทับไม่ได้</p>"),
('<Field label="ชื่อส่วน (set_part)" name="set_part"', '<Field label="ชื่อส่วนของชุด" name="set_part"'),
("throw new Error('กรุณาระบุชื่อส่วน (set_part) ด้วย", "throw new Error('กรุณาระบุชื่อส่วนของชุดด้วย"),
("throw new Error('กรุณาระบุ UUID ของผู้ใช้ Local ที่มีอยู่แล้ว')", "throw new Error('กรุณาระบุ UUID ของบัญชีในระบบที่มีอยู่แล้ว')"),
# GeoTIFF wording (items 5, 6, 7)
("<p>Local/Test เท่านั้น ผลตรวจผ่านยังไม่ใช่ผลวิเคราะห์หรือการเปิดใช้งาน ไม่มีการ Publish หรือเปลี่ยน Cache</p>",
 "<p>ใช้ทดสอบในเครื่องเท่านั้น ผลตรวจผ่านยังไม่ใช่ผลวิเคราะห์</p>"),
('<Field label="UUID ผู้ใช้ Local" name="user_id"', '<Field label="UUID ผู้ใช้ในระบบ" name="user_id"'),
# audit details: Field Profile
("· Field Profile: {String(audit.field_profile", "· รูปแบบตารางของไฟล์: {String(audit.field_profile"),
# report messages
("SOURCE_HASH_MISMATCH: 'SHA256 ของไฟล์ไม่ตรงกับต้นฉบับ', LDD_SHA256_MISMATCH: 'SHA256 ของไฟล์ไม่ตรงกับต้นฉบับ',",
 "SOURCE_HASH_MISMATCH: 'ไฟล์ไม่ตรงกับต้นฉบับที่บันทึกไว้', LDD_SHA256_MISMATCH: 'ไฟล์ไม่ตรงกับต้นฉบับที่บันทึกไว้',"),
("ATTRIBUTES_MISSING: 'ขาด Attributes ที่จำเป็นตาม Field Profile ที่อนุมัติ',", "ATTRIBUTES_MISSING: 'ขาดคอลัมน์ที่จำเป็นตามรูปแบบตารางของไฟล์ที่อนุมัติ',"),
("FIELD_NAME_AMBIGUOUS: 'มีชื่อ Field ซ้ำกันเมื่อไม่สนตัวพิมพ์ ระบบไม่เลือกให้เอง',", "FIELD_NAME_AMBIGUOUS: 'มีชื่อคอลัมน์ซ้ำกันเมื่อไม่สนตัวพิมพ์ ระบบไม่เลือกให้เอง',"),
("FIELD_MAPPING_AMBIGUOUS: 'ไฟล์ตรงกับ Field Profile มากกว่าหนึ่งแบบ ระบบไม่เลือกให้เอง',", "FIELD_MAPPING_AMBIGUOUS: 'ไฟล์ตรงกับรูปแบบตารางของไฟล์มากกว่าหนึ่งแบบ ระบบไม่เลือกให้เอง',"),
# item 6: no English in brackets after a status
("""    : errorCodes.some(c => !reviewCodes.includes(c)) ? 'ไม่ผ่าน (Rejected)'
    : errorCodes.length ? 'ต้องตรวจสอบก่อนใช้ (Review Required)'
    : (Array.isArray(report.warnings) ? report.warnings : []).some(w => notes[w?.code]) ? 'ผ่านพร้อมข้อสังเกต (Accepted with Warnings)'
    : 'ผ่าน (Accepted)';""",
 """    : errorCodes.some(c => !reviewCodes.includes(c)) ? 'ไม่ผ่าน'
    : errorCodes.length ? 'ต้องตรวจสอบก่อนใช้'
    : (Array.isArray(report.warnings) ? report.warnings : []).some(w => notes[w?.code]) ? 'ผ่านพร้อมข้อสังเกต'
    : 'ผ่าน';"""),
# report ids into the technical box; reasons stay visible
("""    <p>ผล: {report.valid === true ? 'ผ่าน' : report.valid === false ? 'ไม่ผ่าน' : 'ยังไม่ระบุ'} · {report.upload_id ? `ไฟล์อัปโหลด: ${String(report.upload_id).slice(0, 36)}` : `Fixture: ${String(report.fixture_id || '—').slice(0, 60)}`}</p>""",
 f"""    <p>ผล: {{report.valid === true ? 'ผ่าน' : report.valid === false ? 'ไม่ผ่าน' : 'ยังไม่ระบุ'}}</p>"""),
("""    {report.upload_id && <p>จังหวัด: {String(report.province || '').slice(0, 120)} · ปี {report.data_year} · {String(report.crs || '').slice(0, 20)} · Encoding {String(report.encoding || '').slice(0, 20)}</p>}""",
 f"""    {{report.upload_id && <p>จังหวัด: {{String(report.province || '').slice(0, 120)}} · ปี {{report.data_year}} · {{String(report.crs || '').slice(0, 20)}} · Encoding {{String(report.encoding || '').slice(0, 20)}}</p>}}
    <details className="gis-technical"><summary>{TECH}</summary><p>{{report.upload_id ? `รหัสไฟล์อัปโหลด: ${{String(report.upload_id).slice(0, 36)}}` : `ชุดข้อมูลทดสอบ: ${{String(report.fixture_id || '—').slice(0, 60)}}`}}</p></details>"""),
# GeoTIFF report
("<h4>รายงาน GeoTIFF — Local/Test</h4>", "<h4>รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น</h4>"),
("<p>ผล Validation: {report.valid ? 'ผ่าน' : 'ไม่ผ่าน'} · ไม่เปิดใช้ ไม่ Publish และไม่เปลี่ยน Cache</p>", "<p>ผลตรวจสอบ: {report.valid ? 'ผ่าน' : 'ไม่ผ่าน'}</p>"),
(f'<details><summary>ต้นฉบับและผลตรวจ</summary><p>SHA256: {{report.artifact_sha256}}</p>', f'<details className="gis-technical"><summary>{TECH}</summary><p>SHA256: {{report.artifact_sha256}}</p>'),
# job detail
("<details className=\"gis-technical\"><summary>ข้อมูลทางเทคนิคของงานและฉบับ</summary><p>Job ID: {id}</p><p>Edition ID: {job.edition_id}</p><p>Revision: {job.input_revision}</p></details>",
 f"<details className=\"gis-technical\"><summary>{TECH}</summary><p>รหัสงาน: {{id}}</p><p>รหัสฉบับ: {{job.edition_id}}</p><p>ครั้งที่แก้ไข: {{job.input_revision}}</p></details>"),
("empty=\"ยังไม่มีรอบการตรวจสอบ งานที่รออยู่จะเริ่มเมื่อ Worker พร้อม\"", "empty=\"ยังไม่มีรอบการตรวจสอบ งานที่รออยู่จะเริ่มเมื่อระบบพร้อมตรวจสอบ\""),
# edition history
("<details className=\"gis-technical\"><summary>รหัสฉบับข้อมูล</summary>{id}</details>", f"<details className=\"gis-technical\"><summary>{TECH}</summary>รหัสฉบับ: {{id}}</details>"),
# dataset detail
("<p role=\"status\">กำลังโหลด Dataset…</p>", "<p role=\"status\">กำลังโหลดชุดข้อมูล…</p>"),
("<p className=\"gis-help\">เริ่มจากอัปโหลดไฟล์เป็นฉบับใหม่ แล้วส่งตรวจสอบแต่ละฉบับ ผลตรวจผ่านยังไม่เท่ากับการเปิดใช้งาน</p>",
 "<p className=\"gis-help\">เริ่มจากอัปโหลดไฟล์เป็นฉบับใหม่ แล้วส่งตรวจสอบแต่ละฉบับ</p>"),
("title: 'อัปโหลด GeoTIFF เป็นฉบับใหม่ — Local/Test'", "title: 'อัปโหลด GeoTIFF เป็นฉบับใหม่ — ใช้ทดสอบในเครื่องเท่านั้น'"),
("title: 'แก้ชื่อ Dataset'", "title: 'แก้ชื่อชุดข้อมูล'"),
("<details className=\"gis-technical\"><summary>ตัวเลือกเพิ่มเติมและข้อมูลทางเทคนิค</summary><p>Dataset ID: {dataset.id}</p><p>Revision: {dataset.revision}</p><p>ฉบับที่ใช้งาน: {dataset.active_edition_id || 'ยังไม่มี'}</p>",
 f"<details className=\"gis-technical\"><summary>{TECH}</summary><p>รหัสชุดข้อมูล: {{dataset.id}}</p><p>ครั้งที่แก้ไข: {{dataset.revision}}</p><p>ฉบับที่ใช้งานอยู่: {{dataset.active_edition_id || 'ยังไม่มี'}}</p>"),
("<p className=\"gis-next-step\">{e.state === 'validated' ? 'ตรวจผ่านแล้ว — ดูรายงานก่อนดำเนินการต่อ ฉบับนี้ไม่ได้เปิดใช้อัตโนมัติ'",
 "<p className=\"gis-next-step\">{e.state === 'validated' ? 'ตรวจผ่านแล้ว — ดูรายงานก่อนดำเนินการต่อ'"),
("<details className=\"gis-technical\"><summary>ข้อมูลทางเทคนิคของฉบับ</summary><p>Edition ID: {e.id}</p><p>Revision: {e.input_revision} · Metadata V{e.manifest?.schema_version}</p><p>Fixture: {e.manifest?.fixture_id || '—'}</p></details>",
 f"<details className=\"gis-technical\"><summary>{TECH}</summary><p>รหัสฉบับ: {{e.id}}</p><p>ครั้งที่แก้ไข: {{e.input_revision}} · Metadata V{{e.manifest?.schema_version}}</p><p>Fixture: {{e.manifest?.fixture_id || '—'}}</p></details>"),
("{e.manifest?.schema_version === 4 && <p>GeoTIFF Local/Test — ผลตรวจผ่านไม่ได้เปิดใช้งานหรือแทนที่ Cache</p>}",
 "{e.manifest?.schema_version === 4 && <p>GeoTIFF ใช้ทดสอบในเครื่องเท่านั้น</p>}"),
("{e.upload && <details><summary>ข้อมูลไฟล์ต้นฉบับ</summary><p>File ID: {e.upload.upload_id}</p><p>SHA256: {e.upload.sha256}</p>",
 f"{{e.upload && <details className=\"gis-technical\"><summary>{TECH}ของไฟล์ต้นฉบับ</summary><p>รหัสไฟล์: {{e.upload.upload_id}}</p><p>SHA256: {{e.upload.sha256}}</p>"),
("title: 'เปิดใช้ฉบับใน Synthetic Sandbox'", "title: 'เปิดใช้ฉบับใน Sandbox'"),
("title: 'ถอนฉบับใน Synthetic Sandbox'", "title: 'ถอนฉบับใน Sandbox'"),
# processing (only table words: Retry, Worker)
("TRANSIENT_SYNTHETIC: 'บริการจำลองขัดข้องชั่วคราว ระบบจะลองใหม่ตามงบ Retry',", "TRANSIENT_SYNTHETIC: 'บริการจำลองขัดข้องชั่วคราว ระบบจะลองใหม่เองตามจำนวนครั้งที่กำหนด',"),
("NATIVE_PROCESS_FAILED: 'เชื่อมต่อ Google Earth Engine ไม่สำเร็จชั่วคราว ระบบจะลองใหม่ตามงบ Retry',", "NATIVE_PROCESS_FAILED: 'เชื่อมต่อ Google Earth Engine ไม่สำเร็จชั่วคราว ระบบจะลองใหม่เองตามจำนวนครั้งที่กำหนด',"),
("WORKER_SHUTDOWN: 'Worker หยุดทำงานระหว่างประมวลผล' };", "WORKER_SHUTDOWN: 'ระบบขาดการติดต่อระหว่างประมวลผล กรุณาลองใหม่' };"),
("<p>Worker ทำงานต่อเมื่อปิดหน้าเว็บ ใช้ปุ่มรีเฟรชเพื่อติดตามสถานะ</p>", "<p>ระบบประมวลผลต่อแม้ปิดหน้าเว็บ ใช้ปุ่มรีเฟรชเพื่อติดตามสถานะ</p>"),
# overview box
("<p>นับเฉพาะหน้า Dataset / Jobs ปัจจุบัน หน้าละไม่เกิน 20 รายการ ไม่ใช่ยอดรวมทั้งระบบ</p>", "<p>นับเฉพาะหน้ารายการชุดข้อมูลและงานตรวจสอบปัจจุบัน หน้าละไม่เกิน 20 รายการ ไม่ใช่ยอดรวมทั้งระบบ</p>"),
("<p>Datasets: {datasets.loading || datasets.error ? '—' : datasets.data.length} · Jobs: {jobs.loading || jobs.error ? '—' : jobs.data.length}</p>",
 "<p>ชุดข้อมูล: {datasets.loading || datasets.error ? '—' : datasets.data.length} · งานตรวจสอบ: {jobs.loading || jobs.error ? '—' : jobs.data.length}</p>"),
("<p>ดูจำนวน Editions เฉพาะหน้ารายการของ Dataset ที่เลือกด้านล่าง</p>", "<p>ดูจำนวนฉบับเฉพาะหน้ารายการของชุดข้อมูลที่เลือกด้านล่าง</p>"),
("empty=\"ยังไม่มีชุดข้อมูลที่ตรงกับตัวกรอง เริ่มด้วยสร้าง Dataset หรือปรับตัวกรอง\"", "empty=\"ยังไม่มีชุดข้อมูลที่ตรงกับตัวกรอง เริ่มด้วยสร้างชุดข้อมูล หรือปรับตัวกรอง\""),
("<p className=\"gis-help\">การตรวจผ่านไม่เปิดใช้ข้อมูลโดยอัตโนมัติ</p></section>}", "</section>}"),
# jobs tab
("<p>ใช้ปุ่มรีเฟรชเพื่อติดตามงาน Worker ทำต่อได้เมื่อปิดหน้าเว็บ ไม่มีการเปิดใช้ Edition อัตโนมัติ</p>", "<p>ใช้ปุ่มรีเฟรชเพื่อติดตามงาน ระบบตรวจสอบต่อแม้ปิดหน้าเว็บ</p>"),
("<details className=\"gis-technical\"><summary>รหัสงานและฉบับ</summary><p>{j.id}</p><p>Edition ID: {j.edition_id}</p></details>",
 f"<details className=\"gis-technical\"><summary>{TECH}</summary><p>รหัสงาน: {{j.id}}</p><p>รหัสฉบับ: {{j.edition_id}}</p></details>"),
# uncertain banner and confirmation modal
("ใช้การโหลดสถานะล่าสุดหรือลองคำสั่งเดิมด้วย Key เดิม</p>", "ใช้การโหลดสถานะล่าสุดหรือลองคำสั่งเดิมอีกครั้ง</p>"),
("<p>{command.title}</p><p>ดำเนินการกับข้อมูลใน Local Sandbox เท่านั้น Backend จะตรวจสิทธิ์ Revision และสถานะล่าสุดอีกครั้ง</p>",
 "<p>{command.title}</p><p>ดำเนินการกับข้อมูลใน Local Sandbox เท่านั้น Backend จะตรวจสิทธิ์และสถานะล่าสุดอีกครั้ง</p>"),
("{command.query?.set_part ? ` · ส่วน ${command.query.set_part}` : ''} · Dataset Revision {command.query?.expected_revision}</p>}",
 "{command.query?.set_part ? ` · ส่วน ${command.query.set_part}` : ''}</p>}"),
("<details className=\"gis-technical\"><summary>รายละเอียดคำสั่งและรหัสอ้างอิง</summary><p>เป้าหมาย:",
 f"<details className=\"gis-technical\"><summary>{TECH}</summary>{{command.body instanceof Blob && <p>ครั้งที่แก้ไขของชุดข้อมูล: {{command.query?.expected_revision}}</p>}}<p>ใช้ Idempotency-Key เดิมเมื่อลองคำสั่งเดิม</p><p>เป้าหมาย:"),
("<p>หากการเชื่อมต่อขัดข้อง ให้ลองคำสั่งเดิมจากหน้าต่างนี้เพื่อใช้ Idempotency-Key เดิม ห้ามสร้างรายการใหม่ซ้ำก่อนตรวจสถานะ</p>",
 "<p>หากการเชื่อมต่อขัดข้อง ให้ลองคำสั่งเดิมจากหน้าต่างนี้ ระบบจะรู้ว่าเป็นคำสั่งเดิมและไม่สร้างรายการซ้ำ ห้ามสร้างรายการใหม่ก่อนตรวจสถานะ</p>"),
# officers
("<p>ใช้ UUID ของบัญชี Local ที่มีอยู่แล้ว ระบบจะไม่สร้างบัญชีใหม่หรือยกระดับเป็น Admin</p>", "<p>ใช้ UUID ของบัญชีในระบบที่มีอยู่แล้ว ระบบจะไม่สร้างบัญชีใหม่หรือยกระดับเป็นผู้ดูแลระบบ</p>"),
# root banner (item 7) and the synthetic note
("<aside className=\"gis-banner\"><strong>Local Sandbox · ตรวจผ่านไม่ได้เปิดใช้ข้อมูลอัตโนมัติ</strong>", "<aside className=\"gis-banner\"><strong>Local Sandbox</strong>"),
("'ผลในส่วน Offline Synthetic มาจากข้อมูลจำลอง ไม่ใช่ผลดาวเทียมหรือค่าของพื้นที่จริง'", "'ผลประมวลผลจากข้อมูลจำลองไม่ใช่ผลดาวเทียมหรือค่าของพื้นที่จริง'"),
])
print('GisManagement.js ok')

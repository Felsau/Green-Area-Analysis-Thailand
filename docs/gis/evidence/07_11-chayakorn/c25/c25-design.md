# C25 · แบบ: คิดเกณฑ์พื้นที่นอกเขตรวมทั้งชุดของจังหวัดเดียวกัน

ชยากร · 2 ธ.ค. 2569 · สัปดาห์ 6 (ส่ง 10 ธ.ค.) · ตามเอกสารตรวจงานของหัวหน้าลงวันที่ 2 ธ.ค. 2569 ข้อ 2
โค้ดอ้างอิง: clone `<green-area-c17>` บรานช์ `07_11-chayakorn-c25` แตกจาก tag `C22-2` (`fa4dca0`) · migration ล่าสุด 054
การสำรวจโค้ด: agy อ่านทั้ง repo (`<gis-w5-work>\c25w\survey.md`) · Claude เปิดยืนยันบรรทัดที่อ้างด้านล่างเองแล้ว

ปัญหาจริง (C21-2): ปากช่อง 12 ไฟล์ตำบล มี 4 ไฟล์ share 1.17–2.54% เกิน 1% แต่รวมทั้งชุด 0.871%

## 1. ตอนนี้คำนวณที่ไหน
- ค่าคงที่: `green-area-backend/gis_worker/ldd_policy.py:111` `DATASET_OUTSIDE_SHARE_MAX = 0.01` และ `:112` `DATASET_OUTSIDE_MIN_M2 = 10000.0` · อยู่ในชุด REVIEW ที่ `ldd_policy.py:127-129` · `outcome()` ที่ `ldd_policy.py:141-150`
- ฟังก์ชัน `assess()` (`gis_worker/ldd_provider.py:384` เป็นต้นไป):
  - สะสมพื้นที่นอกเขตรายแปลง `details['boundary']['outside_area_m2'] += projected.difference(exact).area` (`ldd_provider.py:547`)
  - สะสมพื้นที่รวม `stats['total_area_m2'] += area` (`ldd_provider.py:573`)
  - เงื่อนไขหลังวนครบทุกแปลง `ldd_provider.py:604-606`: `if total > 0 and outside > total * policy.DATASET_OUTSIDE_SHARE_MAX and outside > policy.DATASET_OUTSIDE_MIN_M2: error('BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED')`
- ค่าที่ออกไปกับรายงาน: `statistics.total_area_m2` และ `audit.boundary.outside_area_m2` (ปัด 3 ตำแหน่ง, `audit_summary` `ldd_provider.py:358-371`) · `validate()` ทิ้ง `audit` ถ้ารายงานยาวเกิน 16,384 ไบต์ (`ldd_provider.py:374-381`)
- ฐานข้อมูลเก็บรายงานทุกครั้งที่ `gis.attempts.validation_report` (`048_gis_gee_dashboard_processing.sql:487`) และเก็บใน `gis.results.report` เฉพาะ `valid=true` (`048:500-503`) · ฝั่ง SQL ไม่ได้คิดเกณฑ์นี้ใหม่ แค่ตรวจว่ารหัสอยู่ในรายการ review (`050_gis_ldd_report_audit.sql:21`)

## 2. ระบบรู้ไหมว่าหลายไฟล์เป็นชุดเดียวกัน
- **ยังไม่มีอะไรผูกเป็นชุด**
  - `gis.datasets` มีได้ชุดเดียวต่อ `(province, data_year)` ของ LDD (`027_gis_foundation.sql:114-116` UNIQUE(province,data_year,month,kind,purpose))
  - แต่ละไฟล์ที่อัปโหลดเป็น edition แยก 1:1 กับ `gis.ldd_uploads` (`034_ldd_upload.sql:18-29`) มี job ตรวจของตัวเอง และ edition เป็น "รุ่นทางเลือก" ของ dataset (ชี้ใช้งานได้ทีละ edition ผ่าน `active_edition_id`)
  - ไม่มีคอลัมน์บอกว่าไฟล์คืออำเภอ/ตำบลไหน
- **ที่ต้องเพิ่ม:** ป้ายส่วนของชุด `set_part` (เช่นรหัสอำเภอหรือตำบล) ต่อ edition
  - `gis.ldd_uploads` แก้แถวไม่ได้ (`immutable_upload` trigger `034_ldd_upload.sql:75`) จึงเพิ่มคอลัมน์ `set_part` ใน `gis.upload_declarations` (`049_gis_upload_declarations_geotiff_bands.sql:22-27`) ซึ่งผูก 1:1 กับ edition และเขียนตอนอัปโหลดอยู่แล้ว ("first declaration wins")
  - "ชุด" = ทุก edition ของ dataset LDD เดียวกัน (จังหวัด+ปีเดียวกันอยู่แล้ว) ที่มี `set_part` ไม่ว่าง · ไฟล์ที่ไม่มี `set_part` = ไฟล์เดี่ยว ทำงานแบบเดิมทุกอย่าง
  - ไม่เพิ่มตารางใหม่

## 3. คิดเกณฑ์รวมตอนไหน
- **คิดใหม่ทุกครั้งที่อ่าน** ด้วยฟังก์ชันฐานข้อมูล ไม่รอให้ผู้อัปโหลดยืนยันว่าครบชุด
  - เหตุผล: ไม่มีข้อมูลว่าชุดมีกี่อำเภอ "ครบ" (ขึ้นกับการแยกรายอำเภอหรือรายตำบล) และการยืนยันครบชุดต้องมีขั้นตอน/สถานะใหม่ · คิดทุกครั้งทำให้ไฟล์ใหม่มีผลทันทีกับทั้งชุด รวมถึงไฟล์ที่ผ่านไปก่อนแล้ว
- ไฟล์ในชุด: ตัวตรวจรายไฟล์ (worker) **ไม่ติดธง** `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED` รายไฟล์ แต่ยังรายงาน `total_area_m2` และ `outside_area_m2` แบบเดิม · ข้อตรวจอื่นทั้งหมดรายไฟล์เหมือนเดิม
- เกณฑ์รวม: ฟังก์ชันใหม่ `gis.ldd_set_outside(dataset)` = Σ outside ÷ Σ total ของส่วนที่นับ ใช้ 1% และ 1 ha ค่าเดียวกับ `ldd_policy.py:111-112` (มีเทสต์เทียบค่าคงที่สองฝั่ง)
- ด่านกั้น: `gis.publication_validation` (ใช้ทั้ง prepare, verify, publication ready ฯลฯ `038_gis_ldd_prepare.sql:167,212,247` และห่อแล้วใน `049:389-393`) จะห่อเพิ่มใน 055: ถ้า edition เป็นส่วนของชุดและชุด "ต้องตรวจ" → คืน `NULL` (ใช้งานต่อไม่ได้แบบเดียวกับ review_required ในปัจจุบัน)

## 4. พฤติกรรมที่หัวหน้ากำหนด
| กรณี | ทำอย่างไร |
|---|---|
| ชุดครบทุกอำเภอ | นับทุกส่วนที่ผ่านตรวจรายไฟล์ ค่าต้องเท่ากับตรวจทั้งจังหวัดทีเดียวภายในการปัดเศษ (C21: ไม่มีส่วนต่างเกินระดับ 1e-16 ก่อนปัด) |
| (ก) ยังไม่ครบ | คิดจากส่วนที่เข้ามาแล้ว คิดใหม่ทุกครั้งที่อ่าน · ผลบอก `parts` = จำนวนส่วนที่นับแล้ว และรายชื่อ `set_part` |
| (ข) ส่วนเดิมอัปโหลดซ้ำ | ใช้ไฟล์ล่าสุดของ `set_part` นั้นที่ผ่านตรวจ (edition ที่ `validated` ล่าสุด) แทนไฟล์เก่า ไม่นับพื้นที่ซ้ำ · **ถ้ามีไฟล์ใหม่กว่าของส่วนนั้นที่ยังไม่ผ่าน (กำลังตรวจหรือไม่ผ่านด้วยรหัสอื่นที่ไม่ใช่ OUTSIDE_PROVINCE) ชุดติดธงต้องตรวจ** จนกว่าจะเรียบร้อย (เลือกทางติดธงมากกว่า เพราะไม่รู้ว่าไฟล์ไหนคือของจริง) |
| (ค) ไฟล์ของจังหวัดอื่น | dataset ผูกจังหวัดอยู่แล้ว ไฟล์จังหวัดอื่นจะไม่ผ่านด้วยรหัสเดิม `OUTSIDE_PROVINCE` (rejected) จึงไม่เข้าชุดและไม่ทำให้ชุดติดธง |

ชุด "ต้องตรวจ" (คืนค่า `flagged=true` พร้อมเหตุผล) เมื่อ:
1. Σ outside > 1% ของ Σ total **และ** Σ outside > 10,000 ม.² (เกณฑ์เดิม)
2. มีส่วนที่ผ่านตรวจแต่รายงานไม่มี `audit` (ถูกตัดเพราะยาวเกิน 16 KB) จึงไม่มีตัวเลข outside → ติดธง `SET_AREA_UNKNOWN` (ปลอดภัยกว่าสมมติเป็น 0)
3. กรณี (ข) ไฟล์ใหม่กว่ายังไม่เรียบร้อย → `SET_PART_PENDING`

## 5. migration 055
ต้องมี `055_gis_ldd_outside_set.sql` (ไม่แก้ 000–054):
- `ALTER TABLE gis.upload_declarations ADD COLUMN set_part text` (ว่างได้ · CHECK รูปแบบ `^[A-Za-z0-9._-]{1,64}$`)
- อัปโหลด: `CREATE OR REPLACE` ตัวห่อ `gis.ldd_command` (ตัวที่ 049 สร้าง) ให้รับ `set_part` ใน payload บันทึกลง declaration ครั้งแรก · ส่งซ้ำด้วยค่าต่างกัน → `GIS_UPLOAD_DECLARATION_CONFLICT` (รหัสเดิม)
- claim ของ worker: ห่อ `gis.queue_protocol_kind` (rename เป็น `u055_previous_queue_protocol_kind`) ให้เติม `set_part` ใน job ของ LDD
- ใหม่ `gis.ldd_set_outside(p_dataset uuid) RETURNS jsonb` และ RPC อ่าน `public.gis_ldd_set_status(p_actor uuid, p_dataset uuid)` (สิทธิ์แบบ `gis_ldd_read`)
- ห่อ `gis.publication_validation` (rename เป็น `u055_previous_publication_validation`)
- ฟังก์ชันใหม่ทุกตัว owner `gis_owner`, `SECURITY DEFINER`, `search_path` ตายตัว (เงื่อนไข T1 `dev/gis_local/tests/t1_cases.py:179-181`)
โค้ด Python:
- `gis_worker/ldd_provider.py` `check_request` (`:69-72`) รับคีย์ `set_part` แบบไม่บังคับ · `assess` ข้ามเงื่อนไข `:604-606` เมื่อมี `set_part`
- `gis_worker/ldd_worker.py:34-37` ส่ง `set_part` ต่อเมื่อมี
- `gis_schemas.py:182-186` `LddUploadQuery` เพิ่ม `set_part` (ไม่บังคับ) และ `routers/gis.py:205-235` ส่งต่อ · เพิ่ม endpoint อ่านสถานะชุด
- `ldd_policy.py` เพิ่มฟังก์ชันคำนวณชุดแบบ Python (ใช้ในเทสต์เทียบกับ SQL และผล C21)
เทสต์:
- unit: ชุดครบ, (ก), (ข), (ค), audit หาย, ไฟล์เดี่ยวเหมือนเดิม · เทียบ Σ/Σ กับตัวเลข C21 (`c21-province-ratio.csv` ปากช่อง 0.871%, ทั้งจังหวัด 0.6229%)
- native: assess ไฟล์ในชุดไม่ติดธงรายไฟล์ · ไฟล์เดี่ยวยังติดธงเหมือนเดิม (ข้อมูลสังเคราะห์)
- T0: `upload_055_local.py` + `upload_055_lifecycle.sql` แบบ 054 (probe แบบ rollback แล้ว migrate ด้วย `upload-055-approval.json`) · lifecycle ใส่ชุดสังเคราะห์ครอบ (ก)(ข)(ค)
- T1/T2 เดิมต้องผ่าน (ฟังก์ชันใหม่ต้องผ่านกฎ owner/search_path)
หน้าเว็บ (ไม่แก้ใน C25): หน้าอัปโหลดต้องส่ง `set_part` เพิ่มภายหลัง (เช่นชื่อไฟล์ส่วนของ C21 `<อำเภอ>` หรือ `<อำเภอ>_<adm3_pcode>`) และแสดงสถานะชุดจาก endpoint ใหม่

## 6. ขนาดงาน
- ไฟล์ที่แก้/เพิ่มประมาณ 12–14 ไฟล์: migration 055, ldd_provider.py, ldd_worker.py, ldd_policy.py, gis_schemas.py, routers/gis.py (+ service ถ้าต้อง), upload_055_local.py, upload_055_lifecycle.sql, upload-055-approval.json, README t0-rebuild, docs/gis/ldd-field-policy.md, เทสต์ 2–3 ไฟล์
- ประมาณ 3–4 วันทำงาน (SQL + lifecycle 1.5 วัน, Python + เทสต์ 1 วัน, T0 probe/migrate + T1/T2 + สรุป 1 วัน)

## ความเสี่ยง/ข้อสันนิษฐาน
- แบบนี้ทำให้ไฟล์ในชุด "ผ่านตรวจรายไฟล์" ได้แม้ส่วนเดียว share สูง แต่ใช้งานต่อไม่ได้จนกว่าชุดไม่ติดธง (ด่าน publication_validation) · ต้องยืนยันใน lifecycle ว่าทุกทางเข้า prepare/publication ผ่านด่านนี้
- ค่า outside ใน audit ปัด 3 ตำแหน่ง ผลรวมอาจต่างจากตรวจทั้งจังหวัดระดับ 1e-3 ม.² ต่อไฟล์ (ภายในการปัดเศษ)

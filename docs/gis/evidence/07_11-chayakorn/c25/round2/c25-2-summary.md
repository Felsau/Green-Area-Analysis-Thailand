# C25-2 · แก้ 3 จุดใน 057 แล้วรัน T1 และ T2 บน T0 ใหม่ (8 ธ.ค. 2569)

ใบงานหัวหน้าลงวันที่ 6 ธ.ค. 2569 · โค้ดอยู่บนบรานช์ `07_11-chayakorn-c25` ของ green-area-c17

## ผล
| เรื่อง | ผล |
|---|---|
| commit (ในเครื่อง) | `9579cf7` feat · `a5ff478` fix (probe 057 บน T0) · `e798d76` test (เคส d, e ของ probe) |
| tag | `C25-2` (annotated) ที่ `e798d76` |
| sha ของ 057 | `c0e34d2480b238ae3fee18287a69f7b28e63238b3a51d794d875b4594979474e` (C28: `e1154efb…`) |
| T0 ใหม่ | ขั้น 1–13 ผ่าน · ledger 31 ตัว (27–57) ทั้งสองฐาน · `local_synthetic` · `activation_enabled=false` |
| T1 | postgres 85 Pass / 0 Fail · gis_t1_upgrade 85 Pass / 0 Fail |
| T2 | 129 Pass / 0 Fail |
| backend (`e798d76`) | 2 failed / 2293 passed / 81 skipped |
| dev/gis_local | 1 failed / 372 passed |
| native (image `gis-native-runtime:c25`) | 307 passed |
| frontend (vitest ทั้งหมด) | 56 ไฟล์ · 475 passed |

ที่ล้ม 3 ข้อ (backend 2 + dev/gis_local 1) เป็นข้อเดิมจาก checkout แบบ CRLF บน Windows ล้มเหมือนกันบน gis-unlock 44b7f82 ล้วน (ดู `c28/c28-renumber.md`) ไม่เกี่ยวกับงานนี้

## คำสั่งที่ใช้รันและข้อที่ข้าม
- **ที่มาของคำสั่ง:** ใช้เฉพาะคำสั่งที่บันทึกไว้ใน `logs/` และ `scripts/run_t1_t2.sh`
- **ชุดที่ log บันทึกแค่ HEAD และเวลา:** เขียนว่า "ไม่ได้บันทึกคำสั่ง" (ไม่เดาคำสั่ง)
- **env ที่บันทึกได้:** HEAD `e798d76` อยู่ที่หัว log ทุกชุด ยกเว้น frontend ที่ไม่ได้บันทึก HEAD · เครื่อง Windows 11 และ checkout แบบ `core.autocrlf=true` ตาม `../../c28/c28-renumber.md`

| ชุด | ผล | คำสั่ง (cwd และ env) | log |
|---|---|---|---|
| backend | 2 failed / 2293 passed / 81 skipped | ไม่ได้บันทึกคำสั่ง · log บันทึกแค่ HEAD และเวลาเริ่ม 2026-12-08 21:54:03 | `logs/c25r2-backend.log` |
| dev/gis_local | 1 failed / 372 passed (37 subtests passed) | ไม่ได้บันทึกคำสั่ง · log บันทึกแค่ HEAD และเวลาเริ่ม 21:56:06 | `logs/c25r2-devlocal.log` |
| native | 307 passed | ไม่ได้บันทึกคำสั่ง · log บันทึกแค่ HEAD, เวลาเริ่ม 21:56:11 และ image `sha256:bea0eada3c9bcc4c7860ea4d0b5b740e34e31881980b374b2b3e58d221c4da24` | `logs/c25r2-native.log` |
| T1 (postgres) | 85 Pass / 0 Fail | `& $py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir $rt --database postgres` · cwd `<green-area-c17>` · `$py` = `<gis-w5-work>/venv-c22/Scripts/python.exe` · `$rt` = runtime dir ของ T0 (`<home>/<runtime-dir>`) · สคริปต์ไม่ได้ตั้ง env เพิ่ม | `logs/c25r2-t1-postgres.log` |
| T1 (gis_t1_upgrade) | 85 Pass / 0 Fail | `& $py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir $rt --database gis_t1_upgrade` · cwd, `$py`, `$rt` เหมือนแถวบน | `logs/c25r2-t1-gis_t1_upgrade.log` |
| T2 | 129 Pass / 0 Fail | `& $py -I -B dev\gis_local\t2_integration.py --runtime-dir $rt` · cwd, `$py`, `$rt` เหมือนแถวบน | `logs/c25r2-t2.log` |
| frontend | 56 ไฟล์ · 475 passed | ไม่ได้บันทึกคำสั่ง · log บันทึกแค่ vitest v2.1.9 และ root `<green-area-c17>/green-area-frontend` | `logs/c25r2-frontend.log` |

บรรทัด `PS>` ที่หัว log ของ T1 และ T2 คือคำสั่งที่ `scripts/run_t1_t2.sh` เขียนลง log และสคริปต์รันคำสั่งเดียวกันด้วย `$PY -I -B ...`

**ข้อที่ข้าม: backend 81 ข้อ** (ตามบรรทัด `SKIPPED` ใน `logs/c25r2-backend.log`)
- **ต้องใช้ Linux: 80 ข้อ**
  - `tests/test_gee_credential_boundary.py` 68 ข้อ ใช้ Linux kernel boundary, SCM_CREDENTIALS socket IPC, `/proc` และ UID
  - `tests/test_gee_execution_safety.py` 12 ข้อ: "real isolated child requires Linux"
- **ต้องใช้ pinned runtime: 1 ข้อ**
  - `tests/test_ldd_policy_native.py:600` ต้องตั้ง `GIS_NATIVE_RUNTIME=pinned` และรันใน worker runtime ที่ pin ไว้
- **ชุดอื่นไม่มีข้อที่ข้าม** ตามบรรทัดสรุปใน log (dev/gis_local, native, T1, T2, frontend)

**ที่ล้ม 3 ข้อ** (ข้อเดิมจาก checkout แบบ CRLF บน Windows · ล้มเหมือนกันบน gis-unlock `44b7f82` ล้วน · รายละเอียดใน `../../c28/c28-renumber.md`)
- backend: `tests/test_source_integrity.py::test_v2_binding_ignores_comments_docstrings_and_unrelated_code[gee_utils.py-<lambda>2]` และ `[routers/lst.py-<lambda>1]`
  - เทสต์แก้ไฟล์โดยหา `b'import ee\n'` หรือแปลง LF เป็น CRLF
  - แต่ checkout บน Windows (`core.autocrlf=true`) เป็น CRLF อยู่แล้ว ไฟล์จึงไม่เปลี่ยน และ precondition `'test precondition: the file really changed'` ล้ม
- dev/gis_local: `dev/gis_local/tests/test_method_v2_local.py::test_lifecycle_sql_leaves_the_transaction_to_the_runner_and_the_before_part_predates_054`
  - `assert b'\r' not in raw` ของ `method_053_lifecycle.sql` ล้ม
  - ไฟล์นี้ถูก checkout เป็น CRLF เพราะไม่มี `-text`

## สิ่งที่แก้
1. **กฎส่วนของชุดจังหวัด (`gis.ldd_set_outside` ใน 057)**
   - ส่วนที่ถอนแล้ว (ทั้ง draft และ validated) ไม่นับและไม่ค้าง · รายงานใส่ใน `withdrawn_parts`
   - ส่วนที่มีแต่ไฟล์ล้ม → สถานะ `failed`, เหตุผล `SET_PART_FAILED`, ชุดติดธงและบล็อก publication จนกว่าจะถอน
   - ไฟล์ที่ล้มทีหลังไม่แทนไฟล์ดีที่มีอยู่ · รายงานไฟล์ล้มใน `failed_files` พร้อม `blocking`
   - ในส่วนเดียวกัน ไฟล์ที่อัปโหลดล่าสุด (`gis.ldd_uploads.created_at`) ชนะ ไม่ใช่ไฟล์ที่ validate ล่าสุด
   - ไฟล์ที่ล้มด้วย `OUTSIDE_PROVINCE` ไม่ถูกยกเว้นอีกต่อไป (เดิมยกเว้น) → ทางที่ปลอดภัยกว่าตามใบงาน: ติดธงมากกว่าน้อยกว่า
2. **ชุดเปลี่ยนระหว่าง prepare**
   - ตอน claim งาน prepare ของส่วนในชุด บันทึก fingerprint ของชุด (`gis.ldd_prepare_set_snapshots`)
   - ตอน heartbeat/complete/fail ถ้า fingerprint ต่าง → งานจบเป็น failed, error_code ของ job = `transient` (กด prepare ใหม่ได้), รายงาน attempt = `GIS_SET_CHANGED_DURING_PREPARE`, มีแถว audit `prepare.set_changed`
   - ถ้าไฟล์ของงานนั้นเองเปลี่ยน (ถอน) ยังได้ `GIS_INPUT_CHANGED` ก่อนเสมอ
   - API คืน 409 · frontend แสดงข้อความไทยให้กด prepare ใหม่
3. **เกณฑ์ 0.01 / 10000 อยู่ที่เดียว**
   - `gis.ldd_outside_policy()` ใน 057 เป็นที่เดียว · ส่งเข้า job ของ validate และ packet ของ prepare · Python อ่านจาก request (ไม่มีค่าคงที่แล้ว) · `ldd_inventory.py` อ่านจากไฟล์ 057 (wrapper mount เพิ่ม)
   - เทสต์ล้มถ้ามีค่าซ้ำอีกที่ หรือค่าใน Python ต่างจาก SQL

## เทสต์ใหม่ล้มบน C28 และผ่านบนโค้ดใหม่
วิธี: worktree ของ tag C28 (`dd51351`) แล้วคัดลอกเฉพาะไฟล์เทสต์ใหม่ทับ (โค้ดเป็นของ C28) · log: `logs/c28-newtests-*.log` (บน C28) และ `logs/c25r2-*.log` (โค้ดใหม่)

| จุด | เทสต์ | บน C28 | โค้ดใหม่ |
|---|---|---|---|
| 1 | `test_ldd_policy.py::test_migration_057_set_rules_and_prepare_change_detection` | FAILED | passed |
| 1 | lifecycle 057 เคส (a)–(d) (probe บน T0) | ไม่มีเคส | `rolled_back_lifecycle` ทั้งสองฐาน |
| 2 | `test_gis_api_unit.py::test_rpc_errors_are_safe_and_status_mapped[...GIS_SET_CHANGED_DURING_PREPARE-409]` | FAILED | passed |
| 2 | `gisClient.test.js` › GIS_SET_CHANGED_DURING_PREPARE maps to Thai retry guidance | FAILED | passed |
| 2 | lifecycle 057 เคส (e) (probe บน T0) | ไม่มีเคส | ผ่าน |
| 3 | `test_ldd_policy.py::test_outside_policy_single_source_of_truth_in_057` | FAILED | passed |
| 3 | `test_ldd_policy.py::test_python_outside_policy_has_no_constants_and_uses_sql_values` | FAILED | passed |
| 3 | `test_ldd_native.py::test_check_request_rejects_missing_or_invalid_outside_policy` | FAILED | passed |
| 3 | `test_ldd_policy_native.py::test_dataset_outside_share_needs_both_share_and_absolute_area` | FAILED | passed |
| 3 | `dev/gis_local/tests/test_ldd_inventory.py` 3 ข้อใหม่ | FAILED 3 | passed |

บน C28 ล้มรวม 89 ข้อในชุด backend เพราะตัวสร้าง request ในเทสต์ส่ง `outside_policy` ซึ่ง C28 ไม่รับ (ผลข้างเคียง ไม่ได้นับเป็นหลักฐานรายจุด)

## T0 ใหม่ (ตาม `t0-rebuild/README.md` และ `README-sections-11-12b-13.md`)
- T0 เดิม (ผู้ใช้อนุมัติในแชต "คัดลอกแล้วลบชื่อเดิม" เพราะชื่อ volume ตายตัวใน `manage.py` สร้าง T0 คู่กันไม่ได้):
  - คัดลอก volume เป็น `green-area-gis-t0-data-keep-20261208` และ `green-area-gis-t0-db-config-keep-20261208` · จำนวนไฟล์ ไบต์ md5 เนื้อหา และเจ้าของ+สิทธิ์ตรงกันทั้งสองชุด (`logs/t0-volume-copy.log`)
  - แล้วจึงลบ container 4 network 2 และ volume ชื่อเดิม 2 (`logs/t0-old-remove.log`) · worker ที่ Exited 8 ตัวคงไว้
- gis-unlock ในเครื่อง: เดิม `7501cc8` → ชี้ commit ของ C25-2 ชั่วคราวระหว่าง probe → คืนเป็น `44b7f82` แล้ว (`logs/c25r2-gis-unlock-restore.log` มี rev-parse และ ls-remote)
- key ใหม่: `manage.py prepare` ออก key ใหม่ (อายุ 7 วัน) `credentials_printed: false` · ไม่มีค่า key ใน log
- log ทุกขั้นอยู่ใน `t0/` · sha ของ 027–056 ตรงตาม README ทุกตัว · t1_cases ที่ 043 ได้ 85/0 ทั้งสองฐาน · probe 047 ผ่านรอบแรก
- probe 057 ล้ม 3 รอบก่อนผ่าน (log `t0/12y_057p-first-fail.log`, `t0/12y_057p-second-fail.log`):
  1. `T_PRIVATE_FUNCTION_OWNER_OR_SEARCH_PATH`: allowlist ใน lifecycle เขียนก่อน merge จึงไม่รู้จัก helper IMMUTABLE 3 ตัวของ 054 หัวหน้า (`u054_v2_cutover`, `u054_labels`, `u054_relabel`) → เพิ่มชื่อเหมือนที่ `t1_cases.py` ของหัวหน้าอนุญาตไว้ เงื่อนไขอื่นคงเดิม · และให้ `ldd_outside_policy()` เป็น SECURITY DEFINER เหมือนฟังก์ชันอื่นใน 057 (ไม่อย่างนั้น T1 ข้อ `private_functions_owner_and_search_path` จะล้ม) → sha ของ 057 เปลี่ยนจาก `d897027e…` (ค่าใน `9579cf7`) เป็น `c0e34d24…`
  2. `GIS_LDD_SCIENTIFIC_INVARIANT` ในเคส (d): ข้อมูลทดสอบมีพื้นที่รวมไม่เท่ากับผลรวมรายหมวด → แก้ข้อมูลทดสอบ · และเคส (d) เดิมปิด trigger `immutable_upload` ซึ่งรันไม่ได้ (pending trigger events) → เปลี่ยนเป็นลำดับจริง (อัปโหลด d1 ก่อน validate d1 ทีหลัง) ไม่แก้เวลา
  3. เคส (e) ใช้ `SET SESSION AUTHORIZATION authenticator` ซึ่ง migrator ที่ไม่ใช่ superuser ทำไม่ได้ → ดูข้อจำกัดข้อ 1 · และการจำลอง "ไฟล์ถูกแก้" ด้วยการแก้ `input_hash` ตรงๆ ถูก guard ปฏิเสธ (edition ที่ validated แล้วแก้ input ไม่ได้) → ใช้การถอนแทน
- สคริปต์ของผมข้าม migrate 057 หนึ่งครั้ง (เทียบชื่อขั้นแบบตัวอักษร) เห็นจาก readiness ได้ 30 ตัว (`t0/13_*-at056.log`) แล้วรัน probe + migrate 057 ซ้ำ ได้ 31 ตัว

## การตัดสินใจที่ใบงานไม่ได้เขียน
- ที่เดียวของเกณฑ์คือฟังก์ชัน SQL ใน 057 (ไม่ใช่ Python) เพราะการรวมชุดทำในฐานข้อมูล และ Python ได้ค่าผ่าน job/packet
- ชุดเปลี่ยนระหว่าง prepare ใช้ error_code ของ job = `transient` เพื่อให้กด prepare ใหม่ได้ (กฎ retry ของ prepare รับแค่ transient/attempts_exhausted) ส่วนรหัสที่ผู้ใช้เห็นอยู่ในรายงาน attempt
- ไฟล์อนุมัติ 057 ยังมีแค่ 2 คีย์เพราะ `upload_057_local.py` เทียบตรงตัว · ข้อความ "อนุมัติตามเอกสารหัวหน้า 6 ธ.ค. 2569" อยู่ใน README ขั้น 12
- ไม่แก้ `t1_cases.py` ของหัวหน้า เลือกแก้ 057 ให้เข้ากฎเดิมแทน

## ข้อจำกัด
1. เคส (e) ใน probe แทน `gis.native_subject()` ด้วย stub ที่คืน id ของ worker สังเคราะห์ ภายใน transaction ของ probe ที่ rollback เท่านั้น จึงพิสูจน์ตรรกะตรวจชุดเปลี่ยนของ 057 แต่ไม่ผ่านด่านตัวตนจริง (authenticator + JWT) ด่านนั้น 057 ไม่ได้แก้ และตรวจหลัง probe แล้วว่า `native_subject` ของทั้งสองฐานยังเป็นฉบับเดิม
2. เคส (d) แยก "เวลาอัปโหลด" กับ "เวลาผลตรวจ" ได้ แต่แยกกับ "เวลาสร้าง edition" ไม่ได้ เพราะสองค่านี้เกิดพร้อมกันตอนอัปโหลดและแก้ไม่ได้ (guard)
3. ข้อมูลทดสอบทั้งหมดเป็น synthetic บน T0 ในเครื่อง · ไม่ได้ทดสอบกับไฟล์ LDD จริง · ไม่มีอะไร deploy
4. native ใช้ image `gis-native-runtime:c25` ที่สร้างในรอบ C25 (Dockerfile ไม่เปลี่ยนตั้งแต่นั้น) และติดตั้ง pytest จาก PyPI ตอนรัน
5. frontend ใน worktree ใช้ `node_modules` ของ checkout หลักผ่าน junction (lockfile เดียวกัน)

## ยังไม่ได้ตรวจ
- UI ยังไม่แสดงรหัส `SET_PART_*` และสถานะของส่วน (เป็นงาน C27)
- เคส (e) ผ่าน REST ด้วยตัวตน worker จริง (ต้องเขียนตัวตรวจแบบ `ldd_prepare_checks.py`)
- t1_cases หลัง 054 ก่อน 055 (README 12b บอกให้รันซ้ำ) ไม่ได้รันแยก รันแค่หลัง 057

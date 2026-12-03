# C25 · คิดเกณฑ์พื้นที่นอกเขตรวมทั้งชุดของจังหวัดเดียวกัน (สัปดาห์ที่ 6)

ชยากร · 2–3 ธ.ค. 2569 · ตามเอกสารตรวจงานของหัวหน้าลงวันที่ 2 ธ.ค. 2569 ข้อ 2 · แบบ: `c25-design.md` (commit `9d1eda7`)
- โค้ดทดสอบด้วย **ข้อมูลสังเคราะห์** · ตัวเลขเทียบ C21 เป็นผลรวมพื้นที่จากการตรวจข้อมูลจริงที่ commit ไว้แล้ว (ไม่มีไฟล์ LDD ในหลักฐาน)
- **local เท่านั้น:** ลง 055 บน T0 ในเครื่อง · ไม่แตะ Supabase จริง · ไม่ deploy · **tag C25 = `e03b20f` · push แล้ว 3 ธ.ค.**

## Commit (clone `<green-area-c17>` บรานช์ `07_11-chayakorn-c25` แตกจาก tag `C22-2` = `fa4dca0`)
| commit | ข้อความ |
|---|---|
| `5301ae3` | feat(gis): check the LDD outside-area share across a province upload set (migration 055) |
| `bdb952b` | chore(gis): add the local T0 probe and lifecycle for migration 055 |
| `f337559` | test(gis): cover the 055 prepare packet and use a non-admin profile in the lifecycle |
| `9f81695` | test(gis): roll back the 055 lifecycle prepare check in a subtransaction |
| `e03b20f` | chore(gis): record the local T0 approval for migration 055 |

- 19 ไฟล์ +760/−16 (`c25.diff` = `C22-2..07_11-chayakorn-c25`) · `git diff --stat` = `--ignore-cr-at-eol` · ไม่มี BOM · ไม่แก้ migration 000–054 · ข้อความ commit ไม่มี trailer
- migration `055_gis_ldd_outside_set.sql` sha256 `23d08f4aad9c6a1b0407146d6998b3f2f909581e5ba60e26301bc981908aaa33` (LF) · เพิ่ม `/green-area-backend/migrations/055_*.sql -text` ใน `.gitattributes` แบบ 054 เพื่อไม่ให้ checkout บน Windows แปลงเป็น CRLF จน sha ไม่ตรงไฟล์อนุมัติ
- `upload-055-approval.json` (140 ไบต์ รูปแบบเดียวกับ 054) · ตัวรันรับแค่ 2 คีย์ตรงตัว จึงเขียน "อนุมัติตามเอกสารตรวจงานของหัวหน้าลงวันที่ 2 ธ.ค. 2569" ไว้ใน `dev/gis_local/t0-rebuild/README.md` แทน

## สิ่งที่เปลี่ยน
- **055:** คอลัมน์ `gis.upload_declarations.set_part` (ว่างได้) · `gis.upload_declare_ldd` · ห่อ `gis.ldd_command` (รับ `set_part`), `gis.queue_protocol_kind` (เติม `set_part` ใน job ของ claim), `gis.ldd_prepare_packet` (เติม `set_part` ในคำขอ prepare), `gis.publication_validation` (คืน NULL ถ้าชุดติดธง) · ใหม่ `gis.ldd_set_outside(dataset)` และ RPC `public.gis_ldd_set_status`
- **worker:** `check_request` รับ `set_part` แบบไม่บังคับ · `assess()` ข้ามเกณฑ์รายไฟล์เฉพาะเมื่อมี `set_part` (ไฟล์เดี่ยวเหมือนเดิมทุกอย่าง) · `ldd_worker` ส่งต่อ · `ldd_policy.set_outside()` สูตรเดียวกับ SQL
- **API:** `POST /gis/datasets/{id}/ldd-uploads?set_part=...` (ไม่บังคับ) · `GET /gis/datasets/{id}/ldd-set-status`
- **หน้าเว็บ (ไม่แก้ใน C25):** หน้าอัปโหลดต้องส่ง `set_part` เพิ่มภายหลัง (เช่น `<อำเภอ>` หรือ `<อำเภอ>_<adm3_pcode>` ตามชื่อไฟล์ C21) และแสดงผลจาก `ldd-set-status` (จำนวนส่วน, share, เหตุผลที่ติดธง)

## เพิ่มจากแบบ (ตัดสินเองระหว่างทำ)
1. **ห่อ `gis.ldd_prepare_packet`:** ตอนตรวจพบว่าขั้น prepare เรียก `assess()` ซ้ำจากคำขอที่ SQL สร้าง (`038_gis_ldd_prepare.sql:99-113`, `gis_worker/ldd_prepare_provider.py:78-81`) ถ้าไม่ส่ง `set_part` ไฟล์ในชุดที่ share รายไฟล์เกิน 1% จะติดธงอีกรอบตอน prepare · ไฟล์เดี่ยวได้ packet ไบต์เดิม
2. **lifecycle ของ T0** แก้ 2 ครั้งระหว่าง probe (ดู log): เคส non-officer เดิมใช้ `t.worker` ซึ่งอาจเป็น admin → เลือก profile ที่ไม่ใช่ officer และไม่ใช่ admin · เคส prepare ห่อใน subtransaction ที่ rollback ตัวเอง เพราะ trigger แบบ deferred เห็นการเปลี่ยนสถานะ edition ในทรานแซกชันเดียวกัน
3. ชุดติดธงเพิ่ม (ปลอดภัยกว่า): ส่วนที่ผ่านแต่ไม่มี `audit` (ถูกตัดเพราะยาวเกิน 16 KB) → `SET_AREA_UNKNOWN` · ส่วนที่มีไฟล์ใหม่กว่ายังไม่ผ่าน (ยกเว้นไม่ผ่านด้วย `OUTSIDE_PROVINCE`) → `SET_PART_PENDING` · edition ใหม่กว่าที่ถูก withdraw ก็นับเป็นค้าง (ติดธงจนกว่าจะอัปโหลดส่วนนั้นใหม่)

## ผลที่ต้องได้ 4 ข้อ
1. **ชุดคิดจากผลรวม · ไฟล์เดี่ยวเหมือนเดิม:** ผ่าน
   - native `test_set_member_defers_dataset_outside_share_check_while_reporting_areas`: ไฟล์เดียวกัน ไม่มี `set_part` → `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED` (เดิม) · มี `set_part` → ผ่านรายไฟล์ และยังรายงาน total/outside
   - เทสต์เดิมของไฟล์เดี่ยว (`test_dataset_outside_share_needs_both_share_and_absolute_area` ฯลฯ) ผ่านโดยไม่แก้เงื่อนไข
   - T0 lifecycle ส่วนที่ 1: อัปโหลดไม่มี `set_part` ทำงานเหมือนเดิม
2. **เท่ากับตรวจทั้งจังหวัดภายในการปัดเศษ:** ผ่าน (`c25-compare-c21.csv`, `scripts/c25_compare_c21.py` · outside ปัด 3 ตำแหน่งแบบที่ `audit` เก็บ)

   | จังหวัด | commit | ไฟล์ | share ชุด | ตรวจทั้งจังหวัด (C21) | ต่าง | ชุดติดธง | ไฟล์ที่กฎรายไฟล์เดิมติด |
   |---|---|---:|---:|---:|---:|---|---:|
   | นครราชสีมา | 7501cc8 | 43 | 0.6229512% | 0.6229512% | −8.7e-14 | ไม่ | 13 |
   | นครราชสีมา | 41ed1af | 43 | 0.2483674% | 0.2483674% | 1.8e-14 | ไม่ | 2 |
   | หนองบัวลำภู | 7501cc8 | 6 | 1.4560700% | 1.4560700% | 3.7e-15 | ติด | 4 |
   | หนองบัวลำภู | 41ed1af | 6 | 1.6083465% | 1.6083465% | −9.4e-14 | ติด | 6 |
   | ปากช่อง 12 ตำบล | 7501cc8 | 12 | **0.8709%** | – | – | **ไม่** | 4 |

   - หนองบัวลำภูทั้งจังหวัดเกิน 1% จริง จึงยังติดธงทั้งชุด (ถูกต้อง: ผลเท่ากับตรวจทั้งจังหวัด)
   - unit `test_set_outside_full_partial_missing_audit_and_c21_pakchong` ล็อกตัวเลขปากช่อง (16,803,252 ÷ 1,929,346,264) และ `test_set_outside_constants_match_migration_055` เทียบ 0.01 / 10000 ระหว่าง Python กับ SQL
3. **เทสต์ครอบชุดครบและ (ก)(ข)(ค):** ผ่าน · ข้อมูลสังเคราะห์ทั้งหมด
   - Python (`test_ldd_policy.py`): ชุดครบ, (ก) ชุดยังไม่ครบ, audit หาย → `SET_AREA_UNKNOWN`
   - T0 lifecycle (`upload_055_lifecycle.sql`, probe แบบ rollback ทั้งสองฐาน): ชุด 3 ส่วน share รวม 0.6% (ส่วน A เดี่ยว 1.2%) ไม่ติดธง · (ข) อัปโหลดส่วนเดิมซ้ำ: ไฟล์ใหม่ค้าง → `SET_PART_PENDING` และ publication_validation = NULL, ไฟล์ใหม่ผ่าน → แทนไฟล์เก่า ไม่นับซ้ำ · (ค) ไฟล์ไม่ผ่านด้วย `OUTSIDE_PROVINCE` ไม่เข้าชุด · ชุด > 1% ติดธงและ prepare ไม่ได้ · audit หาย → ติดธง · `set_part` ขัดกัน → `GIS_UPLOAD_DECLARATION_CONFLICT` · แก้/ลบ declaration ไม่ได้ · prepare packet ของส่วนในชุดมี `set_part` · ACL และกฎ owner/search_path
   - API (`test_ldd_upload_api.py`): ส่ง `set_part` และ endpoint สถานะชุด · `check_request`/worker (`test_ldd_native.py`)
4. **ไม่ลบหรือผ่อนเทสต์เดิม:** แก้เทสต์เดิม 1 ไฟล์ 4 บรรทัด
   - `tests/test_ldd_policy_native.py` helper `request()` และ `run()` เพิ่ม `**extra` เพื่อส่งคีย์เพิ่มได้ (เช่น `set_part`) · ไม่ส่งแล้วได้คำขอเหมือนเดิมทุกคีย์ · ไม่แตะ assert ใด
   - นอกนั้นเพิ่มเทสต์ใหม่อย่างเดียว (`git diff --numstat`: test_gis_runtime_unit +2, test_ldd_native +20, test_ldd_policy +54, test_ldd_policy_native +20/−4 (helper), test_ldd_upload_api +63)

## เทสต์ทุกชุด (ที่ HEAD `e03b20f` worktree สะอาด · 3 ธ.ค. 00:30–00:37)
| ชุด | ผล | log |
|---|---|---|
| backend ทั้งชุด | **2211 passed / 0 failed / 81 skipped** (C22-2: 2183/0/81 · เพิ่ม 28 เทสต์) | `logs/c25-backend.log` `.xml` · รายชื่อที่ข้าม `logs/c25-backend-skipped.csv` (81 = ต้อง Linux 80 + ต้อง pinned image 1 เหมือน C22) |
| native (image `gis-native-runtime:c25` `sha256:bea0eada…` build 3 ธ.ค.) | **218 passed** (เดิม 217 + 1) | `logs/c25-native-build.log` `logs/c25-native.log` |
| T0 055 | probe `rolled_back_lifecycle` ×2 → migrate `applied` ×2 · ledger 27–55 ทั้งสองฐาน | `logs/c25-055-probe-migrate.log` |
| T1 postgres / gis_t1_upgrade (หลังลง 055) | **85/85 · 85/85** | `logs/c25-t1-*.log` |
| T2 | **ไม่ได้รัน เพราะ JWT ของ T0 หมดอายุ** · ตัวรันหยุดที่ขั้นเตรียม `{"name": "integration_dependency_failed", "status": "Fail", "error_type": "AuthApiError"}` ก่อนถึงเคสใด · container auth ตอบ `"error":"token has invalid claims: token is expired" "status":403` · ผู้ใช้สั่งไม่ต้องออก key ใหม่ (3 ธ.ค.) · **T2 ที่ผ่านล่าสุดคือรอบ C22-2 ก่อนลง 055: 129 Pass / 0 Fail** (2 ธ.ค. 00:50, HEAD `41ed1af` + แก้เทสต์ที่ commit เป็น `fa4dca0`, `../../30_04-chayakorn/c22/c22r2-t2.log`) | `logs/c25-t2.log` · รันซ้ำเพื่อเก็บข้อความ error 3 ธ.ค. 15:28 `logs/c25-t2-auth-error.log` |

### คำสั่งและ environment (เต็มบรรทัด · ทั้งหมดอยู่ใน `scripts/run_c25_tests.sh`)
- เครื่อง: Windows 11 · Git Bash · Python 3.11.9 ใน `<gis-w5-work>\venv-c22` (`$py`) · Docker Desktop
- backend · cwd `<green-area-c17>\green-area-backend` · env: `GIS_NATIVE_RUNTIME` ไม่ได้ตั้ง และไม่ตั้งตัวแปรอื่น
  `$py -m pytest -q -rs -p no:cacheprovider --junitxml=<gis-w5-work>/c25w/logs/c25-backend.xml`
- native build · cwd `<green-area-c17>\green-area-backend` · `docker build -f gis_worker/Dockerfile -t gis-native-runtime:c25 .`
- native run · env จาก image: `GIS_NATIVE_RUNTIME=pinned PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GDAL_NUM_THREADS=1 PROJ_NETWORK=OFF`
  `docker run --rm -v "<green-area-c17>\green-area-backend:/src:ro" -w /src gis-native-runtime:c25 sh -c "pip install --quiet --no-cache-dir pytest && python -m pytest -q -rs -p no:cacheprovider tests/test_ldd_policy_native.py tests/test_ldd_prepare_native.py tests/test_ldd_publication_native.py tests/test_geotiff_native.py tests/test_geotiff_prepare_native.py tests/test_geotiff_publication_native.py tests/test_gis_native_provider.py"`
- T0 055 · cwd `<green-area-c17>` · `$rt` = `<runtime-c17>` (ได้จาก `docker inspect green-area-gis-t0-db` ใช้เป็นอาร์กิวเมนต์เท่านั้น) · ต้องอยู่บรานช์ `gis-unlock` (ย้ายในเครื่องชั่วคราว)
  `& $py -I -B dev\gis_local\upload_055_local.py proof --runtime-dir $rt`
  `& $py -I -B dev\gis_local\upload_055_local.py probe --runtime-dir $rt`
  `& $py -I -B dev\gis_local\upload_055_local.py migrate --runtime-dir $rt --approval <gis-w5-work>\c25w\upload-055-approval.json` (ไฟล์เดียวกับที่ commit ใน `e03b20f` ทุกไบต์ · เก็บนอก clone ระหว่างรันให้ worktree สะอาด)
- T1 · `& $py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir $rt --database postgres` และ `--database gis_t1_upgrade` · env: ไม่ได้ตั้ง
- T2 · `& $py -I -B dev\gis_local\t2_integration.py --runtime-dir $rt` · env: ไม่ได้ตั้ง

### gis-unlock (ย้ายในเครื่องชั่วคราวตามที่หัวหน้าอนุญาต · ไม่ push)
- ก่อน: `git rev-parse gis-unlock` = `git ls-remote origin refs/heads/gis-unlock` = `7501cc87782a1441dc5678fa5504cf37bc1495d2`
- ระหว่าง probe/migrate: ชี้ `bdb952b` → `f337559` → `9f81695` (probe 3 รอบ ล้ม 2 รอบที่ lifecycle ซึ่ง rollback ทั้งหมด)
- หลัง: คืนแล้ว · `git rev-parse gis-unlock` = `7501cc87782a1441dc5678fa5504cf37bc1495d2` · `git ls-remote origin refs/heads/gis-unlock` = `7501cc87782a1441dc5678fa5504cf37bc1495d2`

## ข้อจำกัด
- **หน้าเว็บยังไม่ส่ง `set_part`** ดังนั้นการอัปโหลดผ่านหน้าเว็บตอนนี้ยังตรวจแบบไฟล์เดี่ยวทุกไฟล์ (ไฟล์รายอำเภอ/ตำบลที่ share เกิน 1% ยังติด `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED` เหมือนเดิม) · ชุดจะทำงานเมื่อหน้าเว็บส่งค่าเท่านั้น
- หน้าเว็บต้องส่งเพิ่ม:
  1. ตอนอัปโหลด `POST /gis/datasets/{dataset_id}/ldd-uploads` (`routers/gis.py` `upload_ldd`) เพิ่ม query parameter `set_part` ตาม `LddUploadQuery.set_part` ใน `gis_schemas.py` (`SetPart`: `^[A-Za-z0-9._-]{1,64}$` ไม่บังคับ) · ค่าเดียวกันต่อส่วนเสมอ เช่นชื่อไฟล์ส่วนจาก C21 (`PakChong` หรือ `PakChong_TH302101`) · ไม่ส่ง = ไฟล์เดี่ยวแบบเดิม · ไฟล์เดิมส่งซ้ำด้วย `set_part` ต่างจากครั้งแรก → `GIS_UPLOAD_DECLARATION_CONFLICT`
  2. แสดงสถานะชุดจาก `GET /gis/datasets/{dataset_id}/ldd-set-status` (คืน `parts`, `set_parts`, `total_area_m2`, `outside_area_m2`, `share`, `share_max`, `min_m2`, `flagged`, `reasons` จาก `gis.ldd_set_outside` ใน migration 055) · บอกผู้ใช้ว่าชุดมีกี่ส่วนแล้ว และเหตุผลที่ติดธง (`BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED`, `SET_AREA_UNKNOWN`, `SET_PART_PENDING`)
  3. หน้าแยกไฟล์ C21 ควรใส่ `set_part` ให้แต่ละ ZIP ตอนส่งต่อไปหน้าอัปโหลด (ยังไม่ได้ออกแบบ)
- ไม่มีสถานะ "ชุดครบ": ระบบไม่รู้ว่าจังหวัดมีกี่อำเภอ/ตำบล จึงคิดจากส่วนที่เข้ามาแล้วเสมอ
- edition ใหม่ของส่วนเดิมที่ถูก withdraw หรือไม่ผ่านด้วยรหัสอื่น ทำให้ชุดติด `SET_PART_PENDING` จนกว่าจะอัปโหลดส่วนนั้นใหม่และผ่าน (เลือกทางติดธงมากกว่า)

## ยังไม่ได้ตรวจ
- T2 (JWT ของ T0 หมดอายุ · ผ่านล่าสุดรอบ C22-2 ก่อน 055)
- ยังไม่ได้ทดสอบ end-to-end การอัปโหลดหลายไฟล์ผ่าน API → worker → prepare บน T0 (lifecycle ใช้รายงานสังเคราะห์ ไม่ได้รัน worker จริง)
- ยังไม่มีคนอื่นตรวจโค้ด · โค้ดหลักเขียนโดย agy แล้ว Claude ตรวจและแก้เพิ่ม (ตัวห่อ prepare packet, `.gitattributes`, lifecycle)
- หน้าเว็บยังไม่ส่ง `set_part` (ดูข้อจำกัด)
- tag C25 (annotated) ชี้ `e03b20f` · ผู้ใช้อนุมัติ commit หลักฐาน, tag และ push เมื่อ 3 ธ.ค. 2569

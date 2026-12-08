# C28 · เปลี่ยนเลข migration ของเราแล้ว merge gis-unlock

ใบงานหัวหน้าลงวันที่ 6 ธ.ค. 2569 · ทำวันที่ 8 ธ.ค. 2569 · repo `<green-area-c17>` บรานช์ `07_11-chayakorn-c25`

| commit | เรื่อง |
|---|---|
| `4432543` | เปลี่ยนเลข 053→055, 054→056, 055→057 (commit แยกก่อน merge) |
| `dd51351` | merge `origin/gis-unlock` (`44b7f82`) · **tag C28 (annotated) ที่ commit นี้** |
| `bd88e3d` | แก้ docstring ที่ตกหล่นจากการเปลี่ยนเลข (ดู "ข้อจำกัด") · อยู่หลัง tag |

ยังไม่ push ทั้งหมด

## 1. ตารางเลขเดิม → ใหม่

| เดิม | ใหม่ | ไฟล์ migration | sha256 เดิม | sha256 ใหม่ |
|---|---|---|---|---|
| 053 (C17) | **055** | `055_gis_ldd_boundary_asset_v2.sql` | `7db4320e…0fe9a3` | `dfd4d64fb0a0e409a43fa48713891b64726d8212c592fa9846ff33af717417a5` |
| 054 (C22) | **056** | `056_gis_ldd_boundary_asset_v3.sql` | `288a38b7…723862` | `51b05b3c6d4d941d36d501accec8658d0e408c7b3bcf1b40928777d4ef5e592e` |
| 055 (C25) | **057** | `057_gis_ldd_outside_set.sql` | `23d08f4a…aaa33` | `e1154efb41d87ae851c21e5123ec05be280eafabf3938182b8bddd85a333c79a` |

053 และ 054 ของหัวหน้า (ไม่ได้แก้): `053_gis_method_legacy_v2.sql` sha `f1f7d665…ea9fb` · `054_gis_processing_manifest_legacy_v2.sql` sha `c7d0c34b12446ede383b863172f7ac6b459cd45483e676a209ae8d9c739be52b`

**ทำไม sha เปลี่ยน** (เนื้อไฟล์ migration เปลี่ยน 3 อย่าง ไม่มีการเปลี่ยนตรรกะ):
1. guard ต้องอ้าง migration ก่อนหน้าตัวใหม่:
   - 055 รอ version 54 sha `c7d0c34b…` (054 ของหัวหน้า) แทน version 52 sha `329ce1a5…` · ห้ามมี version ≥ 55 · error `GIS_LOCAL_BASELINE_054_REQUIRED`
   - 056 รอ version 55 sha `dfd4d64f…` · ห้าม ≥ 56 · `GIS_LOCAL_BASELINE_055_REQUIRED`
   - 057 รอ version 56 sha `51b05b3c…` · ห้าม ≥ 57 · `GIS_LOCAL_BASELINE_056_REQUIRED`
2. ชื่อฟังก์ชันที่เก็บของเดิมเปลี่ยนตามเลข: `u053_previous_validate_ldd_report` → `u055_…`, `u054_previous_…` → `u056_…`, `u055_previous_{queue_protocol_kind,ldd_prepare_packet,publication_validation}` → `u057_…`
   (ไม่ชนกับ `u054_v2_cutover` / `u054_labels` / `u054_relabel` / `u054_v1_processing_source` / `u054_previous_manifest_hash` ของหัวหน้า)
3. คอมเมนต์หัวไฟล์ที่อ้างเลขเดิม
- sha ต่อกันเป็นลูกโซ่ จึงคำนวณตามลำดับ 055 → 056 → 057 แล้วใส่ใน `upload-055/056/057-approval.json` และตาราง sha ใน README ขั้น 12
- ไฟล์ migration ทั้ง 3 เป็น LF (`-text`) · sha ของไฟล์บนดิสก์ = sha ของ blob ใน commit (ตรวจแล้ว)
- **T0 ที่ลงเลขเดิม (53/54/55) ไว้ใช้ต่อไม่ได้** เพราะ `proof()` จับคู่ ledger กับไฟล์ตามเลข → ต้องสร้าง T0 ใหม่ (C25-2)

ไม่มีการแก้ migration 000–054 (รวม 053/054 ของหัวหน้า) และไม่มีการเปลี่ยน `core.autocrlf` หรือใช้ `--renormalize`

## 2. ไฟล์ที่แก้ (commit `4432543`, 23 ไฟล์)
สคริปต์ที่ใช้: `scripts/c28_renumber.py` · ผลดิบ `logs/c28-renumber-out.json` (จำนวนจุดที่แทนต่อไฟล์ และ sha เดิม/ใหม่)

| ไฟล์ | การเปลี่ยน |
|---|---|
| `green-area-backend/migrations/053_…_v2.sql` → `055_…_v2.sql` | rename + guard + ชื่อฟังก์ชัน + คอมเมนต์ |
| `green-area-backend/migrations/054_…_v3.sql` → `056_…_v3.sql` | rename + guard + ชื่อฟังก์ชัน + คอมเมนต์ |
| `green-area-backend/migrations/055_gis_ldd_outside_set.sql` → `057_…` | rename + guard + ชื่อฟังก์ชัน + คอมเมนต์ |
| `dev/gis_local/upload_05{3,4,5}_local.py` → `upload_05{5,6,7}_local.py` | path migration, lifecycle, `APPROVAL`, โฟลเดอร์ output, ledger ที่ยอมรับ (`allow=(54,)…(56, 57)`), `version=`, `VALUES(`, ชื่อ error |
| `dev/gis_local/upload_05{3,4,5}_lifecycle.sql` → `upload_05{5,6,7}_lifecycle.sql` | ชื่อฟังก์ชัน `uNNN_previous_*` ที่ตรวจสิทธิ์ + คอมเมนต์ |
| `dev/gis_local/t0-rebuild/upload-05{3,4,5}-approval.json` → `upload-05{5,6,7}-approval.json` | `local_apply_05x_after_rollback_probe` + sha ใหม่ |
| `dev/gis_local/t0-rebuild/README.md` | หัวข้อ/ไฟล์/คำสั่งขั้น 12 · ตาราง sha · ขั้น 13 = 31 migration (27–57) · หมายเหตุ C28 · บรรทัดคอมเมนต์ให้ลง 053–054 (ขั้น 12b) ก่อน 055 |
| `.gitattributes` | `-text` ของ 055/056/057 |
| `green-area-backend/tests/test_ldd_native.py` | ชื่อเทสต์/ไฟล์ 055, 056 · เทสต์ 055 อ่าน sha ก่อนหน้าจาก `054_*.sql` (ของหัวหน้า) แทน 052 |
| `green-area-backend/tests/test_ldd_policy.py` | `test_set_outside_constants_match_migration_057` อ่านไฟล์ 057 |
| `green-area-backend/tests/test_ldd_policy_native.py` | คอมเมนต์ "since migration 056" (2 จุด) |
| `green-area-backend/gis_worker/ldd_provider.py` | คอมเมนต์ (3 จุด) |
| `dev/gis_local/build_ldd_boundaries.py` | คอมเมนต์ "migration 056 pins" |
| `docs/gis/ldd-field-policy.md` | ข้อความอ้างเลข migration (4 จุด) |

## 3. git grep: ไม่เหลือที่อ้างเลขเดิมของเรา
ผลดิบ `logs/c28-grep.log` (รันที่ `dd51351`)
- ชื่อไฟล์เดิม `053_gis_ldd_boundary|054_gis_ldd_boundary|055_gis_ldd_outside`: ไม่พบ (exit 1)
- ชื่อตัวรัน/ไฟล์อนุมัติ/ฟังก์ชัน/error เดิม (`upload[_-]05[34][_-]`, `u05[34]_previous_validate`, `u055_previous_(queue|publication|ldd_prepare)`, `local_apply_05[34]_after`, `MIGRATION_05[34]_`, `BASELINE_05[23]_REQUIRED`) นอกไฟล์ของหัวหน้า: ไม่พบ (exit 1)
- sha เดิมของ 053/054/055 ของเรา: ไม่พบ (exit 1)
- คำ `053`/`054`/`055` ที่เหลือในไฟล์ของเรา: ทุกจุดเป็นเลขใหม่ (055) หรืออ้าง 053/054 ของหัวหน้า (ดูรายการใน log)
- ที่ log นี้ไม่จับ: docstring "the ledger stays at 52/53/54" ใน `upload_05{5,6,7}_local.py` → แก้แล้วใน `bd88e3d` (เป็น 54/55/56)

## 4. conflict และวิธีแก้
`git merge --no-ff origin/gis-unlock` (44b7f82, fetch 8 ธ.ค.) · base `7501cc8`

| ไฟล์ | conflict | วิธีแก้ |
|---|---|---|
| `.gitattributes` | ทั้งสองฝั่งเพิ่มบรรทัด `-text` ต่อจาก `05[0-2]_*.sql` (หัวหน้า 053/054 + คอมเมนต์ · เรา 055/056/057) | **เก็บทั้งสองฝั่ง**: คอมเมนต์และบรรทัด 053/054 ของหัวหน้าตามเดิม ตามด้วยคอมเมนต์ใหม่และบรรทัด 055–057 ของเรา · คืนคอมเมนต์ "Migrations 047-052" เป็นข้อความเดิม (ฝั่งเราเคยแก้เป็น 047-056) · ตรวจ `git check-attr text` ของ 053–057 = unset ครบ |
| `dev/gis_local/t0-rebuild/README.md` | ไม่มี conflict ทาง text (git รวมเอง) แต่ข้อความหัวหน้า "ขั้น 13 ต้องได้ 28 migration (27–54)" ขัดกับของเรา (31) | เก็บข้อความหัวหน้าไว้ทั้งหมด และเพิ่มบรรทัดใต้หมายเหตุของหัวหน้าในขั้น 13: 28 คือจุดหลังขั้น 12b เมื่อลง 055–057 ต่อค่าที่ถูกคือ 31 · ไม่แก้ `README-sections-11-12b-13.md` ของหัวหน้า |

ไม่มีจุดที่ต้องถือ gis-unlock เป็นหลัก จึงไม่ต้อง `git merge --abort`

## 5. ผลเทสต์หลัง merge
env ทุกชุด: Windows 11 · `core.autocrlf=true` · python `<gis-w5-work>\venv-c22\Scripts\python.exe` · `GIS_NATIVE_RUNTIME` ไม่ได้ตั้ง · ไม่ได้ตั้งตัวแปรอื่น

| ชุด | คำสั่ง (cwd) | ผล | log |
|---|---|---|---|
| backend ทั้งชุด (tree เดียวกับ `dd51351` ก่อนกด commit merge) | `python -m pytest -q -rs -p no:cacheprovider --junitxml=…\c28-backend.xml` (`<green-area-c17>\green-area-backend`) | **2 failed / 2289 passed / 81 skipped** | `logs/c28-backend.log`, `.xml` |
| dev/gis_local (ที่ `dd51351`) | `python -m pytest -q -rs -p no:cacheprovider dev/gis_local/tests` (`<green-area-c17>`) | **1 failed / 369 passed** | `logs/c28-devlocal.log` |
| เทียบ: gis-unlock `44b7f82` ล้วน (worktree ใหม่ ไม่มีโค้ด C25) | ชุดเดียวกัน เฉพาะไฟล์ที่ล้ม | ล้ม **ข้อเดียวกันทั้ง 3 ข้อ** | `logs/c28-gis-unlock-baseline.log` |
| เฉพาะ LDD ก่อน merge (ที่ `4432543`) | `pytest tests/test_ldd_native.py tests/test_ldd_policy.py tests/test_ldd_policy_native.py tests/test_ldd_upload_api.py tests/test_gis_runtime_unit.py` | 333 passed / 1 skipped / 1 failed: `test_migration_055_…` หา `054_*.sql` ไม่เจอ (คาดไว้: 054 ของหัวหน้ามาพร้อม merge) · หลัง merge ข้อนี้ผ่าน | (ไม่ได้เก็บ log · ดูผลรวมในแถวแรก) |
| native (Docker) | ตาม C22: `docker run … gis-native-runtime:c22r2 … pytest tests/test_ldd_policy_native.py …` | **ยังไม่ได้รัน** · Docker Desktop ถูก pause ("Docker Desktop is manually paused") | — |

**3 ข้อที่ล้มมีอยู่แล้วใน gis-unlock ไม่ได้มาจากโค้ดเรา** (ไฟล์เหล่านี้ไม่ต่างจาก `44b7f82` และล้มแบบเดียวกันบน worktree ของ gis-unlock ล้วน):
- `tests/test_source_integrity.py::test_v2_binding_ignores_comments_docstrings_and_unrelated_code[gee_utils.py-<lambda>2]` และ `[routers/lst.py-<lambda>1]`: เทสต์แก้ไฟล์โดยหา `b'import ee\n'` หรือแปลง LF→CRLF แต่ checkout บน Windows (`core.autocrlf=true`) ได้ CRLF อยู่แล้ว ไฟล์จึง "ไม่เปลี่ยน" และ precondition ล้ม
- `dev/gis_local/tests/test_method_v2_local.py::test_lifecycle_sql_leaves_the_transaction_to_the_runner_and_the_before_part_predates_054`: `assert b'\r' not in raw` ของ `method_053_lifecycle.sql` ซึ่ง checkout เป็น CRLF (ไฟล์นี้ไม่มี `-text`)
- เทสต์ของ C22/C25 (LDD) ผ่านทั้งหมด · ไม่ได้แก้หรือผ่อนเทสต์ของหัวหน้า

## ข้อจำกัด
- docstring 3 จุดที่ตกหล่นแก้ใน commit แยก `bd88e3d` หลัง tag C28 (ใบงานให้ tag ที่ merge commit) · ไม่กระทบ sha ของ migration
- ถ้าจะลง 053–054 ของหัวหน้าบน T0 จาก checkout นี้ `method_053_lifecycle.sql` เป็น CRLF (เทสต์ของหัวหน้าเองล้มเพราะเรื่องนี้) · ต้องดูตอนสร้าง T0 ใหม่ใน C25-2
- commit `4432543` อย่างเดียว (ก่อน merge) มีเทสต์ล้ม 1 ข้อตามที่คาดไว้ เพราะ 055 อ้าง 054 ของหัวหน้าที่ยังไม่มีในบรานช์

## ยังไม่ได้ตรวจ
- เทสต์ native ใน Docker (Docker Desktop ถูก pause) · จะรันเมื่อ Docker กลับมาทำงาน แล้วเพิ่ม log
- ยังไม่ได้ลง 053–057 บน T0 จริง (ทำใน C25-2 หลังสร้าง T0 ใหม่)
- backend ทั้งชุดยังไม่ได้รันซ้ำที่ `bd88e3d` (เปลี่ยนแค่ docstring)

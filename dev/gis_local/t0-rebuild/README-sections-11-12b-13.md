## 11. 044–047 (probe แล้ว migrate ทีละตัว) ฉบับแก้ (ใช้แทนชุดคำสั่งเดิมของขั้น 11)
probe ของ 044–047 ต้องรันผ่าน `legacy_v1_probe.py` เพราะ Python ฝั่ง worker ใช้วิธีคำนวณ legacy-v2 เป็นค่าเริ่มต้นตั้งแต่ merge W7 แต่ ledger ณ ขั้นนี้ยังเป็นวิธี legacy-v1 ของ migration 044 (เปลี่ยนเป็น v2 ที่ 053) ถ้ารัน probe ตรง ๆ input ที่สร้างจะเป็น v2 และ `validate_gee_live_case` จะปฏิเสธด้วย `GIS_GEE_LIVE_INPUT_HASH_MISMATCH` ตัวห่อนี้รันตัวรันเดิมโดยไม่แก้ไฟล์ใด (hash ที่ review ปักไว้จึงยังตรง) เพียงให้ Python ใช้ legacy-v1 ในโปรเซสนั้น และยอมรับเฉพาะตัวรันสี่ตัวนี้ ซึ่งแต่ละตัวรับ ledger ไม่เกิน 047 อยู่แล้ว ส่วน migrate ไม่สร้าง input จึงรันตรงได้เหมือนเดิม
```powershell
& $py -I -B dev\gis_local\legacy_v1_probe.py gee_live_local.py probe --runtime-dir $rt --review dev\gis_local\gee-live-review.json
& $py -I -B dev\gis_local\gee_live_local.py migrate --runtime-dir $rt --review dev\gis_local\gee-live-review.json
& $py -I -B dev\gis_local\legacy_v1_probe.py gee_safety_local.py probe --runtime-dir $rt --review dev\gis_local\gee-safety-review.json
& $py -I -B dev\gis_local\gee_safety_local.py migrate --runtime-dir $rt --review dev\gis_local\gee-safety-review.json
& $py -I -B dev\gis_local\legacy_v1_probe.py gee_transport_local.py probe --runtime-dir $rt --review dev\gis_local\gee-transport-review.json
& $py -I -B dev\gis_local\gee_transport_local.py migrate --runtime-dir $rt --review dev\gis_local\gee-transport-review.json
& $py -I -B dev\gis_local\legacy_v1_probe.py gee_genuine_local.py probe --runtime-dir $rt --review dev\gis_local\gee-genuine-review.json
& $py -I -B dev\gis_local\gee_genuine_local.py migrate --runtime-dir $rt --review dev\gis_local\gee-genuine-review.json
```
ผลที่ควรเห็นเหมือนตารางเดิมของขั้น 11 (sha ไม่เปลี่ยน) และหมายเหตุเรื่อง 047 probe ล้มแบบสุ่มยังใช้เหมือนเดิม probe ของ 048–052 เป็น SQL ล้วน ไม่สร้าง input ฝั่ง Python จึงไม่ต้องใช้ตัวห่อ

## 12b. 053–054 วิธีคำนวณ legacy-v2 (probe แล้ว migrate ด้วยไฟล์อนุมัติ)
ทำหลังขั้น 12 เสร็จ ต้องทำตามลำดับนี้ เพราะ guard ของ 054 ต้องเห็น 053 ที่ commit แล้วใน ledger
```powershell
& $py -I -B dev\gis_local\method_v2_local.py probe --version 53 --runtime-dir $rt
& $py -I -B dev\gis_local\method_v2_local.py migrate --version 53 --runtime-dir $rt --approval dev\gis_local\t0-rebuild\method-053-approval.json
& $py -I -B dev\gis_local\method_v2_local.py probe --version 54 --runtime-dir $rt
& $py -I -B dev\gis_local\method_v2_local.py migrate --version 54 --runtime-dir $rt --approval dev\gis_local\t0-rebuild\manifest-054-approval.json
```
probe ของ 053 ตรวจว่า `gis.gee_live_method` คืนเอกสาร Method ตรงกับ `gee_contracts.method_for(product, month)` ของ `LEGACY_V2` ใน Python ทุกค่า product และ month (26 ค่า) และตรวจว่า mock case ใหม่ที่ระบุ legacy-v1 ถูกปฏิเสธด้วย `GIS_GEE_MOCK_OUTPUT_INVALID` ส่วนที่ระบุ legacy-v2 ผ่าน

probe ของ 054 สร้างงาน offline-synthetic 1 งานและ gee_dashboard 1 งานก่อนรัน 054 ใน transaction เดียวกัน งานสองงานนี้จึงมีป้าย v1 และเกิดก่อน cutover จากนั้นจึงรัน 054 แล้วตรวจสี่เรื่อง
1. manifest ใหม่ทั้ง schema 3 และ 9 ได้ป้ายและ identity ของ v2 ตรงกับ `processing_provider.source_spec(..., LEGACY_V2)` ใน Python
2. manifest ป้าย v1 ที่สร้างใหม่ถูกปฏิเสธด้วย `GIS_PROCESSING_METHOD_V1_REJECT_ONLY`
3. manifest ที่บันทึกไว้ก่อน 054 ยังได้ input_hash เดิม
4. worker ยัง claim งานที่บันทึกไว้ได้ และ complete งาน gee_dashboard ที่บันทึกไว้ได้ภายใต้ catalog check ของ 054

probe ของ 054 ใช้ผู้ใช้สังเคราะห์และจังหวัดชุดเดียวกับขั้น 12 และต้องการคิวว่าง (ไม่มีงาน queued หรือ running) ถ้าคิวไม่ว่างจะล้มด้วย `GEE_DASHBOARD_PROBE_REQUIRES_IDLE_QUEUE`

ไฟล์อนุมัติใช้รูปแบบเดียวกับขั้น 12 ตัวรันเทียบแบบตรงตัวกับ sha ของไฟล์ migration และเทียบกับ `probe.json` ล่าสุด (sha ของ migration, sha ของ SQL lifecycle, runtime instance, และค่า `rolled_back_lifecycle` ทั้งสองฐาน) ถ้าไม่ตรงจะล้มด้วย `MIGRATION_053_PROBE_REQUIRED` หรือ `MIGRATION_054_PROBE_REQUIRED` ผลแต่ละขั้นเก็บไว้ที่ `$rt\method-053\` และ `$rt\manifest-054\`

ผลที่ควรเห็น: probe ต้องได้ `rolled_back_lifecycle` ทั้งสองฐาน และ migrate ต้องได้ `applied` ทั้งสองฐาน

| migration | sha256 |
|---|---|
| 053 | `f1f7d66571e96517443d42abf217d3c209663f5c691676b8de2a48f2b86ea9fb` |
| 054 | `c7d0c34b12446ede383b863172f7ac6b459cd45483e676a209ae8d9c739be52b` |

หลัง 054 ให้รัน `t1_cases.py` ซ้ำทั้งสองฐานตามคำสั่งของขั้น 10 ฉบับปัจจุบันยอมให้ฟังก์ชันช่วยแบบ IMMUTABLE จาก 054 จำนวน 3 ตัว (`u054_v2_cutover`, `u054_labels`, `u054_relabel`) ไม่เป็น SECURITY DEFINER ได้ ด้วยเหตุผลเดียวกับ 5 ตัวของ 044–047 คาดว่าได้ `{"counts": {"Pass": 85, "Fail": 0}}` แต่**ยังไม่ได้รันจริง**

## 13. ตรวจ readiness แบบ READ ONLY ทั้งสองฐาน
(คำสั่งเหมือนเดิม)

ผลที่ควรเห็น (ทั้งสองฐาน):
- `cluster_name = green-area-gis-t0`, `mode = local_synthetic`, `activation_enabled = false`, `n_migrations = 28`
- `installed migrations (28): 27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54`

ถ้าหยุดที่ขั้น 12 (ยังไม่ทำ 12b) ค่าที่ถูกคือ `n_migrations = 26` และ ledger 27..52 เหมือนเดิม

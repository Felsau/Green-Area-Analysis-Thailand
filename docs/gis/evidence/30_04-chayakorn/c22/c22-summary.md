# C22 · เปลี่ยนเส้นเขต 36 จังหวัดจาก GADM เป็น OCHA COD-AB ลดจุด 25 ม. (สัปดาห์ที่ 5)

จัดทำ 30 พ.ย.–2 ธ.ค. 2569 โดยชยากร · **commit `7c45095` + `41ed1af` และ tag C22 push แล้ว (1 ธ.ค.)** · รอบ 2: แก้จังหวัดในเทสต์เป็น commit `fa4dca0` + tag C22-2 = `fa4dca0` push แล้ว (2 ธ.ค.)
- เส้นเขตเป็นข้อมูลจริง (แพ็กเกจ LDD และ OCHA) ส่วนเทสต์ใช้ข้อมูลสังเคราะห์ของเทสต์
- รันในเครื่องทั้งหมด (local) ไม่ได้ deploy และไม่ได้แตะ Supabase จริง

clone `<green-area-c17>` บรานช์ `30_04-chayakorn-c22` สร้างจาก `d67ce5a` · หัวข้อ "รอบ 2" รันที่ `41ed1af` + แก้ 1 ไฟล์ใน working tree · หัวข้อเก่าด้านล่างเป็นบันทึกตามเวลา (ผลก่อน commit)

## รอบ 2 (2 ธ.ค.): ทดสอบบัฟเฟอร์ 0.002° จริงด้วยนราธิวาส
- `green-area-backend/tests/test_ldd_policy_native.py`: `OCHA_PROVINCE` จาก `Surat Thani` เป็น `Narathiwat` และแก้คอมเมนต์ 3 จุด (`c22r2.diff` +4/−3) ไม่แตะเงื่อนไขเทสต์
  - เหตุผล: สี่เหลี่ยม `legacy_edge` ของสุราษฎร์ธานีอยู่ในเส้น GADM เอง (ระยะ 0) จึงไม่ได้ทดสอบบัฟเฟอร์ · ของนราธิวาสอยู่นอกเส้น GADM 0.001219° แต่ในบัฟเฟอร์ 0.002° (margin 0.000781° = 86.4 ม.) (`c22-margin.log`)
  - นราธิวาสผ่านทั้ง 2 เทสต์ จึงไม่ได้ลองชัยภูมิ ภูเก็ต ตรัง
  - line ending LF คงเดิม ไม่มี BOM · `git diff --stat` = `--ignore-cr-at-eol` = 1 ไฟล์ +4/−3

### ผลเทสต์รอบ 2 (ทั้งหมด local · เทสต์ใช้ข้อมูลสังเคราะห์ · T1/T2 ใช้ T0 ในเครื่องที่ลง 054 แล้ว)
| ชุด | ผล | log |
|---|---|---|
| backend ทั้งชุด | **2183 passed / 0 failed / 81 skipped** | `c22r2-backend.log` `.xml` · รายชื่อที่ข้าม `c22r2-backend-skipped.csv` (81 แถว) |
| native (image `gis-native-runtime:c22r2` `sha256:870245c8…` build ใหม่ 2 ธ.ค.) | **217 passed** | `c22r2-native-build.log` `c22r2-native.log` |
| T1 postgres / gis_t1_upgrade | **85/85 · 85/85** | `c22r2-t1-postgres.log` `c22r2-t1-gis_t1_upgrade.log` |
| T2 | **129 Pass / 0 Fail** (JWT ยังใช้ได้) | `c22r2-t2.log` |

### คำสั่งที่ใช้ (เต็มบรรทัด)
- backend · cwd `<green-area-c17>\green-area-backend` · env: `GIS_NATIVE_RUNTIME` ไม่ได้ตั้ง (ว่าง) ไม่ได้ตั้งตัวแปรอื่นเพิ่ม
  `<gis-w5-work>\venv-c22\Scripts\python.exe -m pytest -q -rs -p no:cacheprovider --junitxml=<gis-w5-work>\c22r2\c22r2-backend.xml`
- native build · cwd `<green-area-c17>\green-area-backend`
  `docker build -f gis_worker/Dockerfile -t gis-native-runtime:c22r2 .`
- native run · env มาจาก image: `GIS_NATIVE_RUNTIME=pinned` `PYTHONDONTWRITEBYTECODE=1` `OPENBLAS_NUM_THREADS=1` `OMP_NUM_THREADS=1` `GDAL_NUM_THREADS=1` `PROJ_NETWORK=OFF` (ตาม `gis_worker/Dockerfile`) · รายการไฟล์ตาม `.github/workflows/ci.yml`
  `docker run --rm -v "<green-area-c17>\green-area-backend:/src:ro" -w /src gis-native-runtime:c22r2 sh -c "pip install --quiet --no-cache-dir pytest && python -m pytest -q -rs -p no:cacheprovider tests/test_ldd_policy_native.py tests/test_ldd_prepare_native.py tests/test_ldd_publication_native.py tests/test_geotiff_native.py tests/test_geotiff_prepare_native.py tests/test_geotiff_publication_native.py tests/test_gis_native_provider.py"`
- T1 · cwd `<green-area-c17>` · `$py` = venv-c22 · `$rt` = runtime dir ของ T0 (`<runtime-c17>` ได้จาก `docker inspect green-area-gis-t0-db` ใช้เป็นอาร์กิวเมนต์เท่านั้น)
  `& $py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir $rt --database postgres`
  `& $py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir $rt --database gis_t1_upgrade`
- T2 · `& $py -I -B dev\gis_local\t2_integration.py --runtime-dir $rt`
- ไม่ได้ย้าย gis-unlock ในรอบนี้ (`git rev-parse gis-unlock` = `7501cc8` ทั้งก่อนและหลัง)

### ทำไมหัวหน้าได้ 2,182 ผ่าน / 82 ข้าม (ของเรา 2,183 / 81)
- ยืนยันแล้ว: ที่เครื่องเราเทสต์ที่ข้ามมีแค่ 2 กลุ่ม (ต้อง Linux 80 ข้อ ใน `test_gee_credential_boundary.py` `test_gee_execution_safety.py` · ต้อง `GIS_NATIVE_RUNTIME=pinned` 1 ข้อ ใน `test_ldd_policy_native.py`) รวม 81
- **ข้อสันนิษฐาน (ยังไม่มีหลักฐานจากเครื่องหัวหน้า):** เทสต์ที่ต่างน่าจะเป็น `tests/test_gis_native_provider.py::test_symlink_artifact_is_rejected` ซึ่งเรียก `pytest.skip("Host does not permit symlink creation; Linux run required")` เมื่อ Windows ไม่ให้สร้าง symlink (ไม่ได้เปิด Developer Mode / ไม่ใช่ admin) · ที่เครื่องเรารันผ่าน (ดู `.xml`)
  - ทางเลือกอื่นที่ทำให้ข้ามได้: `needs_districts` ใน `test_cache_version.py` และ `test_pure_helpers.py:591` ขึ้นกับไฟล์ `data/thailand_districts.json` แต่ถ้าไม่มีไฟล์จะข้ามมากกว่า 1 ข้อ จึงไม่น่าใช่
  - ยืนยันได้โดยให้หัวหน้ารันคำสั่ง backend ข้างบน (มี `-rs`) แล้วเทียบรายชื่อกับ `c22r2-backend-skipped.csv`

## ปิด C22 (1 ธ.ค. อนุมัติในแชต)
| | hash | ข้อความ |
|---|---|---|
| commit 1 | `7c45095bac784375acd4884991eaa60b5538b433` | feat(gis): replace the 36 GADM outlines with simplified OCHA cod-ab (migration 054) |
| commit 2 | `41ed1af1202cb95c603e7eb731855f3d896242b3` | chore(gis): record the local T0 approval for migration 054 (`upload-054-approval.json` 140 ไบต์) |
| tag C22 (annotated) | object `10db31ed6b3695e5ee1b5c31373ff94c7b37e5a5` → `41ed1af` | C22: 36 GADM outlines replaced with simplified OCHA cod-ab, migration 054, tests and T0 probe/migrate |

- ก่อน push: `ls-remote` gis-unlock = `7501cc8` · ยังไม่มี `30_04-chayakorn-c22` และ tag C22 บน remote
- `git push origin 30_04-chayakorn-c22:30_04-chayakorn-c22 refs/tags/C22` → หลัง push: บรานช์ = `41ed1af` · `C22^{}` = `41ed1af` · gis-unlock = `7501cc8` · main = `ccca287`
- `c22.diff` เป็น `d67ce5a..7c45095` (ไม่รวมไฟล์เส้นเขต) · commit 2 เพิ่มแค่ไฟล์อนุมัติ

## อัปเดต 1 ธ.ค. เย็น: commit, probe และ migrate 054 (อนุมัติในแชต)
- **ก่อน commit:** แปลง CRLF→LF 6 ไฟล์ด้วย Python แบบไบต์ (`.gitattributes`, `build_ldd_boundaries.py`, `t0-rebuild/README.md`, `ldd-field-policy.md`, `ldd_provider.py`, `test_ldd_native.py`) · `run_build_ldd_boundaries.ps1` เพิ่มคอมเมนต์หัวไฟล์ว่า image GDAL 3.9.2 ให้ sha ต่างจาก `f08e0a55` ให้ใช้ venv ตาม docstring ของ builder
  - ทั้ง 9 ไฟล์ `i/lf w/lf` (ไฟล์เส้นเขต `-text`) · ไฟล์ใหม่ 3 ไฟล์ CR = 0 · ไม่มี BOM · `git diff --stat` = `--ignore-cr-at-eol` = +220/−67
  - เทสต์ซ้ำหลังแปลง: backend **2183/0/81** (`c22-backend-lf.log`) · native **217** (`c22-native-lf.log`)
- **commit ในเครื่อง `7c45095`** `feat(gis): replace the 36 GADM outlines with simplified OCHA cod-ab (migration 054)` · 12 ไฟล์ +431/−67 · ข้อความไม่มี BOM ไม่มี trailer · ยังไม่ tag ยังไม่ push
  - sha ใน commit: 054 `288a38b7…` · ไฟล์เส้นเขต `f08e0a55…`
- **probe/migrate 054** (`c22-054-probe-migrate.log` · วิธีเดียวกับ C17):

| ขั้น | ผล |
|---|---|
| ก่อนย้าย | `ls-remote` gis-unlock = `7501cc8` · ในเครื่อง = `7501cc8` |
| ย้าย | `git branch -f gis-unlock 7c45095` → `git switch gis-unlock` · status สะอาด |
| proof ก่อน probe | `both_databases_verified: true` · `ledger_source_match: true` · ledger 53 ทั้งสองฐาน |
| probe | sha `288a38b7…` · lifecycle `024e4ebe…` · `{"postgres": "rolled_back_lifecycle", "gis_t1_upgrade": "rolled_back_lifecycle"}` |
| proof หลัง probe | ผ่าน · ledger ยังเป็น 53 |
| migrate (ไฟล์อนุมัติ) | `{"postgres": "applied", "gis_t1_upgrade": "applied"}` |
| proof หลัง migrate | ผ่าน · ledger 28 migration ถึง 54 ทั้งสองฐาน |
| readiness หัวข้อ 13 | `n_migrations = 28` · `activation_enabled = false` · `mode = local_synthetic` ทั้งสองฐาน |
| คืนสภาพ | `git switch 30_04-chayakorn-c22` · `git branch -f gis-unlock 7501cc8` · `rev-parse gis-unlock` = `ls-remote` = `7501cc8` · HEAD = `7c45095` บน `30_04-chayakorn-c22` |

- ไฟล์อนุมัติ `dev/gis_local/t0-rebuild/upload-054-approval.json` (140 ไบต์ รูปแบบเดียวกับ 053) ยังไม่ commit · เตรียมเป็น commit แยกแบบ C17 (รออนุมัติ)
  - ตอน migrate ไฟล์มีตัวขึ้นบรรทัดท้าย (141 ไบต์) แล้วตัดออกให้ตรงรูปแบบ 053 หลัง migrate · ตัวรันเทียบ JSON ที่ parse แล้ว ผล migrate จึงไม่ต่าง
- ข้อจำกัดเดิมของ C17 ยังอยู่: T1/T2 ไม่ได้เรียก `validate_ldd_report` ตรรกะของ 054 จึงยืนยันได้จาก probe (lifecycle) เท่านั้น · ยังไม่ได้รัน T1/T2 ซ้ำหลัง migrate 054

## อัปเดต 1 ธ.ค. (หลังผู้ใช้ตัดสิน 3 เรื่อง)
1. **เทสต์ 2 ตัว ใช้ทาง (ก):** วัด margin ของสี่เหลี่ยม `legacy_edge` ถึงขอบเขตที่ตัวตรวจเก่ารับ (เส้น GADM + 0.002°) ใน 6 จังหวัดที่ผ่าน (`c22-margin.log`, `scripts/c22_margin.py`)

   | จังหวัด | ระยะมุมไกลสุดถึงเส้น GADM (องศา) | margin (องศา) | margin (ม., UTM 47) | ระยะจากเส้น OCHA (ม.) |
   |---|---|---|---|---|
   | **Surat Thani (เลือก)** | 0 (อยู่ในเส้น GADM) | 0.002 | **1,028.8** | 211.5 |
   | Phatthalung | 0 (อยู่ในเส้น GADM) | 0.002 | 327.0 | 203.8 |
   | Narathiwat | 0.0012190 | 0.0007810 | 86.4 | 211.6 |
   | Chaiyaphum | 0.0013944 | 0.0006056 | 67.0 | 207.7 |
   | Phuket | 0.0014223 | 0.0005777 | 63.8 | 202.8 |
   | Trang | 0.0015867 | 0.0004133 | 45.6 | 211.6 |
   | (Ranong เดิม) | 0.0025218 | −0.0005218 | −57.7 | 211.6 |

   - เปลี่ยน `OCHA_PROVINCE = 'Surat Thani'` และคอมเมนต์ 3 จุด (บรรทัด 35 และหัวเทสต์ 2 ตัว) ว่าหลัง 054 ไม่มีจังหวัดที่ v2 กับตัวตรวจเก่าใช้เส้นเดียวกัน จังหวัดนี้ผ่านเพราะสี่เหลี่ยมอยู่ในเส้น GADM + 0.002° ด้วย · ไม่แตะเงื่อนไขอื่น
   - **ข้อสังเกต:** Surat Thani และพัทลุง margin มากเพราะสี่เหลี่ยมอยู่ในเส้น GADM เองเลย ตัวตรวจเก่าจึงรับโดยไม่ต้องใช้บัฟเฟอร์ · ถ้าต้องการให้ทดสอบบัฟเฟอร์จริง ตัวที่ margin มากสุดคือนราธิวาส 86.4 ม.
   - ผลสำรวจ 18 จังหวัดอยู่ในหัวข้อ "เทสต์" ด้านล่าง
   - **รันใหม่: backend 2183 passed / 0 failed / 81 skipped** (`c22-backend-final.log` `.xml`) · **native 217 passed** (image `gis-native-runtime:c22-wt2` `sha256:03ae18c4…`, `c22-native-final.log`) · T1/T2 รันก่อนแก้ 2 เทสต์นี้ (เทสต์ 2 ตัวไม่ได้อยู่ใน T1/T2)
2. **probe/migrate 054:** ผู้ใช้อนุมัติวิธีแบบ C17 (commit ในเครื่อง → ย้าย `gis-unlock` ชั่วคราว → probe → migrate ถ้าผ่านครบ → คืน 7501cc8)
   - ตรวจแล้ว: โค้ดที่จะ commit ไม่มีการยกขีดจำกัดใด ๆ (การยกขีดจำกัดอยู่ใน `scripts/c22_verify_assess.py` ของหลักฐานเท่านั้น)
   - **หยุดก่อน commit:** มีไฟล์นอกรายการที่ผู้ใช้อนุมัติ 1 ไฟล์ `dev/gis_local/run_build_ldd_boundaries.ps1` → รอคำตอบ จึงยังไม่ได้ commit, probe หรือ migrate
3. **ศรีสะเกษ:** ผลหลักคือ `ENCODING_UNSPECIFIED` **เพราะแพ็กเกจไม่มีไฟล์ .cpg ไม่ใช่ปัญหาเส้นเขต**
   - รายชื่อไฟล์ใน ZIP (`c22-sisaket-zip-list.log`): `.dbf .prj .sbn .sbx .shp .shp.xml .shx` และ ReadMe PDF · ไม่มี `.cpg`
   - ระบบให้ผู้อัปโหลดระบุ encoding ได้ 4 ค่า: `auto`, `utf-8`, `cp874`, `tis-620` (`gis_worker/ldd_provider.py:57` `ENCODINGS` และ `gis_schemas.py:185`) · `auto` ต้องมี .cpg (`ldd_provider.py:278`)
   - วินิจฉัย 1 รอบด้วย `utf-8` (ค่าที่ .cpg ของ 67 จาก 77 แพ็กเกจระบุ ตาม `ldd_upload_report.csv` ของ C10): OUTSIDE_PROVINCE 48 · ต้องตรวจสอบ 14 · เกินเล็กน้อย 1,127 · พื้นที่นอกเขต 20,892,696.906 ตร.ม. · ไม่ติดธง = **ตรง C12 ทุกค่า** (`c22-verify-sisaket-utf8-diagnostic.jsonl`) · จดใน `c22-compare.csv` เป็นแถวแยก "diagnostic: encoding ระบุเอง (utf-8)" ไม่แทนผลหลัก
   - ข้อสังเกต: C10 พบ .cpg = none 5 แพ็กเกจ (กาญจนบุรี เพชรบุรี สมุทรสงคราม สระบุรี ศรีสะเกษ) ไม่ใช่แพ็กเกจเดียว · ใน 36 จังหวัด OCHA มีศรีสะเกษจังหวัดเดียว (ยังไม่ได้เปิด ZIP อีก 4 ยืนยัน)

## สถานะก่อนอัปเดต (30 พ.ย.–1 ธ.ค. เช้า)

## ไฟล์เส้นเขต (ขั้น 1)
- ไฟล์ C12 `<gis-w4-ldd>\c12-work\province_boundaries_ocha_25.json` = 10,542,392 ไบต์ · sha `f08e0a55b5e6…c047ea` ✓
- ZIP ของ OCHA `<gis-w4-hdx>\tha_admin_boundaries.shp.zip` sha `cc62b47b3d38…` ✓
- **41 จังหวัด LDD ของไฟล์ C12 เท่ากับไฟล์ C17 (`d67ce5a`, sha `49473e7e…`) ทุกไบต์ 41/41** และลำดับ 77 จังหวัดเหมือนกัน (`c22-ldd41-compare.log`)
  - วิธีเทียบ: serialize ทีละ feature ด้วย `json.dumps(ensure_ascii=True, separators=(',', ':'), sort_keys=True)` แล้วเทียบไบต์
  - serialize ทั้งไฟล์ซ้ำแล้วได้ไบต์เท่าไฟล์เดิมทั้งสองไฟล์
  - metadata ที่ต่างกันมีแค่ `generator`, `sources["ocha-cod-ab"]` และ `ocha_simplify_m` ตามที่ C12 ตั้งใจ
- **แก้ `dev/gis_local/build_ldd_boundaries.py`** เพิ่ม `--ldd-asset`, `--ocha-zip` และ `--ocha-simplify-m`
  - อ่าน `tha_admin1.shp` จาก ZIP โดยตรง
  - จับคู่กับเส้น GADM เดิมด้วย IoU (กฎเดียวกับแพ็กเกจ: ≥ 0.80 และจังหวัดอื่น ≤ 0.20) ไม่ใช้ชื่อ · ได้ PCODE ครบ 36 จังหวัด
  - วิธีลดจุดแบบ C12: แปลงเป็น UTM ตาม `ldd_policy.metric_crs` ที่จุดกลางของ GADM → `simplify(25, preserve_topology=True)` → แปลงกลับเป็น EPSG:4326 → ปัด 8 ตำแหน่ง
  - ตรวจว่ารูป valid ทั้งใน 4326 และทั้งสองโซน UTM
  - `generator` เขียนข้อความเดิมของ C12 ตรงตัว (ค่าคงที่ `OCHA_GENERATOR`) เพื่อให้ sha เท่ากับ C12
  - แก้ `run_build_ldd_boundaries.ps1` ให้รับ `-LddAsset` และ `-OchaZip` ด้วย
- **ผล build:**

| ที่รัน | Python | shapely / GEOS | fiona / GDAL | ผล |
|---|---|---|---|---|
| C12 (venv Windows ของ C6, `c12-run.log:2`) | 3.11.9 | 2.2.0 / ไม่ได้จด | 1.10.1 / ไม่ได้จด | `f08e0a55` |
| venv-c22 บน Windows (`c22-build-native.log`) | 3.11.9 | 2.2.0 / 3.14.1 | 1.10.1 / **3.9.1** | **`f08e0a55` ✓ ตรงทุกไบต์** (13 วินาที) |
| image ที่ปักไว้ `fca4560d` (`gis-linux-poc:20261026`, `c22-build.log`) | 3.11.17 | 2.2.0 / 3.14.1 | 1.10.1 / **3.9.2** · PROJ 9.4.1 | `fd718380…` 10,542,394 ไบต์ ✗ |

- venv-c22 ติดตั้งจาก `requirements.txt` (hash-pinned) และ `requirements-native.txt` ที่ `d67ce5a` ตามที่ผู้ใช้อนุมัติ สำหรับค่าที่ C12 ไม่ได้จด (`c22-venv-install.log`)
- **ไฟล์จาก Docker (GDAL 3.9.2) เทียบกับ native/C12 (GDAL 3.9.1):** `c22-docker-vs-native-geom.csv` `.log`
  - 68/77 จังหวัดเท่ากันทุกไบต์
  - 9 จังหวัดต่าง: อำนาจเจริญ, กาฬสินธุ์, นครพนม, หนองบัวลำภู, หนองคาย, ปัตตานี, ร้อยเอ็ด, สกลนคร, อุบลราชธานี
  - ต่างรวม 11 พิกัด ห่างสูงสุด 1e-8° = 1.1 มม. · symmetric difference สูงสุด 0.74 ตร.ม. ต่อจังหวัด · จำนวนจุดเท่ากันทุกจังหวัด
  - ไบต์แรกที่ต่าง: offset 5402 (อำนาจเจริญ) `15.7890721` กับ `15.78907211`
  - ตัดเรื่องวิธีอ่านไฟล์ออกแล้ว: ใน image อ่านจาก ZIP กับจาก shp ที่แตกแล้วได้พิกัดต้นฉบับเท่ากัน (`scripts/c22_probe_env.py`)
  - **ข้อสันนิษฐาน (ยังไม่พิสูจน์):** ต่างกันตอนแปลงพิกัดใน GDAL/PROJ คนละ build
  - **ผลที่ตามมา:** `run_build_ldd_boundaries.ps1` (Docker) สร้างไฟล์ที่ hash ตรงกับที่ปักไว้ไม่ได้ ต้อง build บน Windows venv · เขียนไว้ใน docstring ของ builder แล้ว

## โค้ดที่แก้ (ขั้น 2–6 · `c22.diff` ไม่รวมไฟล์เส้นเขต)
| ไฟล์ | สิ่งที่ทำ |
|---|---|
| `green-area-backend/gis_worker/province_boundaries_ldd.json` | ไฟล์ใหม่ sha `f08e0a55…` (41 `ldd-package` + 36 `ocha-cod-ab`) |
| `green-area-backend/gis_worker/ldd_provider.py` | `BOUNDARY_LDD_SHA256 = 'f08e0a55…'` · `BOUNDARY_SOURCES` เพิ่ม `'ocha-cod-ab'` (คง `'gadm-approx'` ไว้) · คอมเมนต์บรรทัด 30–35 และ 625–626 |
| `green-area-backend/migrations/054_gis_ldd_boundary_asset_v3.sql` (ใหม่) | sha `288a38b77419fd363149cbfdbadca42acc9ba9912ef428d772aa017e15723862` (LF)<br>· guard: เวอร์ชัน 53 sha `7db4320e…` และไม่มีเวอร์ชัน ≥54 · error `GIS_LOCAL_BASELINE_053_REQUIRED`<br>· rename ฟังก์ชันเดิมเป็น `u054_previous_validate_ldd_report`<br>· hash ใหม่ → `49473e7e…` แล้วเรียกฟังก์ชันเดิม<br>· REVOKE ชุดเดียวกับ 053 และ `NOTIFY pgrst` |
| `.gitattributes` | เพิ่ม `/green-area-backend/migrations/054_*.sql -text` · คอมเมนต์ของกลุ่มเป็น 047-054 |
| `dev/gis_local/upload_054_local.py` (ใหม่) | แบบ 053: proof รับ ledger 53 ตอน probe และ 53/54 ตอน migrate · `APPROVAL = local_apply_054_after_rollback_probe` · ผลลง `upload-054` |
| `dev/gis_local/upload_054_lifecycle.sql` (ใหม่) | hash 054/053/051/GADM ผ่าน · hash ผิดหรือใกล้เคียงไม่ผ่าน · กฎ 034/049/050 ยังทำงาน · queue เก็บ hash ใหม่ไว้ · ฟังก์ชัน u054/u053/u051 ปิดจากบทบาท API และ worker |
| `dev/gis_local/t0-rebuild/README.md` | ชื่อเรื่องถึง 054 · ตารางไฟล์ · หัวข้อ 12 เพิ่มคำสั่งและแถว sha ของ 054 · หัวข้อ 13 เป็น 28 migration |
| `dev/gis_local/build_ldd_boundaries.py`, `run_build_ldd_boundaries.ps1` | ดูขั้น 1 |
| `green-area-backend/tests/test_ldd_native.py` | ดูหัวข้อ "เทสต์" |
| `green-area-backend/tests/test_ldd_policy_native.py` | ดูหัวข้อ "เทสต์" |
| `docs/gis/ldd-field-policy.md` | บรรทัด 80, 84, 85: อีก 36 จังหวัดเป็น OCHA, หลัง 054 ไม่มีจังหวัดที่ตัวตรวจเก่าและ v2 ใช้เส้นเดียวกัน, ลำดับ 051/053/054 |

- ไฟล์อนุมัติ `upload-054-approval.json` ยังไม่ได้สร้าง จะสร้างตอน migrate เนื้อหาคือ `{"approval": "local_apply_054_after_rollback_probe", "migration_sha256": "288a38b7…23862"}`
- **ที่ยังมีคำว่า `gadm-approx` (ไม่นับไฟล์ JSON):**
  - `dev/gis_local/build_ldd_boundaries.py:68,75,205`
  - `green-area-backend/gis_worker/ldd_provider.py:34,38,398` · บรรทัด 398 เป็นค่าเริ่มต้น `'boundary_source': 'gadm-approx'` ในรายงาน คงไว้ตามใบงาน
  - `green-area-backend/tests/test_ldd_native.py:98`
  - `docs/gis/ldd-field-policy.md:80`
  - ข้อสังเกต: ค่าเริ่มต้นที่บรรทัด 398 โผล่ในรายงานของศรีสะเกษในขั้น 8 เพราะตัวตรวจหยุดก่อนอ่านไฟล์เส้นเขต
- **ข้อสังเกต (ไม่ได้เปลี่ยน):**
  - `ldd_provider.py:626` ให้คำเตือน `BOUNDARY_APPROXIMATE` กับทุก source ที่ไม่ใช่ `ldd-package` จึงรวม OCHA ด้วย
  - `ldd_policy.py:105` อธิบายที่มาของ 225 ม. จาก GADM เป็นเหตุผลเชิงประวัติ

## เทสต์
| ชุด | ผล | เทียบ C17 | log |
|---|---|---|---|
| backend ทั้งชุด (venv-c22) | **2181 passed / 2 failed / 81 skipped** | 2182 / 0 / 81 (รวม 2183 = เพิ่มเทสต์ 054 หนึ่งตัว) | `c22-backend.log` `.xml` |
| native (image `gis-native-runtime:c22-wt` `sha256:dccee4a2…` build จาก working tree) | **215 passed / 2 failed** | 217 | `c22-native.log` |
| T1 postgres / gis_t1_upgrade (T0 เดิมของ C17 ที่ 053) | **85/85 · 85/85** | 85/85 · 85/85 | `c22-t1-*.log` |
| T2 | **129 Pass / 0 Fail** (JWT ยังไม่หมดอายุ) | 129 / 0 | `c22-t2.log` |

- **ที่ล้มคือ 2 ตัวเดียวกันทั้ง backend และ native:**
  - `test_parcel_accepted_by_the_old_0002_degree_buffer_is_not_newly_rejected`
  - `test_v1_rebuild_keeps_the_frozen_legacy_rules_for_existing_editions`
  - ไม่มีเทสต์อื่นล้ม
- **แก้อะไรไปแล้วและเพราะอะไร**
  - `test_ldd_native.py`
    - เทสต์ของไฟล์เส้นเขตเปลี่ยนชื่อเป็น `test_boundary_asset_takes_package_outlines_where_supplied_and_ocha_elsewhere`
    - ตรวจว่า 41 จังหวัดเป็น `ldd-package` ตามเงื่อนไขเดิม · 36 จังหวัดเป็น `ocha-cod-ab` มี `adm1_pcode` รูป `TH##` ไม่ซ้ำ และ properties มีแค่ 3 ช่อง · ไม่เหลือ `gadm-approx` · เส้น OCHA ทับ GADM ด้วย IoU > 0.8 (กฎจับคู่ของ builder)
    - เทสต์ 053 ล็อก hash `49473e7e…` เป็นค่าคงที่แบบเดียวกับเทสต์ 051
    - เพิ่มเทสต์ 054 (ชุด hash = {ใหม่, `49473e7e…`, sha ของ 053}) และย้ายการตรวจ sha และการไม่มีตัวขึ้นบรรทัดของไฟล์มาไว้ที่ 054
  - `test_ldd_policy_native.py`
    - `GADM_PROVINCE = 'Ranong'` เปลี่ยนเป็น `OCHA_PROVINCE = 'Ranong'` และ fixture `gadm` เปลี่ยนเป็น `ocha` เพราะระนองกลายเป็นเส้น OCHA
    - เทสต์ label เปลี่ยนชื่อเป็น `test_a_province_without_a_package_outline_is_labelled_ocha` คาด `ocha-cod-ab` + `BOUNDARY_APPROXIMATE` (ผ่าน)
    - ไม่ได้ผ่อนเงื่อนไขอื่น
- **ทำไม 2 ตัวนั้นล้ม**
  - ทั้งสองตัวสร้างแปลง `legacy_edge` ห่างเส้นที่ v2 อ่าน 214 ม. แล้วคาดว่าตัวตรวจรุ่นเก่า (GADM + บัฟเฟอร์ 0.002°) ยังรับแปลงนั้น
  - เทสต์อาศัยว่าทั้งสองตัวตรวจใช้เส้นเดียวกัน แต่หลัง 054 ไม่มีจังหวัดไหนที่ v2 ใช้เส้น GADM แล้ว
- **สำรวจจังหวัดแทน** (`scripts/c22-ocha-province-survey.py` `c22-ocha-province-survey.jsonl` ทำแบบ `c17-gadm-province-survey.py` ตั้งค่าในหน่วยความจำ ไม่แก้ไฟล์เทสต์)
  - 18 จังหวัด OCHA ในโซน UTM 47
  - ผ่านครบ 3 เทสต์ **6 จังหวัด:** ชัยภูมิ นราธิวาส พัทลุง ภูเก็ต สุราษฎร์ธานี ตรัง
  - ไม่ผ่าน 12 จังหวัด รวมระนอง
  - 6 จังหวัดนี้ผ่านเพราะจุดขอบที่เทสต์เลือกบังเอิญอยู่ในบัฟเฟอร์ของ GADM ด้วย ไม่ใช่เพราะสองตัวตรวจใช้เส้นเดียวกัน
- **ทางเลือกให้หัวหน้า:**
  - (ก) เลือกจังหวัดหนึ่งใน 6 จังหวัดนี้ แล้วแก้คอมเมนต์ของ 2 เทสต์ให้ตรงความจริง
  - (ข) แยกแปลงทดสอบของตัวตรวจเก่าและ v2 ออกจากกัน ทางนี้เปลี่ยนความหมายของเทสต์
  - (ค) ทางอื่น

## ตรวจกับข้อมูลจริง 36 จังหวัด (ขั้น 8)
- **วิธี:** เรียก `gis_worker.ldd_provider.assess` ของจริงกับ ZIP แพ็กเกจจาก `<gis-w4-ldd>\ldd-77` (`scripts/c22_verify_assess.py`)
  - ไม่ใช่สคริปต์ของ C12 และอ่านไฟล์เส้นเขต `f08e0a55…` ที่ปักไว้ในระบบ
  - ลพบุรีอ่าน ZIP ชั้นในตามชื่อใน c12-verify.csv แบบ C10/C12
  - CRS ใช้ค่าตามคอลัมน์ `source_crs` ของ C12 และ `data_year` ใช้ปีจาก `ldd_upload_report.csv` ของ C10
- **สิ่งที่ปรับต่างจากระบบจริง (ในหน่วยความจำเฉพาะรอบนี้):** ยกขีดจำกัดขนาด `MAX_ZIP_BYTES` / `MAX_EXPANDED_BYTES` / `MAX_MEMBER_BYTES` เป็น 2 GiB, `MAX_FEATURES` เป็น 10^7 และ `MAX_COORDINATES` เป็น 10^9
  - เพราะแพ็กเกจจริงเกือบทุกจังหวัดใหญ่กว่าเพดานอัปโหลด 20 MB / 100,000 แปลง
  - กฎเส้นเขตไม่ได้แตะ
  - รอบแรกตั้งไว้ 10^12 แล้วได้ `NATIVE_MEMORY_LIMIT` เพราะค่านี้ใช้เป็นขนาดของ `read()` ด้วย จึงแก้ให้มีขอบเขต
- **อ่างทองรันก่อน (gate):** OUTSIDE_PROVINCE 77 · ต้องตรวจสอบ 25 · เกินเล็กน้อย 487 · พื้นที่นอกเขต 12,063,151.843 ตร.ม. · ติดธง = **ตรง C12 ทุกค่า**
- อีก 35 จังหวัดรัน 6 กลุ่มพร้อมกันแบบ C12 ทุกกลุ่ม exit 0 และ stderr ว่าง (`c22-verify-run.log`, `c22-verify.jsonl`)
- **`c22-compare.csv`** เทียบรอบ `ocha_25` ของ `c12-verify.csv` ทีละจังหวัด ทั้ง OUTSIDE_PROVINCE, ธง, ต้องตรวจสอบ, เกินเล็กน้อย และพื้นที่นอกเขต (ปัด 3 ตำแหน่ง):
  - **ตรงทุกค่า 35 จังหวัด**
  - **ไม่ตรง 1 จังหวัด: ศรีสะเกษ**
    - C22 ได้ `error_code = ENCODING_UNSPECIFIED`
    - หยุดหลังเช็ก `components` จึงไม่ได้ตรวจเส้นเขตเลย (OUTSIDE_PROVINCE 0, boundary ทั้งหมด 0)
    - C12 ได้ OUTSIDE_PROVINCE 48 · ต้องตรวจสอบ 14 · เกินเล็กน้อย 1,127 · ไม่ติดธง
    - ตามใบงาน **หยุดขั้น 8 ไว้ที่นี่ ไม่ได้หาทางแก้**
    - สาเหตุที่น่าจะเป็น (สันนิษฐาน): รอบนี้ส่ง `encoding: 'auto'` แต่ C12 อ่านแปลงผ่าน fiona โดยไม่ผ่านการตรวจ encoding ของระบบ
  - OUTSIDE_PROVINCE รวม: C12 4,726 · C22 4,678 (ต่างกัน 48 ซึ่งคือศรีสะเกษ) · ไม่ติดธง 29 จังหวัดเท่ากัน

## หลักฐานและการสแกน
- ทุกไฟล์ในโฟลเดอร์นี้แทน path เครื่องด้วย `<green-area-c17>` `<gis-w5-work>` `<gis-w4-ldd>` `<gis-w4-hdx>` `<runtime-c17>` `<home>` `<temp>`
- ไม่ได้เปิดหรือคัดลอกอะไรจาก runtime dir ของ T0 (ใช้ path เป็นอาร์กิวเมนต์อย่างเดียว ได้มาจาก `docker inspect` ของ container db)
- ไม่ได้คัดลอกไฟล์เส้นเขตหรือแพ็กเกจ LDD มาไว้ที่นี่
- สแกนคำลับในไฟล์หลักฐานก่อนรายงาน (ผลอยู่ในข้อความรายงานในแชต)

## ยังไม่ได้ทำ / ยังไม่ได้ตรวจ (อัปเดต 2 ธ.ค.)
- ~~probe และ migrate 054 บน T0~~ ทำแล้ว 1 ธ.ค. · ~~แก้ 2 เทสต์~~ ทำแล้ว (รอบ 2 ใช้นราธิวาส) · ~~ขั้น 8 ของศรีสะเกษ~~ ทำแล้ว · ~~commit, tag C22, push~~ ทำแล้ว 1 ธ.ค. · ~~รันซ้ำหลัง commit~~ รันแล้วรอบ 2
- commit รอบ 2 (แก้จังหวัดในเทสต์) + tag C22-2 และ push: รออนุมัติ
- ยังไม่รู้แน่ว่าเทสต์ไหนทำให้ผลของหัวหน้าต่าง 1 ข้อ (มีแต่ข้อสันนิษฐานด้านบน)
- ยังไม่มีคนอื่นตรวจโค้ด
- ไม่ได้เทียบเส้นที่ลดจุด 25 ม. กับเส้น LDD 41 จังหวัด (C12 ก็ไม่ได้ทำ)
- `ldd_policy.py:105` และคอมเมนต์ในเทสต์ 2 ตัวที่ล้มยังพูดถึง GADM

## ไฟล์ใน `docs/gis/evidence/30_04-chayakorn/c22/`
`c22-summary.md` · `c22.diff` · `c22-compare.csv` · `c22-verify.jsonl` · `c22-verify-run.log` · `c22-ldd41-compare.log` · `c22-build.log` · `c22-build-native.log` · `c22-build-native-report.json` · `c22-docker-vs-native-geom.csv` · `c22-docker-vs-native-geom.log` · `c22-venv-install.log` · `c22-backend.log` · `c22-backend.xml` · `c22-native.log` · `c22-t1-postgres.log` · `c22-t1-gis_t1_upgrade.log` · `c22-t2.log` · `c22-ocha-province-survey.jsonl` ·
`scripts/` (`c22_compare_ldd41.py` `c22_firstdiff.py` `c22_probe_env.py` `c22_run_builder_native.py` `c22_geom_compare.py` `c22-ocha-province-survey.py` `c22_verify_assess.py` `c22_compare.py`)
- สคริปต์ 3 ตัวแรกเขียนกลับจากเนื้อหาเดิม เพราะไฟล์ใน scratchpad ถูกล้างไปตอนข้ามวัน

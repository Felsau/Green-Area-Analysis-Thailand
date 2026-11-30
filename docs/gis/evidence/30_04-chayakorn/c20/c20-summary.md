# C20 — ที่มาของข้อมูลทุกชุดที่ระบบใช้ (สัปดาห์ที่ 5)

- โค้ดที่ตรวจ: `origin/main = ccca287` อ่านด้วย `git show` / `git grep` โดยไม่ checkout (บรานช์ทำงาน `30_04-chayakorn` @ `cd6484b`)
- วันที่ตรวจและเปิดหน้าเว็บ: 2026-11-30
- ไฟล์ในโฟลเดอร์นี้: `c20-data-sources.csv` (หนึ่งแถวต่อชุดข้อมูล) · `c20-sources.csv` (หนึ่งแถวต่อแหล่งอ้างอิง) · `c20-code-search.txt` (คำสั่งค้นและผล)
- งานนี้เป็นหลักฐานอย่างเดียว ไม่ได้แก้โค้ดของระบบ ข้อความในไฟล์นี้เป็นข้อสังเกตจากตัวอักษรในสัญญาอนุญาต ไม่ใช่ความเห็นทางกฎหมาย

## 1. จำนวนชุดข้อมูล

พบ **22 ชุดข้อมูล** (ดู `c20-data-sources.csv`) แยกตามบทบาท:

- ภาพดาวเทียมและ raster บน Earth Engine (8): Sentinel-2 SR Harmonized ร่วมกับ Cloud Score+ [S01][S02], Landsat 8 [S03], Landsat 9 [S04], Dynamic World [S05], ESA WorldCover v200 [S06], WorldPop 100m [S07], SRTM 30m [S08], WorldClim BIO (ใช้ในสคริปต์ prototype อย่างเดียว) [S10]
- เขตการปกครองและชื่อ (4): GADM 4.1 ระดับจังหวัด [S11], GADM 4.1 ระดับอำเภอ [S11], ชื่ออำเภอภาษาไทยจาก kongvut [S12], FAO GAUL 2015 (เป็นทางสำรองในสคริปต์ครั้งเดียว) [S09]
- ข้อมูลในตาราง/ราชการ (2): `province_population`, LDD การใช้ที่ดิน กทม. 2566 [S19]
- บัญชีพันธุ์ไม้ (5): `tree_species.json`, BGCI GlobalTreeSearch [S18], Kew WCVP [S16], GBIF Backbone [S17], GBIF Occurrence
- แผนที่ฐาน (3): CARTO [S14], OpenStreetMap [S13], Esri World Imagery [S15]

แถว Sentinel-2 กับ Cloud Score+ รวมเป็นแถวเดียวตามโจทย์ ส่วน Landsat 8 และ 9 แยกเป็นสองแถว

### ชุดที่สัญญาอนุญาตยังไม่มีหลักฐาน

- `province_population`: ไม่รู้ว่าข้อมูลมาจากแหล่งไหน จึงยังหาสัญญาอนุญาตไม่ได้ (รายละเอียดอยู่ในข้อ 3)
- GBIF Occurrence Search API: หน้า `gbif.org/terms` ขึ้นหน้าตรวจ bot (HTTP 403) จึงไม่ได้อ่าน
- CARTO และ Esri: มีหลักฐานเรื่องการให้เครดิต [S14] และชื่อสัญญา [S15] แต่ยังไม่ได้เปิดข้อความเต็มของ CARTO Basemaps Terms และ Esri Master License Agreement จึงยังไม่รู้เงื่อนไขการใช้ฟรีหรือเชิงพาณิชย์
- Copernicus Sentinel: หน้า catalog บอกแค่ว่าใช้ "Copernicus Sentinel Data Terms and Conditions" [S01] ยังไม่ได้เปิดข้อความเต็ม
- kongvut: ได้หลักฐาน license ปัจจุบันแล้ว แต่ขัดกับคอมเมนต์ในโค้ด (ดูข้อ 2)

## 2. เงื่อนไขที่อาจกระทบการเปิดเว็บสาธารณะ (ข้อสังเกตจากข้อความในสัญญา)

**ไฟล์ใน repo ที่ผู้ใช้ดาวน์โหลดได้โดยตรง** (อยู่ใน `green-area-frontend/public/` ซึ่งจะถูก copy ไปไว้ใน build และ browser เรียกผ่าน `fetch`):

| ไฟล์ | ที่มาของข้อมูล | เรียกที่ |
|---|---|---|
| `green-area-frontend/public/thailand.json` (77 features, `gadm41_THA_1`) | GADM 4.1 ระดับ 1 | `src/App.js:54` |
| `green-area-frontend/public/thailand_districts.json` (928 features) | GADM 4.1 ระดับ 2 + `name_th` จาก kongvut | `src/hooks/useDistrictData.js:30` |

สำเนาใน `green-area-backend/data/` เป็น blob เดียวกัน (thailand.json `80edc0c`, districts `d46b6b2`)

ข้อสังเกตแต่ละชุด:

1. **GADM**: สัญญาเขียนว่า "Redistribution or commercial use is not allowed without prior permission." [S11] ทั้งสองไฟล์ข้างบนเป็นข้อมูล GADM ที่เว็บสาธารณะส่งให้ browser ของผู้ใช้ทั้งไฟล์ ข้อความนี้จึงเกี่ยวกับการแจกจ่ายต่อโดยตรง ในโค้ดเขียนสรุปไว้ว่า "GADM academic" (`AboutModal.js:77`, `legalContent.js:68`) แต่ไม่ได้พูดถึงเงื่อนไขเรื่องการแจกจ่ายต่อ
2. **LDD การใช้ที่ดิน**: หน้า lddcatalog ของชุด "ข้อมูลการใช้ที่ดิน" (`ldd_21_01`) ระบุว่า "Creative Commons Attribution Non-Commercial No-Derivs" [S19] ซึ่งมีเงื่อนไขห้ามใช้เชิงพาณิชย์และห้ามดัดแปลง ระบบนำ polygon ไป rasterize แล้วจัดกลุ่มเป็น 5 ประเภท (`ldd.py:38-41`) ควรพิจารณาว่าขั้นตอนนี้เข้าข่าย "ดัดแปลง" หรือไม่ ข้อจำกัด: หน้า catalog นี้เป็นชุดการใช้ที่ดินทั้งประเทศ และยังไม่ได้ยืนยันว่าไฟล์ `Landuse_Bangkok_2566_.zip` ที่ทีมใช้มาจาก resource ของหน้านี้ ไฟล์ shapefile ไม่ได้อยู่ใน repo และ provider นี้เปิดเฉพาะเมื่อตั้ง env `LDD_LANDUSE_ASSET`
3. **BGCI GlobalTreeSearch**: หน้าเว็บเขียนว่า "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0" และระบุด้วยว่าข้อมูลอยู่ภายใต้ BGCI data agreement [S18] ผลตรวจจาก BGCI ถูกเก็บใน `tree_species.json` และส่งกลับไปกับคำตอบ API (`species.py:62`) ข้อจำกัด: ไม่แน่ใจว่าคำว่า "This work" ครอบคลุมข้อมูลจาก API `data.bgci.org` ด้วยหรือไม่ และยังไม่ได้เปิดอ่าน data agreement
4. **FAO GAUL**: อนุญาตให้ใช้ "solely for non-commercial purposes" [S09] ชุดนี้เป็นแค่ทางสำรองของ `generate_districts.py` และไฟล์อำเภอปัจจุบันมี 928 features ซึ่งตรงกับ GADM ไม่ใช่ GAUL ที่มี 813 (เป็นการอนุมาน)
5. **WorldClim**: CC-BY-SA-4.0 [S10] ซึ่งมีเงื่อนไข share-alike แต่ใช้เฉพาะใน `prototype_species_envelope.py` ไม่พบการเรียกจาก router
6. **Dynamic World**: CC-BY 4.0 พร้อมข้อความเครดิตที่ต้องใส่ [S05] แต่รายการ `DATASETS` ใน `AboutModal.js:6-14` ไม่มี Dynamic World (ยังไม่ได้ตรวจหน้าอื่นของเว็บ)
7. **kongvut**: คอมเมนต์ในโค้ดเขียนว่า "(CC0)" (`add_district_th_names.py:5`) แต่ LICENSE ของ repo ที่เปิดวันนี้เป็น "MIT License" [S12] ซึ่งต้องคงข้อความลิขสิทธิ์และ permission notice ไว้ ยังไม่แน่ใจว่าตอนที่ดึงข้อมูลมาใช้ license อะไร และชื่อไทยชุดนี้อยู่ใน `public/thailand_districts.json` ที่ผู้ใช้ดาวน์โหลดได้
8. **OSM**: ODbL ซึ่งต้องให้เครดิต และงานที่ดัดแปลงต้องใช้ license เดียวกัน [S13] ระบบใช้ผ่าน tile ของ CARTO ไม่ได้แจกจ่ายข้อมูล OSM เอง
9. **ชุดที่เงื่อนไขไม่จำกัดเชิงพาณิชย์**: Landsat 8/9 เป็น public domain [S03][S04] ส่วน WorldPop, WorldCover, Cloud Score+, WCVP และ GBIF Backbone เป็น CC BY 4.0 [S07][S06][S02][S16][S17] ทุกชุดในกลุ่มนี้ต้องให้เครดิต

## 3. province_population

- **migration ที่สร้างตาราง**: `green-area-backend/migrations/000_initial_schema.sql:150` มีคอลัมน์ `province, year, population` และ `UNIQUE(province, year)`; constraint และ index เพิ่มใน `002_constraints_and_cache_meta.sql:62,99,123` ส่วน RLS อยู่ใน `018_enable_rls.sql:35`
- **สคริปต์หรือไฟล์ที่ใส่ข้อมูล**: ไม่พบใน repo ที่ ccca287 ค้นทั้ง repo ด้วย `git grep -i province_population ccca287` และค้นคำว่า `insert into province_population`, `seed_population`, `.csv`, `dopa`, `stat.bora` แล้วไม่พบ INSERT หรือไฟล์ seed ระบบอ่านอย่างเดียวผ่าน `get_population()` (`dependencies.py:302-325`)
- **คอมเมนต์และ URL**: ไม่มี URL แหล่งข้อมูล ส่วนคอมเมนต์ที่มีอยู่ขัดกันเอง
  - `000_initial_schema.sql:149` เขียนว่า "โหลด CSV จาก worldbank/census ใส่ก่อนใช้งาน"
  - `green-area-frontend/src/utils/reportPdf/sections.js:24,27` และ `REQUIREMENTS.md:172-173` เขียนว่า "ทะเบียนราษฎร์/census" และ "seed table ปีเดียว"
- **ปีของข้อมูล**: ไม่แน่ใจ โค้ดไม่ได้กำหนดปีไว้ ถ้าไม่มีปีที่ขอ `get_population()` จะใช้ปีล่าสุดที่มีในตารางแทน
- **ค่า 10,723,900 ของกรุงเทพฯ (จาก C19)**: ไม่แน่ใจว่าเป็นประชากรตามทะเบียนราษฎร์หรือประชากรรวมประชากรแฝง ที่มาในโค้ดบอกไม่ได้ เพราะคอมเมนต์ระบุแหล่งไว้สองแบบที่ไม่ตรงกัน และไม่มีไฟล์ต้นทาง
- สัญญาอนุญาตของชุดนี้: ยังไม่มีหลักฐาน

## 5. ชุดข้อมูลบน gis-unlock ที่ยังไม่อยู่ใน main (นอกขอบเขตตาราง)

ตรวจด้วย `git ls-tree` (คำสั่งและผลอยู่ท้าย `c20-code-search.txt`): `origin/main` (`ccca287`) ไม่มีโฟลเดอร์ `green-area-backend/gis_worker/` (0 ไฟล์) ส่วน commit `7501cc8` (อยู่ใน `origin/gis-unlock`) มีไฟล์ข้อมูล 4 ไฟล์ จึงไม่ได้ใส่เป็นแถวใน `c20-data-sources.csv`

- `gis_worker/province_boundaries.json`: เป็น blob เดียวกับ `thailand.json` (`80edc0c`, `gadm41_THA_1`) คือ GADM 4.1 ระดับจังหวัด ใช้สัญญาเดียวกับ [S11]
- `gis_worker/province_boundaries_ldd.json` (77 features): field `source` ระบุว่า 24 จังหวัดเป็น `ldd-package` คือชั้นขอบเขตจังหวัดที่มากับแพ็กเกจการใช้ที่ดิน LDD ของจังหวัดนั้น ส่วนอีก 53 จังหวัดเป็น `gadm-approx` คือ GADM 4.1 ที่ simplify แล้ว ส่วน LDD เป็นข้อมูลชุดเดียวกับ [S19] แต่ยังไม่ได้ยืนยันว่าดาวน์โหลดมาจาก resource ไหน ส่วน GADM ใช้สัญญาเดียวกับ [S11] รุ่นที่มี LDD 41 จังหวัดและ GADM 36 จังหวัด (sha256 49473e7e…, งาน C7) อยู่บนบรานช์ 23_27-chayakorn-c17
ซึ่งยังไม่ได้รวมเข้า gis-unlock และงาน C22 จะเปลี่ยน 36 จังหวัดนั้นเป็น OCHA COD-AB [S20]
- `gis_worker/ldd_codes.json` และ `ldd_codes_v2.json`: ตารางรหัสการใช้ที่ดินของ LDD โดย `legend_source` ของ v2 ระบุว่ามาจาก LDD LUCODE.xls และ legend กทม. 2566 จัดเป็นข้อมูล LDD ชุดเดียวกับ [S19] แต่ยังไม่ได้ยืนยันว่ามาจาก resource ไหน
- เส้นเขต OCHA COD-AB ที่งาน C22 จะนำเข้า ยังไม่มีในทั้งสอง commit: ค้นด้วย `git grep -i -E 'ocha|cod-ab|humdata'` แล้วเจอแค่ข้อความที่บังเอิญมีตัวอักษรชุดนี้ เช่นชื่ออำเภอ KoChang และ hash ใน package-lock.json หน้า HDX ระบุ Source เป็น Royal Thai Survey Department และช่อง License เป็น "Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO)" [S20]

## 6. สิ่งที่ยังไม่ได้ตรวจ

- ข้อความเต็มของ Copernicus Sentinel Data Terms and Conditions, CARTO Basemaps Terms, Esri Master License Agreement, BGCI data agreement, GBIF terms of use (ติด bot check) และ GAUL Data License
- ประวัติไฟล์ LICENSE ของ kongvut/thai-province-data (ตอนดึงข้อมูลเป็น CC0 หรือ MIT)
- ไฟล์ LDD ที่ทีมใช้ (`Landuse_Bangkok_2566_.zip`) มาจาก resource ไหนของ LDD และมีเงื่อนไขแนบมากับไฟล์หรือไม่
- ข้อมูลจริงในตาราง `province_population` บน Supabase (ปี แหล่ง จำนวนแถว) ซึ่งงานนี้ไม่ได้ query ฐานข้อมูล
- ค่า `WORLDPOP_YEAR` และ `LDD_LANDUSE_ASSET` ที่ตั้งจริงบนระบบ deployed (ดูแค่ค่าเริ่มต้นในโค้ด)
- หน้าเว็บที่ deploy แล้วแสดงเครดิตของแต่ละชุดครบหรือไม่ (ดูแค่โค้ด `AboutModal.js`, `Landing.js`, `legalContent.js`)
- ไฟล์ทดสอบ (`tests/`, `*.test.js`) ไม่ได้รวมในการค้น
- ช่อง `opened_by_human` ใน `c20-sources.csv` ยังว่าง รอชยากรเปิดตรวจเอง

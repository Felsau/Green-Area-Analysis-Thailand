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

1. **เส้นเขตจากแพ็กเกจ LDD (ldd-package 41 จังหวัด)**: เมทาดาทาของชั้นขอบเขตในแพ็กเกจ LDD ระบุ useLimit "สงวนลิขสิทธิ์ โดยกรมการปกครอง กระทรวงมหาดไทย Copyright © All Rights Reserved by Department of Provincial Administration (DOPA)" (พบใน `.shp.xml` ของชั้น `_Amp` `_Pro` `_Tam` 83 ไฟล์ใน 77 แพ็กเกจ · ดูรอบ 2 ข้อ c) เส้น 41 จังหวัดที่เป็น `ldd-package` ใน `green-area-backend/gis_worker/province_boundaries_ldd.json` สร้างจากชั้นจังหวัดในแพ็กเกจ (`dev/gis_local/build_ldd_boundaries.py:83-85` เลือกชั้น `*_pro.shp` หรือ `prov_*`) · จับคู่ทั้ง 41 ด้วย `package_sha256` และ `shp_sha256` ของแต่ละ feature แล้ว (`c20-ldd41-uselimit.log`): **27 จังหวัด** มาจากชั้น `<จังหวัด>_Pro.shp` ที่มีข้อความสงวนลิขสิทธิ์ของกรมการปกครองนี้ ส่วน **14 จังหวัด** (Chiang Rai, Lampang, Lamphun, Mae Hong Son, Nakhon Sawan, Phetchabun, Phichit, Phitsanulok, Phrae, Sing Buri, Sukhothai, Tak, Uthai Thani, Uttaradit) มาจากชั้น `prov_<จังหวัด>.shp` ซึ่ง `.shp.xml` ไม่มี useLimit (ไม่มีข้อความเรื่องสิทธิ์ในเมทาดาทา ไม่ได้แปลว่าไม่มีลิขสิทธิ์) · asset นี้ใช้ในตัวตรวจไฟล์ของ backend (`ldd_provider.py`) และ migration 051/053/054 · `git grep` ใน clone c17 ไม่พบการอ้างชื่อไฟล์นี้จาก `green-area-frontend` และไม่มีไฟล์นี้ใน `public/` (ยังไม่ได้ตรวจว่ามี endpoint ไหนส่งเนื้อหาไปเบราว์เซอร์ทางอ้อม)
2. **GADM**: สัญญาเขียนว่า "Redistribution or commercial use is not allowed without prior permission." [S11] ทั้งสองไฟล์ข้างบนเป็นข้อมูล GADM ที่เว็บสาธารณะส่งให้ browser ของผู้ใช้ทั้งไฟล์ ข้อความนี้จึงเกี่ยวกับการแจกจ่ายต่อโดยตรง ในโค้ดเขียนสรุปไว้ว่า "GADM academic" (`AboutModal.js:77`, `legalContent.js:68`) แต่ไม่ได้พูดถึงเงื่อนไขเรื่องการแจกจ่ายต่อ
3. **LDD การใช้ที่ดิน**: หน้า lddcatalog ของชุด "ข้อมูลการใช้ที่ดิน" (`ldd_21_01`) ระบุว่า "Creative Commons Attribution Non-Commercial No-Derivs" [S19] ซึ่งมีเงื่อนไขห้ามใช้เชิงพาณิชย์และห้ามดัดแปลง ระบบนำ polygon ไป rasterize แล้วจัดกลุ่มเป็น 5 ประเภท (`ldd.py:38-41`) ควรพิจารณาว่าขั้นตอนนี้เข้าข่าย "ดัดแปลง" หรือไม่ ข้อจำกัด: หน้า catalog นี้เป็นชุดการใช้ที่ดินทั้งประเทศ และยังไม่ได้ยืนยันว่าไฟล์ `Landuse_Bangkok_2566_.zip` ที่ทีมใช้มาจาก resource ของหน้านี้ ไฟล์ shapefile ไม่ได้อยู่ใน repo และ provider นี้เปิดเฉพาะเมื่อตั้ง env `LDD_LANDUSE_ASSET`
4. **BGCI GlobalTreeSearch**: หน้าเว็บเขียนว่า "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0" และระบุด้วยว่าข้อมูลอยู่ภายใต้ BGCI data agreement [S18] ผลตรวจจาก BGCI ถูกเก็บใน `tree_species.json` และส่งกลับไปกับคำตอบ API (`species.py:62`) ข้อจำกัด: ไม่แน่ใจว่าคำว่า "This work" ครอบคลุมข้อมูลจาก API `data.bgci.org` ด้วยหรือไม่ และยังไม่ได้เปิดอ่าน data agreement
5. **FAO GAUL**: อนุญาตให้ใช้ "solely for non-commercial purposes" [S09] ชุดนี้เป็นแค่ทางสำรองของ `generate_districts.py` และไฟล์อำเภอปัจจุบันมี 928 features ซึ่งตรงกับ GADM ไม่ใช่ GAUL ที่มี 813 (เป็นการอนุมาน)
6. **WorldClim**: CC-BY-SA-4.0 [S10] ซึ่งมีเงื่อนไข share-alike แต่ใช้เฉพาะใน `prototype_species_envelope.py` ไม่พบการเรียกจาก router
7. **Dynamic World**: CC-BY 4.0 พร้อมข้อความเครดิตที่ต้องใส่ [S05] แต่รายการ `DATASETS` ใน `AboutModal.js:6-14` ไม่มี Dynamic World (ยังไม่ได้ตรวจหน้าอื่นของเว็บ)
8. **kongvut**: คอมเมนต์ในโค้ดเขียนว่า "(CC0)" (`add_district_th_names.py:5`) แต่ LICENSE ของ repo ที่เปิดวันนี้เป็น "MIT License" [S12] ซึ่งต้องคงข้อความลิขสิทธิ์และ permission notice ไว้ ยังไม่แน่ใจว่าตอนที่ดึงข้อมูลมาใช้ license อะไร และชื่อไทยชุดนี้อยู่ใน `public/thailand_districts.json` ที่ผู้ใช้ดาวน์โหลดได้
9. **OSM**: ODbL ซึ่งต้องให้เครดิต และงานที่ดัดแปลงต้องใช้ license เดียวกัน [S13] ระบบใช้ผ่าน tile ของ CARTO ไม่ได้แจกจ่ายข้อมูล OSM เอง
10. **ชุดที่เงื่อนไขไม่จำกัดเชิงพาณิชย์**: Landsat 8/9 เป็น public domain [S03][S04] ส่วน WorldPop, WorldCover, Cloud Score+, WCVP และ GBIF Backbone เป็น CC BY 4.0 [S07][S06][S02][S16][S17] ทุกชุดในกลุ่มนี้ต้องให้เครดิต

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
- ช่อง `opened_by_human` ใน `c20-sources.csv`: ชยากรเปิดตรวจแล้ว เติม yes ครบ (S01–S20 ที่ `0689d47` · S21–S35 ที่ `034b177`)

## รอบ 2 (2 ธ.ค. 2569) · ข้อสังเกตจากข้อความในสัญญา (ไม่ใช่ข้อสรุปเชิงกฎหมาย)
`opened_by_human` ของ S01–S20 **เติม yes แล้วตั้งแต่ commit `0689d47`** (tag C20 · ยืนยันด้วย `git show`) · แถวใหม่ S21–S35 ผู้ใช้เปิดตรวจแล้ว เติม yes ตั้งแต่ commit `034b177` (tag C20-2)

วิธี: agy ดาวน์โหลดหน้าเว็บ/PDF และคัดข้อความ · Claude ตรวจทุกข้อความกับไฟล์ที่บันทึก (แปลง HTML/PDF เป็นข้อความแล้วค้น) · ข้อความที่ agy จัดรูปใหม่ (ใส่ `:` หรือ `|`) ใช้ข้อความตรงจากหน้าแทน · ไฟล์ต้นทางเก็บที่ `<gis-w5-work>\r2\c20-research\` (ไม่ commit) sha256:
`copernicus_sentinel_legal_notice.pdf` fa2955ff… · `carto_basemaps_terms.html` 20a7d094… · `esri_ma_full.pdf` 56b6c997… · `bgci_terms_and_conditions.html` a5cb8049… · `fao_gaul_license.pdf` f323939c… · `gadm_license.html` 6f3197ff… · `cc_by_30_igo_legalcode.html` 2eb57684… · `ldd_policy_1.html` 7809a52f… · `ldd_catalog_ldd_21_01_api.json` 75ffa4ab… · `ldd_tswc_index_lu.html` 6ef82671… · `kongvut_license_33672ee.txt` dd34a629…

### a. ข้อความเต็มของสัญญา 5 ฉบับ (+GBIF)
| ชุด | แหล่ง | ข้อสังเกต |
|---|---|---|
| Copernicus Sentinel | S21 S22 | ให้ใช้ได้ "free, full and open" และเมื่อเผยแพร่ต่อต้องแจ้งที่มาด้วยข้อความ 'Copernicus Sentinel data [Year]' (S22) |
| CARTO Basemaps | S23 S24 S25 | แยก "Commercial Use" กับ "Non-Commercial Use" (S23) · ห้ามแจกจ่ายต่อ map tiles เป็น tiles หรือข้อมูล (S24) · ต้องให้เครดิตทั้ง OpenStreetMap และ CARTO (S25) |
| Esri MLA | S26 S27 | ผู้ใช้นิรนามเข้าถึงได้ผ่าน Value-Added Application เท่านั้น (S26) · ข้อ 3.3 ห้ามนำ Data ไปเสนอผ่านหรือแทนบุคคลที่สาม (S27) |
| BGCI data agreement | S28 | ผู้ใช้ข้อมูลตกลงใช้เพื่อ "scholarly, educational, conservation, or research purposes" |
| FAO GAUL 2015 | S29 S30 | ใช้ได้ "solely for your own non-commercial purposes" (S29) และต้องใส่ข้อความเครดิตกับงานดัดแปลงที่เผยแพร่ (S30) |
| GBIF data user agreement | — | **ยังไม่มีหลักฐาน** · `gbif.org/terms/data-user` และ `gbif.org/terms` ตอบ HTTP 403 ทั้ง urllib และ curl (`c20-research-search-log.md`) |

### b. เส้นเขต 3 แบบ: `c20-boundary-licences.csv`
- GADM 4.1: ข้อความห้าม "Redistribution" แบบทั่วไป ไม่พูดถึงเส้นลดจุดหรือการส่งให้เบราว์เซอร์
- OCHA COD-AB (CC BY-IGO 3.0): นิยาม Adaptation รวม "any alterations and arrangements of any kind" และอนุญาตแจกจ่าย Adaptation เมื่อระบุว่ามีการเปลี่ยนแปลง (ใกล้กรณีเรามากที่สุด แต่ไม่ได้พูดถึงการลดจุดโดยตรง)
- LDD: catalog ระบุ "Creative Commons Attribution Non-Commercial No-Derivs" (ไม่ระบุเวอร์ชัน) · นโยบายเว็บไซต์ข้อ 2.2/3.5 ห้ามแก้ไข สร้างผลงานต่อเนื่อง ทำซ้ำ เว้นแต่ได้รับอนุญาต · ไม่ได้พูดถึงกรณีแบบเรา
- ไม่ตอบว่าใช้ได้หรือไม่ได้ตามที่สั่ง

### c. ไฟล์ LDD ของทีมมาจากหน้าไหน
- หน้า catalog `ldd_21_01` มี resource SHP ที่ชี้ไป `https://tswc.ldd.go.th/DownloadGIS/Index_Lu.html` (S34) · หน้านั้นมีลิงก์ ZIP 78 ลิงก์ (`web_LU/DataLu/{C,E,N,NE,S}/Landuse_<ตัวย่อ>.zip`) และไม่มีข้อความสัญญาบนหน้า
- **ยังไม่มีหลักฐาน** ว่าไฟล์ของทีมมาจากหน้านี้:
  - ชื่อไม่ตรง (ทีม `Landuse_Bangkok_2566_.zip` · หน้า `Landuse_bkk.zip`) · ไม่มีชื่อใดใน 77 ไฟล์ของทีมตรงกับลิงก์บนหน้า
  - ขนาดจาก HEAD request (ไม่ได้ดาวน์โหลด) ไม่ตรง: กทม. 5,435,221 vs ของทีม 5,515,403 · นครราชสีมา 129,233,635 vs 128,117,480 · หนองบัวลำภู 29,499,744 vs 29,326,305 · นนทบุรี 3,075,562 vs 3,071,244 (Last-Modified ฝั่ง LDD: 23 พ.ค. 2024 / 23 ม.ค. 2026) · ใกล้กันแต่ไม่ใช่ไฟล์เดียวกันทุกไบต์ (อาจถูกบีบอัดใหม่หรือเป็นคนละรุ่น: ข้อสันนิษฐาน)
- เมทาดาทาในแพ็กเกจ (สแกน 77 ZIP · ไม่คัดลอกข้อมูล LDD):
  - ชั้น LU (`LU_*.shp.xml`) 73 ไฟล์: **ไม่มี** `useLimit`
  - ชั้นขอบเขต (`_Amp` `_Pro` `_Tam`) 83 ไฟล์: `useLimit` = "สงวนลิขสิทธิ์ โดยกรมการปกครอง กระทรวงมหาดไทย Copyright © All Rights Reserved by Department of Provincial Administration (DOPA)"
  - ReadMe PDF 36 ไฟล์ (`ReadMe_ปี62-64_Zone-47.pdf` ฯลฯ): แปลงเป็นข้อความแล้วไม่พบ URL หรือข้อความสัญญา (PDF ภาษาไทยบางไฟล์อาจแปลงข้อความไม่ได้ ยังไม่ได้เปิดดูด้วยตา)
- ผลต่อ C21: เพราะชั้นขอบเขตในแพ็กเกจระบุสงวนลิขสิทธิ์ของกรมการปกครอง C21 รอบ 2 จึงใช้เส้นตำบลของ OCHA (CC BY-IGO) แทน

### d. kongvut/thai-province-data (S35)
- ไฟล์ LICENSE มี commit เดียว `33672ee` 2025-09-20T14:58:56Z "📝 feat: add content LICENSE" = **MIT License** · ก่อนหน้านั้นไม่มีไฟล์ LICENSE (repo สร้าง 2020-08-10) · ไม่เคยเป็น CC0 (ตรวจซ้ำเองด้วย `gh api repos/kongvut/thai-province-data/commits?path=LICENSE` และ README ทุก commit ที่ดึงได้: พบแต่ badge "License: MIT")
- โปรเจกต์เราเพิ่ม `add_district_th_names.py` ครั้งแรก `0f110a6` 2026-06-04 ซึ่งหลังจากมี LICENSE แบบ MIT แล้ว · คอมเมนต์ "(CC0)" ในไฟล์นั้นจึงไม่ตรงกับ LICENSE ของ repo ต้นทาง ณ วันที่ดึง (ข้อสังเกต)

### e. เครดิต Dynamic World ที่ต้องเพิ่ม (ไม่ได้แก้ `AboutModal.js` เพราะรัชชานนท์แก้อยู่)
- ข้อความที่หน้า catalog กำหนด (S05): "This dataset is produced for the Dynamic World Project by Google in partnership with National Geographic Society and the World Resources Institute." · สัญญา CC-BY 4.0
- เสนอให้เพิ่มเป็นรายการใน `DATASETS` ของ `AboutModal.js` พร้อมข้อความเครดิตนี้ตรงตัว (ให้ผู้แก้ไฟล์ตัดสิน)

### ไฟล์รอบ 2
`c20-sources.csv` (เพิ่ม S21–S35) · `c20-boundary-licences.csv` · `c20-summary.md` · `c20-research-search-log.md`

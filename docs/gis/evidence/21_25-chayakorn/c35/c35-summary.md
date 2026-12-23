# C35: รวมงาน GIS เข้ากับ main ระดับ 1 (GIS ปิด)

ทำข้อ 1–8 ของใบงานสัปดาห์ที่ 8 เมื่อ 21 ธ.ค. 2569 · ข้อ 9 (push, Draft PR, tag) อยู่หัวข้อ 9 · **ยังไม่ merge เข้า main** · GIS ยังปิดบนเว็บจริง

| | |
|---|---|
| บรานช์ | `21_25-chayakorn-merge` (สร้างด้วย `--no-track` ไม่ผูก upstream) |
| merge commit | `98379847dc25cfedcea8606950b365c8b819cc45` |
| parent | main `6fda73c` + `07_11-chayakorn-c25` `a33612f` |
| ขนาดเทียบ main | 506 ไฟล์, +71,959 / −71 บรรทัด |

ผลรวม: conflict 8 ไฟล์ตรงกับตารางใบงาน · 4 จาก 5 เทสต์ผ่านทันที · pytest ล้ม 2 ข้อเพราะ CRLF บน Windows (c25 ล้ม 2 ข้อเดียวกันก่อน merge) แต่รันซ้ำกับไฟล์ LF แบบ CI แล้วผ่านทั้งคู่

**รอบสอง 22 ธ.ค. (C35-2):** main ขยับเป็น `4454304` จึงรวมอีกรอบและแก้เทสต์ 1 commit ปลายบรานช์ตอนนี้คือ `3c48874` · ดูหัวข้อ 10 · หัวข้อ 1–9 เป็นผลของรอบแรก (`9837984`)

## 1. ตัวเลขเทียบกับของหัวหน้า (20 ธ.ค.)

ตรงทุกแถว · คำสั่งและผลดิบอยู่ใน `logs/c35-numbers.txt`

| รายการ | หัวหน้า | วัดได้ 21 ธ.ค. |
|---|---|---|
| origin/main | 6fda73c | 6fda73c |
| origin/gis-unlock | 44b7f82 | 44b7f82 |
| c25 เทียบ gis-unlock | นำ 34 ตาม 0 | นำ 34 ตาม 0 |
| จุดแยก | a2d9dbb (5 ธ.ค.) | a2d9dbb |
| commit ของ main หลังจุดแยก | 18 | 18 |
| gis-unlock | 97 commit, 487 ไฟล์, 28 migration (027–054) | เท่ากัน |
| c25 | 131 commit, 507 ไฟล์, 31 migration (027–057) | เท่ากัน |
| migration สุดท้ายบน main | 026 | 026 |
| เลข 058 | ว่าง | ว่างทั้ง main, gis-unlock, c25, ldd-recommend |

## 2. ผลตรวจข้อ 2

- `git rev-list --count origin/07_11-chayakorn-c25..origin/gis-unlock` = **0** แปลว่า c25 มีงานของ gis-unlock ครบ จึง merge c25 ที่เดียว
- c25 ในเครื่องตรงกับ origin: commit ที่ยังไม่ push 0, ตามหลัง 0
- git ในเครื่อง 2.50.0 (ใบงานต้องการ 2.38 ขึ้นไป)

## 3. Conflict ทีละไฟล์

ลอง merge ก่อนโดยไม่แตะไฟล์ (`logs/c35-dryrun.txt`): 8 ไฟล์ ตรงตาราง ไม่ขาด ไม่เกิน

| ไฟล์ | แก้อย่างไร |
|---|---|
| `green-area-backend/.env.example` | ของ main ทั้งหมด แล้วต่อด้วยบล็อก `GIS_*` ทุกบรรทัดเป็นคอมเมนต์ |
| `green-area-frontend/.env.example` | ของ main ทั้งหมด แล้วต่อด้วยบล็อก `VITE_GIS_*` ทุกบรรทัดเป็นคอมเมนต์ |
| `green-area-backend/main.py` | `app = FastAPI(**_docs)` ของ main (ปิด /docs บน production) แล้วต่อด้วย GIS runtime และ `mount_gis` |
| `Dashboard.js` | แผนที่แบนและปีเริ่มต้นของ main · คลิกแผนที่ถูกปิดเฉพาะโหมด Published · `onMouseLeave` ของฝั่ง GIS ทำงานเฉพาะเมื่อเปิด GIS (ดูหมายเหตุ) |
| `Sidebar.js` | ตัวเลือกปีและ `yearLabel` ของ main + ส่วน Published ของ GIS |
| `LandusePanel.js` | ตัวเลือกปีและ `yearLabel` ของ main + ส่วน Published LDD ของ GIS |
| `useLanduseData.js` | ปีเริ่มต้น `LATEST_FULL_YEAR` ของ main · แหล่งเริ่มต้นยังเป็น `dynamic_world` |
| `districtLayers.js` | ใช้ไฟล์ของ main ทั้งไฟล์ ป้ายชื่ออำเภอยังอยู่ |

หมายเหตุ 2 เรื่องที่ใบงานไม่ได้เขียนไว้:

1. **`onMouseLeave` ใน Dashboard.js**: ฝั่ง GIS เพิ่มให้ซ่อน tooltip เมื่อเมาส์ออกจากแผนที่ ถ้าปล่อยไว้จะเปลี่ยนพฤติกรรมตอน GIS ปิด จึงให้ทำงานเฉพาะเมื่อ `gisConfigured()` เป็นจริง
2. **`districtLayers.test.js`** (ไม่ conflict แต่ขัดกับ main): เทสต์ "no persistent district label layer" ตรวจว่าต้องไม่มีป้าย เพราะฝั่ง GIS เคยถอดป้ายออก เว็บจริงยังมีป้าย จึงแก้ให้ตรวจพฤติกรรมของ main: ไม่มีป้ายที่ zoom 6, มีป้ายที่ zoom 7, 12, 18 และเพิ่มข้อที่ตรวจว่าป้ายที่ทับกันถูกซ่อนโดยอำเภอที่เลือกยังมีป้าย เทสต์อื่นในไฟล์คงเดิม

ปลายบรรทัด (`logs/c35-eol.txt`): ไฟล์ conflict ทั้ง 8 และไฟล์เทสต์เป็น `i/lf` · `git diff --check` ว่าง · ไม่มีไฟล์ใดเปลี่ยนทั้งไฟล์

## 4. ผลเทสต์ 5 อย่าง × 3 รอบ

| เทสต์ (คำสั่งเดียวกับ CI) | main `6fda73c` | c25 `a33612f` | merge `9837984` |
|---|---|---|---|
| `ruff check .` | ผ่าน | ผ่าน | ผ่าน |
| `pytest tests/ -v` (CRLF) | 708 ผ่าน | 2,322 ผ่าน, 81 ข้าม, **2 ล้ม** | 2,358 ผ่าน, 81 ข้าม, **2 ล้ม** |
| `pytest tests/ -v` (LF รอบสอง) | ไม่ต้องรัน | 2,324 ผ่าน, 81 ข้าม, **0 ล้ม** | 2,360 ผ่าน, 81 ข้าม, **0 ล้ม** |
| `npx vitest run` | 298 ผ่าน | 500 ผ่าน | 526 ผ่าน |
| `npx eslint src --max-warnings 0` | ผ่าน | ผ่าน | ผ่าน |
| `npm run build` | ผ่าน | ผ่าน | ผ่าน |

- main กับ c25 รันใน worktree แยก `wt-main`, `wt-c25` · merge รันใน `wt-merge` ที่ commit เดียวกับบรานช์ เพราะ `node_modules` ใน `green-area-c17` เป็น junction · ทั้งสามใช้ `npm ci` ของตัวเอง
- log: `logs/c35-<รอบ>-<เทสต์>.log` หัวไฟล์มีคำสั่ง, cwd, HEAD, รุ่น Python และ Node

**2 ข้อที่ล้ม**: `test_source_integrity.py::test_v2_binding_ignores_comments_docstrings_and_unrelated_code` กรณี `gee_utils.py` และ `routers/lst.py` เทสต์แทนที่ข้อความที่ลงท้ายด้วย `\n` แต่ checkout บน Windows เป็น `\r\n` ไฟล์จึงไม่เปลี่ยนตามที่เทสต์คาด รอบสองรันกับไฟล์ที่เขียนจาก git ตรง ๆ (LF เหมือน CI) โดยไม่แก้ `core.autocrlf` · log ทั้งสองรอบเก็บไว้

**จำนวนเทสต์** (`logs/c35-compare.txt`): เกณฑ์คือ c25 + เทสต์ที่ main เพิ่มหลังจุดแยก

| | c25 | main เพิ่ม | เกณฑ์ | merge |
|---|---|---|---|---|
| pytest ที่ผ่าน (CRLF) | 2,322 | 36 | 2,358 | **2,358** |
| vitest | 500 | 25 | 525 | **526** |

- ไม่มีเทสต์ของ main ข้อใดหายไป
- vitest ของ c25 ที่ไม่มีบน merge 4 ข้อ: เทสต์ป้ายอำเภอ 3 ข้อถูกแก้เป็น 5 ข้อตามหัวข้อ 3 และ `fetchNDVI defaults to the current year` เพราะ main เปลี่ยนเทสต์นี้เป็นปีล่าสุดที่ครบปี
- pytest มีชื่อต่างกัน 1 ข้อเพราะชื่อมี UUID สุ่ม ไม่ใช่เทสต์ที่หาย

## 5. ไฟล์ที่เปลี่ยนเทียบ main: ปลอดภัยตอน GIS ปิดเพราะอะไร

จาก `git diff --name-only origin/main 21_25-chayakorn-merge -- green-area-frontend/src green-area-backend/routers green-area-backend/main.py` = 62 ไฟล์
ตรวจจากโค้ดและเทสต์ · ผลเปิดเว็บจริงตอน GIS ปิดอยู่ในหัวข้อ 6

**มีผลแม้ GIS ปิด**

| ไฟล์ | ผล |
|---|---|
| `routers/ndvi/endpoints.py` | ค่า `validation` ที่เก็บลง `ndvi_annual` ไม่เป็นค่าว่างอีกต่อไป และ API ตอบ `available: false` แทน `null` **เป็นการแก้บั๊ก ไม่ใช่ของ GIS และไม่ได้ปิดตามสวิตช์** รายละเอียดในเรื่องที่รอหัวหน้าตัดสิน ข้อ 4 |
| `main.py` | เพิ่ม route `/gis` ที่ตอบ 503 · CORS รับ header `Idempotency-Key` เพิ่ม · ตัวจัดการ rate limit ใช้ของเดิมกับทุก path นอก `/gis` |
| `components/MapTooltip.js` | เพิ่ม `role="tooltip"` อย่างเดียว หน้าตาไม่เปลี่ยน |
| `App.js` | ไม่มีปุ่ม GIS และไม่เรียก `/gis` แต่ถ้าพิมพ์ `?view=gis` เองจะเข้าหน้าที่บอกว่า GIS ปิดอยู่ แทน Dashboard ของ main (ภาพ 7c) |

**ไฟล์ร่วมที่ส่วน GIS ไม่ทำงานตอนปิด**

| ไฟล์ | เหตุผล |
|---|---|
| `Dashboard.js` | โหมด Published เริ่มที่ปิด และตัวเลือกที่เปิดโหมดนี้ไม่แสดงเมื่อ GIS ปิด |
| `components/AppHeader.js` | ข้อความเดิม เว้นแต่อยู่โหมด Published หรือตั้ง `VITE_LOCAL_DEMO` |
| `components/UserMenu.js` | เมนู GIS แสดงเมื่อมีสิทธิ์เท่านั้น เมนูเดิมยังกดได้ |
| `components/MapLegend.js` | กิ่งใหม่ทำงานเมื่อมี `published` เท่านั้น |
| `components/Sidebar.js` | กิ่งใหม่ทำงานเมื่อแหล่งข้อมูลเป็น `published` เท่านั้น |
| `components/tabs/StatsTab.js` | เหมือน Sidebar |
| `components/tabs/stats/LandusePanel.js` | ปุ่มเลือก Published แสดงเมื่อ `gisConfigured()` เท่านั้น |
| `hooks/useLanduseData.js` | เรียก `/gis` และตั้งเวลาตรวจซ้ำเฉพาะแหล่ง `published` ค่าเริ่มต้นเป็น `dynamic_world` |
| `hooks/useMapLayers.js` | เพิ่มชั้น Published ที่คืนรายการว่างเมื่อไม่มีข้อมูล |

**ไฟล์ใหม่ และไฟล์ของเทสต์**

| ไฟล์ | เหตุผล |
|---|---|
| `routers/gee_mock.py` | ตอบ 503 ทุก route ตอน GIS ปิด (ยิงครบ 59 route: `logs/c35-gis-off-routes.txt`) |
| `routers/geotiff_prepare.py` | ตอบ 503 ทุก route ตอน GIS ปิด (ยิงครบ 59 route: `logs/c35-gis-off-routes.txt`) |
| `routers/geotiff_publication.py` | ตอบ 503 ทุก route ตอน GIS ปิด (ยิงครบ 59 route: `logs/c35-gis-off-routes.txt`) |
| `routers/gis.py` | ตอบ 503 ทุก route ตอน GIS ปิด (ยิงครบ 59 route: `logs/c35-gis-off-routes.txt`) |
| `routers/ldd_prepare.py` | ตอบ 503 ทุก route ตอน GIS ปิด (ยิงครบ 59 route: `logs/c35-gis-off-routes.txt`) |
| `routers/ldd_publication.py` | ตอบ 503 ทุก route ตอน GIS ปิด (ยิงครบ 59 route: `logs/c35-gis-off-routes.txt`) |
| `components/GeoTiffPreparedPreview.js` | ถูกเรียกจาก GisManagement เท่านั้น |
| `components/GeoTiffPublicationActions.js` | ถูกเรียกจาก GisManagement เท่านั้น |
| `components/GisManagement.js` | โหลดแบบ lazy เฉพาะ `?view=gis` |
| `components/LddPreparedPreview.js` | ถูกเรียกจาก GisManagement เท่านั้น |
| `components/LddPublicationActions.js` | ถูกเรียกจาก GisManagement เท่านั้น |
| `components/LddSetStatus.js` | ถูกเรียกจาก GisManagement เท่านั้น |
| `components/PublishedAnalysisAvailability.js` | แสดงเฉพาะโหมด Published |
| `components/PublishedGeoTiffPanel.js` | คืน `null` เมื่อ GIS ปิด |
| `components/PublishedLddSummary.js` | แสดงเฉพาะโหมด Published |
| `hooks/useGisAccess.js` | GIS ปิดแล้วไม่ส่งคำขอใด |
| `hooks/usePublishedGeoTiff.js` | ส่งคำขอเฉพาะเมื่อเลือกแหล่ง `published` |
| `styles/gis.css` | ตัวเลือกทุกตัวขึ้นต้นด้วย `.gis` |
| `styles/published-geotiff.css` | ตัวเลือกขึ้นต้นด้วย `.published-geotiff` หรือ `.App[data-published-geotiff="true"]` |
| `utils/gisClient.js` | ไม่มีเป้าหมายแล้วปฏิเสธคำขอก่อนส่ง |
| `utils/gisTarget.js` | ไม่ตั้ง `VITE_GIS_ENABLED=true` แล้วคืน `null` |
| `utils/mapLayers/publishedGeoTiffLayer.js` | ถูกใช้เฉพาะโหมด Published |
| `utils/mapLayers/publishedLddLayer.js` | ถูกใช้เฉพาะโหมด Published ไม่มีข้อมูลแล้วคืนรายการว่าง |
| `utils/publishedAnalysis.js` | ถูกใช้เฉพาะโหมด Published |
| `Dashboard.published.test.js` | เทสต์ ไม่เข้า build |
| `GisRouting.test.js` | เทสต์ ไม่เข้า build |
| `components/GeoTiffPreparedPreview.test.js` | เทสต์ ไม่เข้า build |
| `components/GeoTiffPublicationActions.test.js` | เทสต์ ไม่เข้า build |
| `components/GisDevTools.test.js` | เทสต์ ไม่เข้า build |
| `components/GisJobSetChanged.test.js` | เทสต์ ไม่เข้า build |
| `components/GisManagement.test.js` | เทสต์ ไม่เข้า build |
| `components/GisWording.test.js` | เทสต์ ไม่เข้า build |
| `components/LddPreparedPreview.test.js` | เทสต์ ไม่เข้า build |
| `components/LddPublicationActions.test.js` | เทสต์ ไม่เข้า build |
| `components/LddSetStatusParts.test.js` | เทสต์ ไม่เข้า build |
| `components/LddSetStatusReloadProbe.test.js` | เทสต์ ไม่เข้า build |
| `components/PublishedAnalysisAvailability.test.js` | เทสต์ ไม่เข้า build |
| `components/PublishedGeoTiffPanel.test.js` | เทสต์ ไม่เข้า build |
| `components/PublishedLddSummary.test.js` | เทสต์ ไม่เข้า build |
| `components/Sidebar.published.test.js` | เทสต์ ไม่เข้า build |
| `hooks/useGisAccess.test.js` | เทสต์ ไม่เข้า build |
| `hooks/useLanduseData.test.js` | เทสต์ ไม่เข้า build |
| `hooks/usePublishedGeoTiff.test.js` | เทสต์ ไม่เข้า build |
| `setupTests.js` | ตั้งค่าเทสต์ (เวลารอ 4 วินาที) ไม่เข้า build |
| `testFixtures/publishedSnapshots.js` | ข้อมูลตัวอย่างของเทสต์ ไม่เข้า build |
| `utils/gisClient.test.js` | เทสต์ ไม่เข้า build |
| `utils/gisTarget.test.js` | เทสต์ ไม่เข้า build |
| `utils/mapLayers/districtLayers.test.js` | เทสต์ ไม่เข้า build |
| `utils/publishedAnalysis.test.js` | เทสต์ ไม่เข้า build |

นอกคำสั่งข้างต้นที่ควรรู้: `.github/workflows/ci.yml` เพิ่มการติดตั้ง GDAL, ขั้น Docker และรันบน `feature/**`, `gis-**` · `vite.config.js` เพิ่มเวลาเทสต์เป็น 15 วินาที · `render.yaml` ไม่เปลี่ยนจาก main และไม่มีจุดใดใน `render.yaml`, `Procfile`, `Dockerfile` หรือ CI ที่รัน migration เอง
ส่วน GIS ที่ `main.py` เรียก (`gis_app`, `gis_deployment`) โหลดได้โดยไม่มี rasterio, fiona, shapely (ลองบล็อกแล้ว) จึงไม่น่าต้องเพิ่มแพ็กเกจบน Render แต่ยังไม่ได้เปิด `main.py` ทั้งตัวในสภาพนั้น

## 6. ข้อ 7: เปิดเว็บตอน GIS ปิด เทียบกับ main

`.env` ของ backend ใน repo หลักชี้ **supabase.co** จึงไม่ใช้ไฟล์นั้น · `green-area-c17` และ worktree ไม่มี `.env` ให้ใส่ `#` จึงรันโดยไม่ตั้ง `GIS_*` และ `VITE_GIS_*` เลย ซึ่งได้ผลเดียวกัน

วิธีรัน (`tools/c35_gis_off.py`): `main.py` และ `vite.config.js` ตัวจริงของแต่ละ checkout ต่อกับ T0 · ฐานข้อมูลเปิดแบบอ่านอย่างเดียว คำสั่งเขียนถูกปฏิเสธก่อนส่ง · ไม่มี key ของ GEE · รัน merge `9837984` และ main `6fda73c` ด้วยขั้นตอนเดียวกัน บัญชีทดสอบเดียวกัน จอ 1024x720 · ข้อมูล T0 ก่อนและหลังตรงกันทุกรอบ

| ข้อ | ผล | หลักฐาน |
|---|---|---|
| (ก) หน้าแผนที่หลังล็อกอิน ไม่มีปุ่ม GIS | **ผ่าน** · เมนูมี 3 รายการเหมือน main ทั้งที่บัญชีนี้มีสิทธิ์เจ้าหน้าที่ GIS · ไม่มีคำขอ `/gis` จากหน้าเว็บ | ภาพ 7a, 7a2 · `logs/c35-gis-off-merge-requests.txt` |
| (ข) `GET /gis/me` ตอบ 503 | **ตอบ 503 แต่รหัสเป็น `GIS_NOT_READY` ไม่ใช่ `GIS_DISABLED`** (ดูข้างล่าง) | ภาพ 7b · `logs/c35-7b-gis-me.txt` |
| (ค) `?view=gis` ไม่ค้าง ไม่ขาว | **ผ่าน** · ขึ้น "ระบบจัดการ GIS ปิดอยู่…" และปุ่มกลับแผนที่ใช้ได้ | ภาพ 7c |

**รหัส `GIS_DISABLED`**: ไม่มี route ใดใต้ `/gis` ตอบรหัสนี้ตอน GIS ปิด ทั้ง 59 route ตอบ `GIS_NOT_READY` · เป็นแบบนี้ตั้งแต่ `a33612f` ไม่ได้เกิดจาก merge · สาเหตุและทางเลือกอยู่ในเรื่องที่รอหัวหน้าตัดสิน ข้อ 5 · ไม่ได้แก้โค้ด

**เทียบหน้าตากับ main**

| หน้า | ข้อความและ HTML | ภาพ |
|---|---|---|
| หน้าแผนที่ | ตรงกันทุกตัวอักษร | ต่างกัน 0 พิกเซล |
| เมนูผู้ใช้ | รายการเดียวกัน 3 รายการ | ต่างกัน 0 พิกเซล |
| กรุงเทพฯ แท็บข้อมูล | ตรงกันทุกตัวอักษร | ต่าง 5,642 พิกเซลในกรอบแผนที่ ต่างสีไม่เกิน 11 จาก 255 มองไม่เห็นด้วยตา · ป้ายอำเภอชุดเดียวกัน |
| กรุงเทพฯ แท็บแนวโน้ม ความเย็น เปรียบเทียบ แนะนำจุดปลูก | ตรงกันทุกตัวอักษร | ไม่ได้ถ่าย |

ผลเทียบภาพ: `logs/c35-7-pixel-compare.txt` · เทียบ HTML ในเบราว์เซอร์ โดยตัดเฉพาะเลขรหัสที่ React และ Recharts สุ่ม

**ป้ายอำเภอครั้งแรกไม่ตรง**: รอบแรกของ merge ป้ายใช้ฟอนต์สำรองและแสดงชุดป้ายต่างจาก main (`c35-7a3-gis-off-bangkok-first-load.png`) เปิดซ้ำแล้วตรงกับ main · น่าจะเกิดจากฟอนต์ Sarabun ยังโหลดไม่เสร็จตอนวาดป้ายครั้งแรก และ main ถูกเปิดทีหลังตอนฟอนต์อยู่ใน cache แล้ว · `districtLayers.js` เป็นไฟล์เดียวกับ main จึงไม่น่าเกิดจากการ merge แต่ยังไม่ได้ทำให้เกิดซ้ำบน main

หน้าเว็บในเครื่องไม่มีค่า NDVI/LST เพราะไม่มี key ของ GEE (API ตอบ 500 เหมือนกันทั้ง main และ merge) ใบงานให้ถ่ายหน้าเดียวกันจากเว็บจริงไว้เทียบ 1 ภาพ

**ภาพจากเว็บจริง** (`c35-live-map.png`, 21 ธ.ค. ราว 21:35 น. รุ่นที่ deploy `6fda73c` = main ตัวเดียวกับที่เทียบ): ผังหน้า แผงข้าง คำอธิบายสี และเครื่องมือเหมือนภาพในเครื่อง แต่ **ไม่มีข้อมูล NDVI เหมือนกัน** เพราะ backend จริงไม่ตอบ จึงใช้ยืนยันหน้าตาตอนมีข้อมูลไม่ได้ · ไม่ได้เลือกจังหวัดหรือเปิดชั้นข้อมูลบนเว็บจริง

**backend จริงตอนเปิดเทียบ (ราว 21:35 น.)**: คำขอไป Render ได้ HTTP 429 จากหน้า "Just a moment..." ของ Cloudflare เบราว์เซอร์จึงขึ้นเป็นข้อผิดพลาด CORS · อ่าน log ที่มีอยู่แล้วของ workflow "Keep backend warm" บน GitHub พบ 429 เหมือนกันใน 3 รอบล่าสุดก่อนหน้านั้น · ไม่ได้ตรวจต่อ เพราะเป็นเว็บจริงและอยู่นอกงานนี้ · ไม่รู้สาเหตุ · บรานช์ merge ยังไม่ได้ push ในเวลานั้น

## 7. ข้อ 8: เปิด GIS กับ T0

ต่อ T0 แบบเดียวกับ C32 (`c27_demo.py`) ผ่าน `tools/c35_demo_on.py` ที่เพิ่มแค่การปิดด้วย stop file · proof ก่อนรันผ่าน: migration ล่าสุด 057 ทั้งสองฐาน (`logs/c35-t0-proof.log`)

- `/gis/me` ตอบ 200 · เมนูมี "จัดการข้อมูล GIS" · หน้าอัปโหลดขึ้นขั้นที่ 1 (ภาพ 8-1, 8-2) · ไม่ได้อัปโหลดหรือเปิดใช้ข้อมูล
- ปิดเดโมแล้ว: ledger, บัญชีเดิม และตารางของเว็บเดิมไม่เปลี่ยน · worker ถูกลบ · ไม่มีข้อผิดพลาด
- ต่างจาก C32: guard ของ T0 ต้องการบรานช์ชื่อ `gis-unlock` ครั้งนี้ใช้ clone แยกที่ไม่มี remote แทนการย้าย ref ในรีโปจริง `gis-unlock` ในรีโปจริงจึงเป็น `44b7f82` ตลอด
- เดโมสร้างบัญชีทดสอบ 3 บัญชีบน T0 (`@example.invalid`) เหมือน C32 · รหัสผ่านผู้ใช้พิมพ์เอง ไม่ถูกบันทึก

## 8. ภาพหน้าจอ

ข้อมูลสังเคราะห์และบัญชีทดสอบ (ยกเว้นภาพเว็บจริง) · ไม่แต่งภาพ · ส่วนที่มีชื่อบัญชีหรืออีเมลอยู่นอกกรอบที่ถ่าย · SHA256 ใน `screens/sha256.txt`

| ภาพ | คำอธิบาย |
|---|---|
| `c35-7a-gis-off-map.png` | merge, GIS ปิด: หน้าแผนที่หลังล็อกอิน |
| `c35-7a2-gis-off-map-menu.png` | merge, GIS ปิด: เมนูผู้ใช้ไม่มีปุ่ม GIS |
| `c35-7a3-gis-off-bangkok.png` | merge, GIS ปิด: กรุงเทพฯ ป้ายอำเภออยู่ครบ |
| `c35-7a3-gis-off-bangkok-first-load.png` | merge, GIS ปิด: เปิดครั้งแรก ป้ายใช้ฟอนต์สำรอง |
| `c35-7b-gis-off-gis-me.png` | merge, GIS ปิด: เปิด `GET /gis/me` ตรง ๆ ตอบ `GIS_NOT_READY` (HTTP 503) |
| `c35-7c-gis-off-view-gis.png` | merge, GIS ปิด: เปิด `?view=gis` ขึ้นข้อความว่าระบบปิดอยู่ |
| `c35-main-map.png`, `c35-main-map-menu.png`, `c35-main-bangkok.png` | main: หน้าเดียวกันไว้เทียบ |
| `c35-live-map.png` | เว็บจริง: หน้าแผนที่หลังล็อกอิน ตอนที่ backend จริงไม่ตอบ |
| `c35-8-1-gis-on-map-menu.png` | merge, GIS เปิด: หน้าแผนที่ที่มีปุ่ม "จัดการข้อมูล GIS" |
| `c35-8-2-gis-on-upload-step1.png` | merge, GIS เปิด: ขั้นที่ 1 เลือกจังหวัดและปีของข้อมูล |
| `c35-9-ci.png` | ผล CI ของ Draft PR: ทั้งสองงานผ่าน |

## 9. ข้อ 9: Draft PR, CI และ tag

- **Draft PR**: https://github.com/Felsau/Green-Area-Analysis-Thailand/pull/30 (base `main`, head `21_25-chayakorn-merge` ที่ `9837984`) · ยังเป็น Draft รอหัวหน้าตรวจ
- **CI ผ่านทั้งสองงาน**: https://github.com/Felsau/Green-Area-Analysis-Thailand/actions/runs/50828632256 (ภาพ `c35-9-ci.png`, รายละเอียด `logs/c35-9-ci.txt`)

| CI | ผล |
|---|---|
| Backend | ruff ผ่าน · pytest 2,431 ผ่าน ข้าม 10 · ชุด native runtime ที่ตรึงรุ่น 218 ผ่าน |
| Frontend | eslint ผ่าน · vitest 526 ผ่าน (68 ไฟล์) · build ผ่าน |

- **"1 error" ในภาพ**: มาจากขั้น `pip-audit` (และ `npm audit` ในงาน frontend) ที่พบช่องโหว่ของ dependency แล้วจบด้วย exit code 1 · CI ตั้ง `continue-on-error` ไว้จึงไม่ทำให้ล้ม · รายการตรงกับ CI ล่าสุดของ main ทุกตัว (pip 107 รายการ, npm 15 รายการ) งานนี้ไม่ได้เพิ่ม แต่ยังไม่มีใครแก้
- **Vercel**: push บรานช์แล้ว Vercel สร้าง Preview เองตามที่ repo ผูกไว้ ไม่ใช่ Production · บันทึก deployment ของ GitHub แสดงว่า commit บน main ขึ้น Production เอง การกด merge จึงน่าจะทำให้หน้าเว็บจริงเปลี่ยนทันที
- **tag `C35`**: ติดหลัง commit หลักฐานนี้ ที่ปลายบรานช์ merge (`9837984`) ถ้า main ยังเป็น `6fda73c`

## 10. รอบสอง (C35-2): main ขยับเป็น `4454304`

หัวหน้าย้ายตัวปลุก backend ออกจาก GitHub Actions เมื่อ 22 ธ.ค. (PR 31) จึงรวม main เข้าบรานช์อีกรอบตามใบงานข้อ 9 · CI รอบแรกหลังรวมล้ม 1 ข้อเพราะเทสต์ จึงแก้เทสต์เพิ่มอีก 1 commit

| | merge main | แก้เทสต์ (ปลายบรานช์) |
|---|---|---|
| commit | `79d48ab84a7e68d78a5a6e769ef6525070cb1079` | `3c488745939579d0aadd0dbd003bd0d4e9aa865f` |
| parent | `9837984` + main `4454304` | `79d48ab` |
| เปลี่ยน | 3 ไฟล์ +58/−51: `keep-backend-warm.yml`, `README.md`, `docs/keep-backend-warm.md` · ไม่มี conflict | 2 ไฟล์เทสต์ +14/−5 · ไม่มีโค้ดหน้าเว็บ |

**ผลเทสต์** (คำสั่งเดียวกัน ใน `wt-merge` และสำเนา LF)

| เทสต์ | รอบแรก `9837984` | `79d48ab` | `3c48874` |
|---|---|---|---|
| `ruff check .` | ผ่าน | ผ่าน | ไม่ได้รันในเครื่อง |
| `pytest tests/ -v` (CRLF) | 2,358 ผ่าน, 81 ข้าม, **2 ล้ม** | 2,358 ผ่าน, 81 ข้าม, **2 ล้ม** (2 ข้อเดิม) | ไม่ได้รันในเครื่อง |
| `pytest tests/ -v` (LF) | 2,360 ผ่าน, 81 ข้าม, **0 ล้ม** | 2,360 ผ่าน, 81 ข้าม, **0 ล้ม** | ไม่ได้รันในเครื่อง |
| `npx vitest run` | 526 ผ่าน | 526 ผ่าน | 526 ผ่าน **ทั้ง 3 รอบ** |
| `npx eslint src --max-warnings 0` | ผ่าน | ผ่าน | ผ่าน |
| `npm run build` | ผ่าน | ผ่าน | ผ่าน |
| CI ของ PR 30 | ผ่านทั้งสองงาน | **Backend ผ่าน · Frontend ล้ม 1 ข้อ** (525/526) | **ผ่านทั้งสองงาน** |

- ไม่ได้รัน ruff และ pytest ในเครื่องซ้ำบน `3c48874` เพราะไม่มีไฟล์ backend เปลี่ยน · CI รันให้แล้ว: ruff ผ่าน, pytest 2,431 ผ่าน ข้าม 10, native runtime 218 ผ่าน
- log: `logs/c35-2-merge-<เทสต์>.log` (`tools/run_checks_round2.py`) และ `logs/c35-3-merge-<เทสต์>.log` (`tools/run_checks_round3.py`)

**CI**

| commit | ผล | ลิงก์ | log |
|---|---|---|---|
| `79d48ab` | ล้มที่ Frontend | https://github.com/Felsau/Green-Area-Analysis-Thailand/actions/runs/51066672800 | `logs/c35-2-ci-run1.txt` |
| `3c48874` | ผ่านทั้งสองงาน | https://github.com/Felsau/Green-Area-Analysis-Thailand/actions/runs/51069132364 | `logs/c35-3-ci.txt` |

**สาเหตุที่ CI ล้ม**
- เทสต์ที่ล้ม: `GisDevTools.test.js` › `C32-4 by default the processing form offers no synthetic source and cannot send a synthetic job` หา dialog ไม่พบ
- ปุ่ม "สร้างงานประมวลผล NDVI/LST" ถูก `disabled` จนกว่ารายชื่อจังหวัดจะโหลดเสร็จ (`GisManagement.js:601`) แต่เทสต์กดทันทีที่เห็นปุ่ม ถ้าจังหวัดมาช้า คลิกจะไม่มีผลและฟอร์มไม่เปิด · ไม่ได้เกิดจากการ merge และการเพิ่มเวลารอหรือรัน CI ซ้ำไม่ได้แก้ต้นเหตุ

**สิ่งที่แก้**: 4 จุดใน `GisDevTools.test.js` (1) และ `GisManagement.test.js` (3) เปลี่ยนเป็นหาปุ่ม → รอจนกดได้ (`waitFor` + `toBeEnabled`) → กด · ไม่ได้แก้ assertion, timeout, retry หรือโค้ดหน้าเว็บ

**พิสูจน์** (`tools/province_race_proof.py`, `logs/c35-3-province-race.txt`): หน่วงรายชื่อจังหวัด 100 ms แล้วรันเทสต์ทั้ง 6 ข้อที่ผ่าน 4 จุดนี้

| เทสต์ | ผล |
|---|---|
| ก่อนแก้ `79d48ab` | ล้ม 6/6 |
| หลังแก้ `3c48874` | ผ่าน 6/6 |

**เทสต์อื่นที่มีปัญหาแบบเดียวกัน ยังไม่ได้แก้**: เมื่อหน่วง 100 ms มีเทสต์อีก 3 ข้อล้ม เพราะกดปุ่ม "สร้างชุดข้อมูล" ซึ่ง `disabled` ด้วยเงื่อนไขเดียวกัน (`GisManagement.js:733`) · `GisManagement.test.js` 2 ข้อ และ `GisWording.test.js` 1 ข้อ (`logs/c35-3-other-race.txt`) · ยังไม่เคยล้มใน log ที่เก็บไว้ แต่มีโอกาสล้มแบบสุ่ม

**รวมกับ C36 และ C37 ได้ไหม** (`git merge-tree --write-tree` ไม่ได้ merge จริง · `logs/c35-3-merge-tree.txt`)

| บรานช์ | ผล | tree |
|---|---|---|
| `21_25-chayakorn-c36` `7b52917` | ไม่มี conflict | `924a5cbe` |
| `21_25-chayakorn-c37` `10a4cc7` | ไม่มี conflict | `95fdbc64` |

ทั้งสองบรานช์แตกจาก `C35` จึงยังมีเทสต์แบบเดิมจนกว่าจะรวมกับ `C35-2` · ในผลรวมทั้งสองแบบไม่เหลือการกดแบบเดิมใน 4 จุดนี้ · ผลเทสต์บนโค้ดที่รวมกันอยู่ในหัวข้อ 11

**tag ชี้ commit ไหน**

| tag | commit | main ที่รวมอยู่ |
|---|---|---|
| `C35` | `98379847dc25cfedcea8606950b365c8b819cc45` ไม่ได้ย้าย | `6fda73c` |
| `C35-2` | `3c488745939579d0aadd0dbd003bd0d4e9aa865f` | `4454304` |

**สาเหตุ 429** ตาม `docs/keep-backend-warm.md` ของหัวหน้า (22 ธ.ค.)
- Render free plan พักเครื่องเมื่อไม่มีคำขอราว 15 นาที · ตอนเครื่องหลับ Render ตอบ 429 พร้อม header `x-render-routing: hibernate-rate-limited` และไม่ยอมปลุกเครื่องให้ GitHub: ลอง 8 ครั้งใน 7 นาทีไม่ติด แต่ 28 วินาทีถัดมายิงจากเน็ตบ้านติด · 429 นี้มาจาก Render ไม่ใช่โค้ดของเรา
- GitHub รัน cron จริงแค่วันละ 1–4 ครั้ง ตัวปลุกตามเวลาจึงย้ายไป cron-job.org ส่วน workflow เหลือแค่ปุ่มกดเอง
- อธิบาย 429 ใน log ของ workflow "Keep backend warm" ที่อ่านไว้ในหัวข้อ 6 ได้ · ส่วน 429 ที่เบราว์เซอร์ของเราเจอเมื่อ 21 ธ.ค. ราว 21:35 น. น่าจะเป็นเรื่องเดียวกัน แต่ตอนนั้นไม่ได้เก็บ header จึงยืนยันไม่ได้

## 11. ทดสอบโค้ดรวม C35-2 + C36 + C37 (23 ธ.ค.)

**ผ่านครบทั้ง 5 อย่าง ไม่มี conflict และไม่ได้แก้โค้ดใด** · รวมในเครื่องเพื่อทดสอบเท่านั้น ไม่ได้ push และไม่ได้สร้างบรานช์

วิธีรวม: worktree ใหม่แบบ detached ที่ `C35-2` (`3c48874`) → `git merge --no-ff C36` (`7b52917`) → `git merge --no-ff C37` (`10a4cc7`) · ได้ commit ในเครื่อง `fdafb48` · tree `1122c44713ab0d025af36c6fbf4df5864e6ea502` (hash ของ commit จะเปลี่ยนถ้ารวมใหม่ แต่ tree ต้องได้ค่านี้) · ต่างจาก `C35-2` 29 ไฟล์ +764/−92

| เทสต์ | ผล | เทียบ |
|---|---|---|
| `ruff check .` | ผ่าน | |
| `pytest tests/ -v` (สำเนา LF) | 2,374 ผ่าน, 81 ข้าม, 0 ล้ม | C35-2 2,360 + ใหม่ใน C36 14 |
| `npx vitest run` | 540 ผ่าน (69 ไฟล์), 0 ล้ม | C35-2 526 + C36 12 + C37 2 |
| `npx eslint src --max-warnings 0` | ผ่าน | |
| `npm run build` | ผ่าน | |

- log: `logs/c35-4-combined-<เทสต์>.log` · สคริปต์ `tools/run_checks_combined.py`
- **ยังไม่ได้ตรวจในรอบนี้:** CI ของโค้ดรวม (ไม่ได้ push) · เทสต์ native runtime ที่ CI เปิด (`GIS_NATIVE_RUNTIME`) · migration 058 กับฐานข้อมูล · เปิดหน้าเว็บของโค้ดรวมดูด้วยตา · vitest รันรอบเดียว และเทสต์ 3 ข้อของปุ่ม "สร้างชุดข้อมูล" ในหัวข้อ 10 ยังมีโอกาสล้มแบบสุ่ม

## เรื่องที่รอหัวหน้าตัดสิน

1. จะลง migration ของ GIS กับฐานข้อมูลจริงเมื่อไร
2. GIS worker จะรันที่ไหน
3. ไฟล์ที่อัปโหลดจะเก็บที่ไหน
4. **`routers/ndvi/endpoints.py` เปลี่ยนการทำงานของเว็บจริงแม้ GIS ปิด** · มาจาก `180862f` (Chayakorn05, 6 พ.ย. 2569) ที่อยู่ใน gis-unlock แล้ว แต่ยังไม่อยู่ใน main · มีผลกับ NDVI รายปีระดับจังหวัดเท่านั้น

   | กรณี | main ตอนนี้ | หลังรวม |
   |---|---|---|
   | แถวใหม่ ไม่มีค่าอ้างอิง WorldCover | เก็บ `validation` = ค่าว่าง | เก็บ `{available: false, …}` |
   | แถวใหม่ มีค่าอ้างอิงแต่ขาดผลรวมพื้นที่สำหรับแยกตามคลาส | เก็บค่าว่าง | เก็บผลเทียบ `available: true` โดยไม่มีรายละเอียดแยกคลาส |
   | แถวใหม่ ข้อมูลครบ | เก็บผลเทียบเต็ม | เหมือนเดิม |
   | แถวเดิมที่ `validation` เป็นค่าว่าง | ถือว่าเก่า: ลบแล้วคำนวณ GEE ใหม่ **ทุกครั้งที่เปิด** ถ้ายังไม่มีค่าอ้างอิง | ยังถือว่าเก่า: ลบแล้วคำนวณใหม่ **ครั้งแรกที่เปิด** จากนั้นอ่านจาก cache |

   - ผลอีกด้าน: แถวที่เก็บ `available: false` ไว้แล้วจะไม่ถูกคำนวณใหม่เอง แม้เติมค่าอ้างอิง WorldCover ภายหลัง (`backfill_worldcover_reference.py` ไม่ล้าง `ndvi_annual`) หรือค่าว่างนั้นเกิดจากอ่านค่าอ้างอิงพลาดชั่วคราว ต้องล้าง cache แถวนั้นเองจึงจะได้ผลเทียบ
   - ไม่ได้ดูฐานข้อมูลจริง จึงไม่รู้ว่ามีแถวแบบนี้กี่แถว หรือจังหวัดใดยังไม่มีค่าอ้างอิง
   - **ให้หัวหน้าตัดสิน**: รวมไปพร้อมงานนี้ หรือแยกออกเป็นอีกงาน
5. **GIS ปิดตอบ `GIS_NOT_READY` ไม่ใช่ `GIS_DISABLED` ตามใบงาน**
   - endpoint ประกาศ `Actor` (`require_gis_user` ใน `gis_runtime.py:227`) ก่อน `Service` (`get_gis_service` ใน `routers/gis.py:40-44`) จึงตรวจผู้ใช้ก่อน และคืน `GIS_NOT_READY` ก่อนถึงจุดที่คืน `GIS_DISABLED`
   - มีสาเหตุอีกชั้น: `get_gis_service` คืน `GIS_DISABLED` เฉพาะเมื่อไม่มี service แต่ `mount_gis` สร้าง service ทุกครั้งแม้ GIS ปิด **สลับลำดับอย่างเดียวจึงยังได้ `GIS_NOT_READY`** (ลองกับ route จำลองแล้ว)
   - ตรวจทั้ง 59 route ใต้ `/gis`: ทุก route มี `Actor` ไม่มี route ใดตอบ `GIS_DISABLED` · หลักฐาน `logs/c35-gis-dependency-order.txt`
   - เป็นแบบนี้ตั้งแต่ `a33612f` ไม่ได้เกิดจาก merge
   - **ให้หัวหน้าตัดสิน**: คงไว้ หรือแก้ในงานถัดไป โดยสลับลำดับ และให้ `get_gis_service` ตอบ `GIS_DISABLED` เมื่อไม่ได้ตั้งค่า GIS
6. หน้า `?view=gis` ตอน GIS ปิดมีหัว "ใช้ทดสอบในเครื่องเท่านั้น" ถ้าขึ้นเว็บจริง คนที่พิมพ์ที่อยู่นี้เองจะเห็นข้อความนี้ · งานนี้ห้ามแก้หน้าจอ GIS จึงไม่ได้แก้
7. ราว 21:35 น. ตอนเปิดเว็บจริงเพื่อเทียบภาพ backend บน Render ตอบ 429 · เห็นตอนเปิดเทียบ ไม่ได้ตรวจต่อ เพราะเป็นเว็บจริงและอยู่นอกงานนี้ (หัวข้อ 6) · หัวหน้าพบสาเหตุและแก้ตัวปลุกแล้วเมื่อ 22 ธ.ค. (หัวข้อ 10)

## ข้อจำกัด

- ข้อ 7–8 รันในเครื่องกับ T0 ผ่าน Vite dev server ไม่ใช่ไฟล์จาก `npm run build` และไม่มี key ของ GEE จึงยังไม่ได้เทียบหน้าที่มีค่า NDVI/LST จริง
- เทสต์รันบน Windows ด้วย Python 3.12.10 (ตรง CI) และ Node 22.17.0 (CI ใช้ 20)
- pytest ข้าม 81 ข้อทั้ง c25 และ merge เท่ากัน
- ผลเทสต์ในหัวข้อ 4–5 เป็น local · ผล CI อยู่หัวข้อ 9 และ 10
- ไฟล์ในโฟลเดอร์นี้แทนพาธในเครื่องด้วย placeholder เช่น `<gis-w8-work>` และแทนอีเมลสมมติในชื่อเทสต์ด้วย `<test-email>`

## ยังไม่ได้ตรวจ

- หน้าเว็บจริงตอนมีข้อมูล เพราะ backend จริงไม่ตอบ
- 429 ที่เบราว์เซอร์เจอเมื่อ 21 ธ.ค. มี header ของ Render แบบเดียวกับที่หัวหน้าพบหรือไม่ (หัวข้อ 10)
- ชั้น NDVI/LST บนแผนที่ และแผงการใช้ที่ดินที่มีข้อมูล ตอน GIS ปิด
- ป้ายอำเภอเมื่อฟอนต์ยังไม่อยู่ใน cache บน main
- หน้าเว็บ Preview ที่ Vercel สร้างจากบรานช์ merge
- ผลของการแก้ `ndvi/endpoints.py` กับฐานข้อมูลจริง
- การตั้งค่าบน Render และ Vercel รวมถึงว่า Render deploy อัตโนมัติเมื่อ main เปลี่ยนหรือไม่

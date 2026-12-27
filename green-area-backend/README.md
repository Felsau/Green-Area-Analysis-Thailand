# Green Area Backend

FastAPI + Google Earth Engine + Supabase cache

ดู [../README.md](../README.md) สำหรับ architecture และ setup ทั้งหมด — ไฟล์นี้เก็บเฉพาะ
รายละเอียดเฉพาะ backend

## Auth

ทุก endpoint ข้อมูล (NDVI/LST/recommend/maps/analysis/saved/planting) ต้องแนบ
`Authorization: Bearer <supabase-access-token>` — token ออกโดย Supabase Auth ฝั่ง
frontend (supabase-js) · backend verify ในเครื่องด้วย JWKS (ไม่ยิง network ทุก request)
แล้ว fallback ไป `auth.get_user()` ถ้าเป็นโปรเจกต์ legacy HS256 (ดู `dependencies.py::require_user`)

ยกเว้น: `/health`, `/`, `/analysis/ranking` (teaser หน้า Landing ก่อนล็อกอิน) · endpoint
admin (`DELETE /cache`) รับได้ทั้ง `X-Admin-Token` หรือ user ที่มี `profiles.role = 'admin'`

## Endpoints (สรุป)

| Method | Path | อธิบาย |
|---|---|---|
| GET | `/ndvi/{province}` | NDVI annual ของจังหวัด + dense forest + green/person |
| GET | `/ndvi/{province}/monthly` | NDVI 12 เดือน |
| GET | `/ndvi/{province}/compare` | เทียบ NDVI 2 ปี (สำหรับ swipe/diff) |
| GET | `/ndvi/{province}/districts/{district}` · `/.../monthly` | NDVI ของอำเภอ (annual / 12 เดือน) |
| GET | `/lst/{province}` · `/lst/{province}/monthly` | Land Surface Temperature (annual / 12 เดือน) |
| GET | `/lst/{province}/districts/{district}` · `/.../monthly` | LST อำเภอ (annual / monthly) |
| GET | `/recommend/{province}` | AI Priority heatmap + top-N spots (พร้อมป้ายการใช้ที่ดิน + พันธุ์ไม้) |
| GET | `/recommend/{province}/districts/{district}` | AI Recommend ระดับอำเภอ |
| POST | `/recommend/custom-area` | AI Recommend บน polygon ที่ผู้ใช้วาดเอง |
| GET | `/analysis/landuse/{province}?source=dynamic_world\|ldd` | สัดส่วนการใช้ที่ดิน 5 ประเภท (Dynamic World / LDD) |
| GET | `/analysis/urban-subset/{province}` | NDVI + green/person ในเขต built-up (WorldCover) |
| GET | `/analysis/access-300m/{province}` | FR-18 — % ประชากรที่อยู่ในระยะ 300 ม. จากพืชพรรณ (`fastDistanceTransform` + WorldPop) · cache best-effort ลง `access_300m` |
| GET | `/analysis/districts/{province}` | NDVI + green/person รายอำเภอทั้งจังหวัด |
| GET | `/analysis/cooling/{province}` | ศักยภาพลดความร้อน (NDVI ↔ LST) |
| GET | `/analysis/context/{province}` | ค่าเฉลี่ยของจังหวัดที่มี cache (ทั้งจังหวัด) + อันดับ m²/คน จาก urban subset — ใช้ในรายงาน PDF |
| GET | `/analysis/timeseries/{province}` | NDVI+LST รายปีจาก cache + Mann-Kendall + forecast 3 ปี (95% PI) |
| POST | `/analysis/custom-area` | วิเคราะห์ polygon ที่วาดเอง — NDVI/green/ป่าทึบ + ประชากร (WorldPop จริง) + m²/คน เทียบค่าอ้างอิง 10 + LST |
| GET | `/analysis/sufficiency?year=2025` | เกณฑ์ 3-30-300 รายจังหวัด — ขา "30" เรือนยอด (`ndvi_annual.canopy`) + ขา "300" ประชากรในระยะ 300 ม. จากต้นไม้ (`access_300m`) · อ่าน cache อย่างเดียว |
| GET | `/analysis/ranking?year=2026` | อันดับจังหวัดตาม m²/คน ใน**เขต built-up** (อ่านจาก `urban_ndvi_annual`) — **ไม่ต้องล็อกอิน** (teaser หน้า Landing) |
| GET | `/maps/{province}/ndvi-tiles` · `lst-tiles` · `landuse-tiles` | raster tile URL (XYZ) ซ้อนบนแผนที่ |
| GET | `/maps/{province}/ndvi-diff-tiles` · `lst-diff-tiles` | tile ส่วนต่าง 2 ปี (swipe compare) |
| GET | `/maps/{province}/ndvi-thumb` · `lst-thumb` · `/maps/thailand-thumb` | PNG thumbnail (matplotlib) |
| GET | `/timelapse/ndvi/provinces` · `/timelapse/lst/provinces` | ค่า annual ทุกจังหวัดใน range — time-lapse animation |
| GET | `/compare?provinces=A,B&year=2026` | เปรียบเทียบหลายจังหวัด |
| POST | `/saved-areas` | บันทึก polygon ที่วาด + ผลวิเคราะห์ (ผูก `user_id` ของผู้ใช้ที่ล็อกอิน) |
| GET | `/saved-areas` · `/saved-areas/{id}` | รายการ / รายละเอียดพื้นที่ที่บันทึก (flag `mine`) |
| DELETE | `/saved-areas/{id}` | ลบพื้นที่ — เฉพาะเจ้าของ (`user_id`) หรือ admin · `X-Owner-Token` ถูกตัดทิ้งใน migration 019 ส่งมาก็ไม่มีผล (403) |
| POST | `/planting-records` | บันทึกการปลูกจริง (พันธุ์ไม้ จำนวนต้น วันที่ปลูกหรืออายุ ตำแหน่ง) · ตำแหน่งต้องอยู่ในจังหวัด (เผื่อ 2 กม. ถ้าไม่ได้ตกในจังหวัดอื่น หรือ 0.7 กม. ถ้าตกในจังหวัดอื่น) · อำเภอคิดจากตำแหน่งจริง · สูงสุด 1,000 รายการต่อบัญชี · ข้อมูลไม่ครบได้ 422 พร้อมข้อความไทย |
| GET | `/planting-records?province=Nan` | ประวัติการปลูกของจังหวัด (ของทุกคน ใหม่สุดก่อน 200 รายการ รวมของตัวเองที่เก่ากว่านั้น พร้อม `total`) · ไม่ส่งตัวตนผู้บันทึก มีแค่ flag `mine` |
| DELETE | `/planting-records/{id}` | ลบบันทึกการปลูก — เจ้าของ หรือ admin |
| GET | `/account/me` | โปรไฟล์ผู้ใช้ปัจจุบัน (display_name, role, organization) |
| PATCH | `/account/me` | แก้ display_name / organization · บัญชีใน `SHARED_ACCOUNT_EMAILS` ได้ 403 |
| DELETE | `/account/me` | ลบบัญชีถาวร (auth.users + profiles + saved_areas + planting_records ที่ผูกไว้) · บัญชีใน `SHARED_ACCOUNT_EMAILS` ได้ 403 |
| GET | `/cache/ndvi-latest` | NDVI ปีล่าสุดต่อจังหวัด `{จังหวัด: ndvi_mean}` — ใช้ระบายสีแผนที่ (ยุบฝั่ง server ไม่ให้ browser ดึงทุกปีมาคัดเอง) |
| GET | `/cache` · `/cache/districts` | ดูสถานะ cache (ตรวจสอบ/ดีบัก — ตัดที่ `CACHE_INSPECT_LIMIT` แถว พร้อม flag `truncated`) |
| DELETE | `/cache` · `/cache/{province}` | ล้าง cache (`X-Admin-Token: $ADMIN_TOKEN` หรือ user role=admin) |
| GET | `/admin/users` | (admin) รายชื่อผู้ใช้ + บทบาท + อีเมล (คนใหม่สุดก่อน สูงสุด 500) |
| PATCH | `/admin/users/{user_id}/role` | (admin) เปลี่ยนบทบาท — กันแอดมินคนสุดท้ายถอดตัวเอง |
| GET | `/admin/cache-status?province=&district=&year=` | (admin) ความพร้อมของผลคำนวณแต่ละชุดของที่และปีนั้น — ready / stale / missing + `warm_path` ที่เรียกเพื่อคำนวณเตรียมไว้ (อ่านอย่างเดียว · กฎความสดเดียวกับ endpoint จริง ดู `cache_status.py`) |
| GET | `/admin/saved-areas` | (admin) รายการพื้นที่ที่บันทึกของทุกคน (ไม่คืน geometry/ผลวิเคราะห์) |
| GET | `/health` | liveness probe (ไม่แตะ DB/GEE) — สำหรับ load-balancer |

API docs interactive: `http://localhost:8000/docs`

## Logging

ทุก module ใช้ `logging.getLogger(__name__)` กำหนด level ผ่าน `LOG_LEVEL` env
(`INFO` / `DEBUG` / `WARNING`) — config ถูกตั้งใน `main.py` พร้อม UTF-8 stream เพื่อ
รองรับ emoji + ไทย บน Windows console

## Schema

ตาราง Supabase ทั้งหมดอยู่ใน `migrations/000_initial_schema.sql` รัน migration เพิ่มเติม
(ถ้ามี) ตามลำดับเลข

`provinces` (migration 006) เป็นตารางอ้างอิงที่ normalize ชื่อไทย + ภาค ของ 77 จังหวัด
ไว้ที่เดียว (single source of truth) แล้วตารางข้อมูลอื่น FK → `provinces(name_en)` ·
`species.py::_region_for` อ่านภาคจากตารางนี้ก่อน (fallback ไป `PROVINCE_REGION` hardcoded
ถ้า DB ยังไม่มีข้อมูล)

`districts` (migration 007) เป็นตารางอ้างอิงระดับอำเภอ (928 อำเภอ + พื้นที่ km²) ·
4 ตารางอำเภอทำ composite FK `(province, district)` → `districts(province, name_en)` ·
ไม่ต้องแก้ logic เดิม (FK ระดับ DB) — `district` ยังเป็น text เหมือนเดิม

`ndvi_annual` / `district_ndvi_annual` มีคอลัมน์ `data_quality` (jsonb, migration 014)
เก็บคุณภาพของ median composite ที่ใช้คำนวณ NDVI ปีนั้น — จำนวนภาพ, observation
ปลอดเมฆเฉลี่ย/ต่ำสุดต่อ pixel, σ ของ NDVI ในปี, ความไม่แน่นอนของค่ากลาง
(standard error ของ median = 1.2533·σ/√n · σ มีพื้นขั้นต่ำ 0.06 NDVI จาก RMSE
การ validate Sentinel-2 กับเซนเซอร์ภาคพื้นดิน), เดือน/ฤดูที่มี-ไม่มีภาพ และระดับ
`goal`/`threshold`/`below` ตามเกณฑ์ **GCOS-245** (FAPAR: 2σ ≤ 5% Goal · ≤ 10%
Threshold) — ฤดูใช้นิยามกรมอุตุนิยมวิทยา · ส่งกลับพร้อมค่า NDVI ทุก endpoint
(ดู `schemas.py::NDVIDataQuality` · ที่มาของทุกเกณฑ์อยู่ใน `REQUIREMENTS.md` `[R33]`–`[R35]`)

`ndvi_annual` / `district_ndvi_annual` มีคอลัมน์ `canopy` (jsonb, migration 015) เก็บ
ตัวชี้วัดเรือนยอดไม้เทียบเกณฑ์ **30% ของกฎ 3-30-300** (FR-17 · `[R2]`) — สร้างใน
`canopy.py::build_canopy` โดย `canopy_area_bands` เกาะ `reduceRegion` ก้อนเดียวกับ NDVI
จึงไม่เพิ่ม round-trip ไป GEE · **ต่างจาก `green_area_pct`**: ตัวนั้นคือ NDVI > 0.3 =
พืชพรรณทุกชนิด (ตอบค่า m²/คน) ส่วนตัวนี้นับเฉพาะคลาสต้นไม้จากการจำแนก land cover

- **ค่าระดับ** มาจาก ESA WorldCover v200 ซึ่งมี epoch เดียว (2021) → *ไม่เปลี่ยนตามปีที่
  เลือก* จึงต้องแสดง `epoch_year` คู่กับตัวเลขเสมอ
- **แนวโน้ม** (`canopy.trend`) มาจาก Dynamic World เทียบปีฐาน 2021 — DW ตรวจไม่เจอเรือนยอด
  ในเขตเมือง (วัดจริง: ปทุมวัน 1.7% vs WorldCover 14.6%) จึงอ่านได้เฉพาะ *ทิศทาง*
  ไม่ใช่ระดับ · ตารางเทียบเต็มอยู่ใน docstring ของ `canopy.py` และ `REQUIREMENTS.md` §5
- `_fractional_area` รวมสัดส่วนเรือนยอดที่ 10 ม. ด้วย `reduceResolution` ก่อนย่อลง scale
  ที่ reduce — ไม่งั้น pyramid แบบ MODE จะกลืนเรือนยอดกระจัดกระจายในเมืองหายไปทั้งหมด

(ดู `schemas.py::CanopyCover` / `CanopyTrend`)

`planting_records` (migration 060) เก็บการปลูกจริงที่ผู้ใช้บันทึก เป็นข้อมูลผู้ใช้ ไม่ใช่ cache จึงไม่อยู่ใน
`CACHE_TABLES` · ลบ cache ของคำแนะนำแล้ว `recommendation_id` เป็น NULL แต่บันทึกยังอยู่ · ไม่พึ่ง
ตาราง GIS (027–059) · **ต้องรัน migration ก่อน deploy**

## ออกแบบ cache (สรุป)

- ทุก endpoint ที่ trigger GEE compute ราคาแพง → check cache ก่อน
- Cache key = `(province, district?, year)` — district nullable
- Stale check ใน `routers/ndvi/compute.py::_is_stale` — invalidate row ที่คำนวณก่อนยุค water mask
  และ row ที่ยังไม่มี `data_quality` (ก่อน migration 014) หรือ `canopy` (ก่อน migration 015)
  → recompute เองเมื่อมีคนเปิดจังหวัด/อำเภอนั้น · **ต้องรัน migration ก่อน deploy**
- ค่าเริ่มต้นของปีคือปีล่าสุดที่ครบปี (`dependencies.latest_full_year`) · แถวของปี Y ที่คำนวณตอนปี Y
  ยังไม่จบ (ภาพไม่ครบปี) ถือว่าเก่าทันทีที่ปีนั้นจบ (`computed_before_year_end`) — endpoint ที่คำนวณได้จะคำนวณใหม่
  ส่วน endpoint ที่อ่าน cache อย่างเดียว (อันดับ, แนวโน้ม, ความชันความเย็น, สีแผนที่, 3-30-300) ข้ามแถวนั้นไป
  ยกเว้น `access_300m` ที่ใช้ WorldCover/WorldPop รุ่นคงที่ · ต้นเดือนมกราคมจึงต้องอุ่น cache ของปีที่เพิ่งจบใหม่
  ไม่งั้น row เดิมจะถูกลบทิ้งแล้ว insert ใหม่ไม่ผ่านเพราะยังไม่มีคอลัมน์
- AI Recommend + raster overlay tile URL หมดอายุพร้อม GEE session — มี in-process TTL
  cache 30 นาที (thread-safe `ttl_cache.py::TTLCache` ใช้ร่วมกันทั้ง
  `routers/recommend/tile_cache.py` และ `routers/maps/tiles.py`) ลดต้นทุน cache hit จาก ~30s → <50ms

## Tests

รันด้วย `.venv\Scripts\pytest tests/ -v` (Mac/Linux: `.venv/bin/pytest tests/ -v`)
— รันใน CI ทุก push/PR · ดู
`../.github/workflows/ci.yml`)

| ไฟล์ | ครอบคลุม |
|---|---|
| `tests/test_stats_utils.py` | `linregress` (slope/r) + Mann-Kendall trend significance + `forecast_linear` (OLS projection + 95% prediction interval) |
| `tests/test_pure_helpers.py` | `_is_stale` (cache invalidation), reference status (10 m²/คน), normalize weights, validate geojson path, estimate impact (จำนวนต้นไม้ / cooling / CO₂ / รถยนต์ + สัมประสิทธิ์พันธุ์ไม้ไทย), validate polygon + geodesic area (custom-area) |
| `tests/test_recommend_metrics.py` | recommend compute payload — อ่านตารางถูกระดับ (province vs district + district filter) + คืน `None` เมื่อ cache ว่าง/DB error |
| `tests/test_ndvi_quality.py` | คุณภาพ/ความไม่แน่นอนของ NDVI composite — สรุปช่วงวัน/เดือน/ฤดู (นิยาม TMD) จาก `system:time_start`, standard error ของ median + พื้น σ ของเซนเซอร์ (กันเคส n=1 ดูแม่นสมบูรณ์), จัดระดับตามเกณฑ์ GCOS-245, ข้อความเตือนเมื่อใช้เกณฑ์เมฆสำรอง |
| `tests/test_landuse.py` · `test_ldd.py` | mapping Dynamic World 9 คลาส → 5 ประเภท LDD + ตาราง 96 ประเภท LDD 1:25,000 + guidance ต่อประเภท |
| `tests/test_auth_dependencies.py` | `require_user` (verify JWT local/fallback, token หมดอายุ/ปลอม) + `require_admin` (admin token / role=admin) |
| `tests/test_keyed_lock.py` | per-key compute lock — กัน GEE cache stampede (ล็อกต่อ key ไม่บล็อกทั้งระบบ) |
| `tests/test_endpoints.py` | API endpoints (`/`, `/compare`, `/cache`, `/analysis/ranking`, `/timelapse` ทั้ง NDVI/LST, `/analysis/cooling`, POST `/analysis/custom-area` + `/recommend/custom-area` validation, `/saved-areas` CRUD + ownership/admin auth) + auth gate (endpoint ที่ต้องล็อกอิน reject anonymous · `/ranking` + `/health` ยัง public) ผ่าน FastAPI `TestClient` + mock `supa_call` |
| `tests/test_planting.py` | บันทึกการปลูก — ตรวจฟอร์ม, ตำแหน่งเทียบขอบเขตจังหวัด/อำเภอจริง, การผูกกับคำแนะนำ, รายการไม่ส่งตัวตนผู้บันทึก, สิทธิ์ลบ, ล้าง cache ไม่แตะบันทึก + ระยะจุดถึงเส้นขอบใน `polygon_utils.py` |
| `tests/test_ttl_cache.py` | `TTLCache` (shared tile-URL cache) — hit/miss, TTL expiry, size-bounded eviction, thread-safe concurrent `set()` |
| `tests/test_validation.py` | NFR-08 — ความคลาดเคลื่อนของ `green_area_pct` เทียบ ESA WorldCover, เกณฑ์ ±10 จุด%, การแยกสาเหตุรายคลาส และ **การกระทบยอด** `error_pp = net_pp + reference_scale_delta_pp` |

ไฟล์เทสต์อื่น: `test_admin_users.py` (จัดการบทบาท + กันแอดมินคนสุดท้าย) · `test_cache_version.py` (cache เก่าถูกคำนวณใหม่) · `test_default_year.py` + `test_year_end_stale.py` (ปีเริ่มต้น และค่าจากปีที่ยังไม่จบ) · `test_canopy.py` (เรือนยอด 30%) · `test_gee_utils.py` · `test_geodata_assets.py` (ไฟล์ขอบเขตอยู่ครบทั้งสองที่ + จำนวนรูป) · `test_shared_account.py` (ล็อกบัญชีทดสอบร่วม) · `test_species_data.py` (บัญชีพันธุ์ไม้) · `test_sufficiency.py` (`/analysis/sufficiency`)

Pure helpers ทดสอบได้โดยไม่ต้องมี credential · endpoint tests mock ทุก call ไป
Supabase/GEE จึงไม่แตะ external service จริง

## Validation (NFR-08)

ตรวจความถูกต้องของ `green_area_pct` (NDVI > 0.3) เทียบ ESA WorldCover ทุกจังหวัด
แล้วรายงานค่าความคลาดเคลื่อนเทียบเป้า ±10 จุด% พร้อม **แยกสาเหตุรายคลาส**

```bash
python validate_green_area.py            # ปี 2021 (WorldCover epoch), 77 จังหวัด
python validate_green_area.py --limit 3  # ทดสอบเร็ว
```

- ต้องมี `GEE_PROJECT` ใน `.env` · คำนวณสดจาก GEE ไม่แตะ Supabase (ไม่อ่าน/ไม่เขียน cache)
  จึงรันซ้ำได้โดยไม่มีผลข้างเคียง
- ผลลงที่ `reports/nfr08_validation_<ปี>.csv` (ไฟล์อยู่ใน `.gitignore` — regenerate ได้)
- ตัวชี้วัดคำนวณจาก **`green_mask` ตัวเดียวกับที่ระบบใช้จริง** (เสียบผ่าน `extra_sums_fn`
  ของ `_compute_ndvi_annual`) ถ้าวันหลังแก้ threshold 0.3 หรือวิธี mask เมฆ ตัวเลข
  validation จะขยับตามเอง ไม่เกิด drift เงียบ ๆ ระหว่างสิ่งที่วัดกับสิ่งที่ระบบให้
- ⚠️ `canopy._fractional_area` (reproject 10 ม.) **ใช้กับ mask ที่พึ่ง S2 composite ไม่ได้** —
  GEE ตอบ `User memory limit exceeded` ทุกจังหวัด แม้ band เดียว/`tileScale=16` · จึงวัด
  สองโดเมน (fractional สำหรับฝั่ง WorldCover ล้วน · plain สำหรับพจน์ที่ตัดกับ `green_mask`)
  แล้วรายงานส่วนต่างเป็น `reference_scale_delta_pp` ให้ตรวจย้อนได้ครบ:
  `error_pp = net_pp + reference_scale_delta_pp` (ดู `validation.py`)

# Green Area Analysis · Thailand

[![CI](https://github.com/Felsau/Green-Area-Analysis-Thailand/actions/workflows/ci.yml/badge.svg)](https://github.com/Felsau/Green-Area-Analysis-Thailand/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

แดชบอร์ดวิเคราะห์พื้นที่สีเขียวของประเทศไทย ดึงข้อมูลจาก Google Earth Engine
แล้วประมวลผล NDVI / LST / Urban-subset / การใช้ที่ดิน + แนะนำพื้นที่ที่ควรปลูกต้นไม้
(AI Recommend) พร้อมประเมินคุณค่าเชิงนิเวศแบบ i-Tree · เข้าใช้งานผ่านระบบล็อกอิน
(Supabase Auth)

วิทยานิพนธ์ระดับปริญญาตรี · นักศึกษา **Felsau**

---

## Features

- **NDVI / พื้นที่สีเขียว** — รายปี + 12 เดือน · ระดับจังหวัด และอำเภอ · ป่าทึบ (dense forest) + พื้นที่สีเขียวต่อคน (m²/คน) เทียบ**ค่าอ้างอิง** 10 m²/คน (เป้าหมาย Green Bangkok 2030 · ค่า "WHO 9" ไม่พบในเอกสาร WHO จึงเลิกใช้) — ค่านี้นับพืชพรรณทุกชนิดจาก NDVI ไม่ใช่สวนสาธารณะที่เข้าถึงได้ตามนิยาม WHO จึงไม่ใช้ตัดสินผ่าน/ไม่ผ่าน (ดู `green-area-frontend/src/utils/greenMetric.js`)
- **คุณภาพข้อมูล NDVI** — ทุกค่า NDVI บอกด้วยว่า median composite ปีนั้นทำจากภาพ Sentinel-2 กี่ภาพ · ปลอดเมฆเฉลี่ยกี่ภาพต่อ pixel · ความไม่แน่นอนของค่ากลางรายปี (±NDVI ที่ 2σ) เทียบเกณฑ์ **GCOS-245** · และมีภาพครบทั้ง 3 ฤดูตามนิยาม **กรมอุตุนิยมวิทยา** หรือไม่ — แสดงทั้งบนหน้าจอ รายงาน PDF และ CSV
- **เรือนยอดไม้ 30% (กฎ 3-30-300)** — % เรือนยอดปกคลุมต่อจังหวัด/อำเภอ เทียบเกณฑ์ 30% ของ Konijnendijk (2023) พร้อมระยะห่างจากเกณฑ์เป็นจุด% และ km² · นับเฉพาะไม้ยืนต้นจาก **ESA WorldCover** (คนละนิยามกับ "พื้นที่สีเขียว" ที่มาจาก NDVI จึงอ่านคู่กับค่าอ้างอิง WHO ได้) + แนวโน้มรายปีจาก **Dynamic World**
- **การเข้าถึงต้นไม้ในระยะ 300 ม. และความเพียงพอตามกฎ 3-30-300** — % ประชากรที่อยู่ในระยะ 300 ม. จากต้นไม้ (FR-18) และแผนที่เกณฑ์รายจังหวัดที่ใช้ขา "30" (เรือนยอด) กับขา "300" (`/analysis/sufficiency`) · ระบบวัดระยะถึงต้นไม้ ไม่ใช่ระยะถึงสวนสาธารณะตามนิยามต้นฉบับ
- **ภาพรวมประเทศ** — ก่อนเลือกจังหวัดแสดง 5 จังหวัดที่ m²/คนน้อยและมากที่สุด พร้อมตารางทุกจังหวัดที่กางได้ ค้นชื่อ เรียงคอลัมน์ และกดชื่อเพื่อเปิดจังหวัดนั้น
- **LST (อุณหภูมิพื้นผิว)** — รายปี + รายเดือน · คู่กับ NDVI เพื่อดูความสัมพันธ์พื้นที่สีเขียว ↔ ความร้อน (UHI)
- **Land use (การใช้ที่ดิน)** — 5 ประเภทหลักตามกรมพัฒนาที่ดิน (LDD): ชุมชน · เกษตร · ป่าไม้ · น้ำ · เบ็ดเตล็ด · เลือกแหล่งข้อมูลได้ระหว่าง **Dynamic World** (รายปี ทั้งประเทศ) กับ **LDD 1:25,000** (รายจังหวัด, 96 ประเภทละเอียด — ถ้าตั้ง GEE asset)
- **AI Recommend** — heatmap ลำดับความสำคัญพื้นที่ควรปลูก (NDVI deficit + LST anomaly + ความหนาแน่นประชากร + การเข้าถึงพื้นที่สีเขียว + peri-urban) · top-N จุด พร้อมป้ายประเภทการใช้ที่ดิน + แนวทางปลูก + พันธุ์ไม้ไทยที่เหมาะกับพื้นที่
- **i-Tree ecosystem services** — ประเมินจำนวนต้นไม้ / การลดความร้อน / CO₂ / มลพิษอากาศ / การหน่วงน้ำฝน + มูลค่าเป็นบาท
- **แผนที่ interactive** — raster tiles (NDVI / LST / land use) ซ้อนบนแผนที่ (DeckGL) · swipe เปรียบเทียบ 2 ปี · time-lapse animation
- **วาดพื้นที่เอง (custom area)** — วาด polygon บนแผนที่แล้ววิเคราะห์ NDVI/ประชากร/m²ต่อคน/LST/AI Recommend เฉพาะพื้นที่นั้น · บันทึกไว้ในบัญชีได้
- **รายงาน PDF** — สรุปผลวิเคราะห์ + บริบทการใช้ที่ดิน export เป็น PDF/CSV
- **บัญชีผู้ใช้** — สมัคร (ใช้งานได้ทันที ไม่ต้องยืนยันอีเมล) / ล็อกอิน / ลืมรหัสผ่าน (Supabase Auth) · โปรไฟล์ (ชื่อ, หน่วยงาน) · ลบบัญชีถาวร · role `admin` ล้าง cache และจัดการบทบาทผู้ใช้ในแอป (กันแอดมินคนสุดท้ายถอดตัวเอง) · บัญชีทดสอบที่ใช้ร่วมกันล็อกไม่ให้แก้หรือลบ (`SHARED_ACCOUNT_EMAILS`)
- **ความยินยอมคุกกี้ (PDPA)** — แถบขอความยินยอม + ตั้งค่ารายหมวด · ระบบไม่ได้ตั้งคุกกี้จริง ที่เก็บทั้งหมดเป็น localStorage และไม่มีตัวติดตาม/analytics · หมวด "เพื่อการทำงาน" ต้องยินยอมก่อนจึงจะบันทึก และถอนแล้วลบทิ้งทันที · ข้อกำหนด/นโยบายความเป็นส่วนตัว/นโยบายคุกกี้ อ่านได้ในแอป

---

## Architecture

```
┌──────────────────┐        ┌────────────────┐        ┌──────────────────┐
│  React 19 + Deck │  HTTP  │  FastAPI       │  REST  │  Google Earth    │
│  GL + MapLibre   │ <────> │  (uvicorn)     │ <────> │  Engine          │
└────────┬─────────┘        └───────┬────────┘        └──────────────────┘
         │                          │
         │ supabase-js              │ supabase-py (service-role)
         │ (auth: sign-in/JWT)      │ verify JWT (JWKS) + cache read/write
         ▼                          ▼
    ┌─────────────────────────────────────────┐
    │  Supabase                               │
    │  · Auth (GoTrue)  — บัญชีผู้ใช้ + JWT      │
    │  · Postgres       — cache 17 ตาราง       │
    └─────────────────────────────────────────┘
```

- **Frontend** ([green-area-frontend/](green-area-frontend/)) — React 19 + Vite, DeckGL choropleth + raster tiles, MapLibre GL, Turf.js (วาด polygon), Recharts, jsPDF + html2canvas (รายงาน), supabase-js (auth)
- **Backend** ([green-area-backend/](green-area-backend/)) — FastAPI, supabase-py, earthengine-api, PyJWT (verify Supabase token ในเครื่องด้วย JWKS), matplotlib + Pillow (thumbnails), slowapi (rate limit)
- **Database / Auth** — Supabase: Auth (GoTrue) จัดการบัญชีผู้ใช้ + ออก JWT · Postgres 17 ตาราง — cache หลีกเลี่ยง GEE compute ซ้ำ (NDVI/LST/urban/recommend รายจังหวัด+รายอำเภอ) + ตารางอ้างอิง `provinces` / `districts` / `province_population` (normalize ชื่อไทย/ภาค/พื้นที่/ประชากร) + `saved_areas` (พื้นที่ที่ผู้ใช้วาดเอง) + `planting_records` (การปลูกจริงที่ผู้ใช้บันทึก) + `profiles` (โปรไฟล์ + role ผูกกับ `auth.users`)

---

## Quick start

### 1) Supabase setup

- สร้าง project ใหม่ใน https://supabase.com
- เปิด SQL Editor รัน migration ตามลำดับ (ดู [green-area-backend/migrations/](green-area-backend/migrations/)):
  - `000_initial_schema.sql` (สร้างตาราง cache + reference ทั้งหมด)
  - `001_add_dense_area_columns.sql` (เพิ่ม column dense forest)
  - `002_constraints_and_cache_meta.sql` (CHECK constraints + cache_version + index)
  - `003_add_impact_column.sql` (เพิ่ม column impact ใน planting_recommendations)
  - `004_drop_unused_expires_at.sql` (ลบ expires_at ที่เลิกใช้ — tile URL ย้ายไป in-process cache)
  - `005_create_saved_areas.sql` (ตาราง saved_areas — บันทึก polygon ที่วาดเอง + ผลวิเคราะห์)
  - `006_create_provinces.sql` (ตารางอ้างอิง provinces + seed 77 จังหวัด + FK — normalize ชื่อไทย/ภาค)
  - `007_create_districts.sql` (ตารางอ้างอิง districts + seed 928 อำเภอ + พื้นที่ + composite FK)
  - `008_recommend_cache_version.sql` (cache_version ใน planting_recommendations)
  - `009_add_population_year.sql` (เพิ่ม population_year ใน ndvi_annual — บอกปีประชากรที่ใช้คำนวณ m²/คน)
  - `010_create_profiles.sql` (สร้างตาราง `profiles` + trigger สร้างแถวอัตโนมัติเมื่อมีผู้ใช้สมัคร — คู่กับ Supabase Auth)
  - `011_profiles_consent_and_updated_at.sql` (accepted_terms_at หลักฐานยินยอม PDPA + updated_at)
  - `012_profiles_organization.sql` (เพิ่ม column organization — หน่วยงาน, ไม่บังคับ)
  - `013_saved_areas_user_id.sql` (ผูก saved_areas กับ user_id — ลบบัญชีแล้วพื้นที่ที่บันทึกถูกลบตาม)
  - `014_ndvi_data_quality.sql` (คอลัมน์ `data_quality` jsonb — คุณภาพ/ความไม่แน่นอนของ NDVI composite)
  - `015_canopy_cover.sql` (คอลัมน์ `canopy` jsonb — ตัวชี้วัดเรือนยอด 30% ตามกฎ 3-30-300)
  - `016_validation.sql` (ตารางผลตรวจความถูกต้องเทียบ ESA WorldCover — NFR-08)
  - `017_null_safe_unique.sql` (UNIQUE ที่ NULL เลี่ยงไม่ได้ — urban_ndvi_annual, planting_recommendations)
  - `018_enable_rls.sql` (เปิด RLS ทุกตาราง deny-all + saved_areas ต้องมีเจ้าของ)
  - `019_drop_owner_token.sql` (ตัด owner_token — เจ้าของพื้นที่คือ user_id อย่างเดียว)
  - `020_drop_dead_tile_url.sql` (ตัด planting_recommendations.tile_url ที่ไม่มีโค้ดใช้)
  - `021_district_fk_urban_recommend.sql` (composite FK อำเภอ → districts ให้ urban_ndvi_annual / planting_recommendations)
  - `022_access_300m.sql` (ตาราง access_300m — cache ของ FR-18 ประชากรในระยะ 300 ม.)
  - `023_drop_who_urban_pass.sql` · `024_urban_unique_constraint.sql` · `025_drop_who_status.sql` (ตัดคอลัมน์ผ่าน/ไม่ผ่าน WHO + UNIQUE NULLS NOT DISTINCT)
  - `026_lst_cache_version_backfill.sql` (เลื่อน cache_version ตาราง LST 1 → 2)
  - `060_planting_records.sql` (ตาราง planting_records — บันทึกการปลูกจริง · รันต่อจาก 026 ได้เลย ไม่ต้องรันชุด GIS 027–059 ก่อน)
- **ตั้งค่า Supabase Auth (จำเป็นสำหรับระบบล็อกอิน)** — ในหน้า Dashboard:
  1. **Authentication → Providers → Email** — **ปิด** "Confirm email" · แอปไม่มีหน้ายืนยันอีเมล สมัครแล้วเข้าใช้งานได้ทันที ถ้าเปิดไว้ผู้ใช้จะล็อกอินไม่ได้และเจอข้อความ "บัญชีนี้ยังไม่ได้ยืนยันอีเมล"
  2. **Authentication → URL Configuration → Site URL / Redirect URLs** — ใส่ URL ของแอป (`http://localhost:3000` สำหรับ dev) ให้ลิงก์รีเซ็ตรหัสผ่านเด้งกลับมาถูก · อีเมลฉบับเดียวที่ระบบส่งคือลิงก์รีเซ็ตรหัสผ่าน
- เอา `URL`, `service_role` key (backend) และ `anon` key (frontend) จากหน้า Project Settings → API

### 2) Backend

```powershell
cd green-area-backend
python -m venv .venv
.venv\Scripts\activate         # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

# สร้าง .env (ดูตัวอย่างใน .env.example)
copy .env.example .env
# แก้ค่า SUPABASE_URL, SUPABASE_KEY (service_role), GEE_PROJECT, ADMIN_TOKEN

# โหลด GEE credentials (ทำครั้งเดียว)
earthengine authenticate

# Generate ขอบเขตอำเภอ (ทำครั้งเดียว — สร้าง thailand_districts.json
# พร้อมใส่ชื่ออำเภอภาษาไทย name_th ให้อัตโนมัติ เพื่อให้ป้ายบนแผนที่อ่านเป็นไทย)
python generate_districts.py

# Run
uvicorn main:app --reload
# → http://localhost:8000/docs (Swagger)
```

### 3) Frontend

```powershell
cd green-area-frontend
npm install

# สร้าง .env.local (gitignored) แล้วใส่ค่า Supabase — ดู .env.example
copy .env.example .env.local
# แก้ VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY (anon key ปลอดภัยที่จะ ship ลง browser)
# VITE_API_URL default = http://localhost:8000

npm run dev        # Vite dev server
# → http://localhost:3000
```

---

## รันด้วย Docker

ต้องทำ [Supabase setup](#1-supabase-setup) และ `earthengine authenticate` บนเครื่อง (host) มาก่อน 1 ครั้ง — GEE credentials จะถูก mount เข้า container จาก `~/.config/earthengine`

```bash
cd green-area-backend
copy .env.example .env    # Mac/Linux: cp .env.example .env
# แก้ค่า SUPABASE_URL, SUPABASE_KEY, GEE_PROJECT, ADMIN_TOKEN
cd ..

docker compose up --build
# Backend  → http://localhost:8000/docs
# Frontend → http://localhost:3000
```

`docker-compose.yml` รัน backend ด้วย `uvicorn --reload` และ frontend ด้วย Vite dev server (mount source เข้า container ทั้งคู่ → แก้โค้ดแล้ว hot-reload ได้เหมือน local dev)

Production image ของ frontend (`green-area-frontend/Dockerfile`, target `production`) build เป็น static bundle เสิร์ฟด้วย nginx:

```bash
docker build --target production --build-arg VITE_API_URL=https://your-backend.example.com -t green-area-frontend ./green-area-frontend
```

---

## Environment variables

### Backend (`.env`)

| Variable | จำเป็น | อธิบาย |
|---|---|---|
| `SUPABASE_URL` | ✅ | URL ของ Supabase project |
| `SUPABASE_KEY` | ✅ | `service_role` key (ไม่ใช่ `anon`) — ใช้ query cache, verify token, ลบบัญชี |
| `GEE_PROJECT` | ✅ | Google Cloud project ที่เปิดใช้ Earth Engine |
| `ADMIN_TOKEN` | ⚠️ | ใช้ลบ cache (`DELETE /cache`) — production ต้องเป็น secret สุ่ม ≥ 16 ตัว ไม่งั้น backend refuse start |
| `ALLOWED_ORIGINS` | ⚠️ | CORS origin (default `http://localhost:3000`) — production ต้องใส่ URL ของ frontend |
| `WORLDPOP_YEAR` | – | ปี WorldPop ที่ใช้คำนวณประชากร (default `2020`, ช่วงที่มี 2000–2020) |
| `LDD_LANDUSE_ASSET` | – | GEE FeatureCollection asset ของ LDD 1:25,000 (เช่น `projects/xxx/assets/LU_BKK_2566`) — ไม่ตั้ง = ปุ่ม "กรมพัฒนาที่ดิน" ปิด ใช้ Dynamic World แทน (ดู [data/ldd/README.md](green-area-backend/data/ldd/README.md)) |
| `RATE_LIMIT` | – | rate limit ต่อ IP (slowapi format, default `60/minute`) |
| `SLOW_REQUEST_MS` | – | threshold log request ช้า (default `5000`) |
| `LOG_LEVEL` | – | `INFO` (default), `DEBUG`, `WARNING` |
| `THAILAND_GEOJSON_PATH` / `DISTRICTS_GEOJSON_PATH` | – | override path ของ geojson (ดู Deploy notes) |
| `EE_CREDENTIALS_JSON` | ⚠️ | เนื้อไฟล์ credentials ของ Earth Engine — ใช้บน Render ที่ไม่มีไฟล์ `~/.config/earthengine` |
| `SHARED_ACCOUNT_EMAILS` | – | อีเมลบัญชีทดสอบที่ใช้ร่วมกัน (คั่นด้วยจุลภาค) — `PATCH`/`DELETE /account/me` ตอบ 403 · ไม่ตั้ง = ไม่ล็อกบัญชีไหน |

### Frontend (`.env.local`)

| Variable | จำเป็น | อธิบาย |
|---|---|---|
| `VITE_SUPABASE_URL` | ✅ | URL ของ Supabase project (เดียวกับ backend) |
| `VITE_SUPABASE_ANON_KEY` | ✅ | `anon`/publishable key — ปลอดภัยที่จะ ship ลง browser (RLS คุมสิทธิ์) |
| `VITE_API_URL` | – | URL ของ backend (default `http://localhost:8000`) |
| `VITE_SHARED_ACCOUNT_EMAILS` | – | อีเมลเดียวกับ `SHARED_ACCOUNT_EMAILS` — ซ่อนปุ่มแก้ชื่อ/อีเมล/รหัสผ่าน/ลบบัญชี (เปลี่ยนอีเมลและรหัสผ่านวิ่งตรงไป Supabase จึงกันได้แค่ที่หน้าจอ) |

---

## โครงสร้างที่สำคัญ

```
green-area-backend/
  main.py                  # FastAPI app · auth gate ทุก router · /compare /cache /ranking /timelapse
  dependencies.py          # Supabase client, verify JWT (JWKS + fallback), geometry loader, retry
  schemas.py               # Pydantic response models
  gee_utils.py             # cloud mask (Cloud Score+), LST/WorldPop collection, reduce helpers
  landuse.py · ldd.py      # provider การใช้ที่ดิน — Dynamic World + LDD (schema กลาง 5 ประเภท)
  ldd_codes.py             # ตาราง 96 ประเภท LDD 1:25,000 (จับกลุ่มเข้า 5 ประเภทหลัก)
  impact.py                # i-Tree ecosystem services (ต้นไม้/cooling/CO₂/มลพิษ/น้ำฝน + มูลค่า)
  stats_utils.py           # linregress, Mann-Kendall, forecast (95% PI)
  polygon_utils.py         # validate polygon + geodesic area (custom-area)
  ttl_cache.py · keyed_lock.py  # in-process TTL cache (tile URL) + per-key compute lock
  validation.py            # NFR-08 — เทียบ green_area_pct (NDVI) กับ ESA WorldCover
  generate_districts.py    # one-time: สร้าง thailand_districts.json (+ add_district_th_names.py)
  validate_green_area.py   # NFR-08 — validation report ทุกจังหวัด (`python validate_green_area.py`)
  migrations/              # SQL schema สำหรับ Supabase (000–026)
  routers/
    account.py             # /account/me — โปรไฟล์ (GET/PATCH) + ลบบัญชี (DELETE)
    saved.py               # /saved-areas — CRUD พื้นที่ที่วาดเอง (เจ้าของ = user_id · admin token ลบได้ · รายการรวมอยู่ที่ /admin/saved-areas)
    ndvi/                  # /ndvi · monthly · district variants (endpoints.py + compute.py)
    lst.py                 # /lst · LST annual + monthly (จังหวัด/อำเภอ)
    maps/
      thumbs.py            # /maps/*-thumb (matplotlib PNG thumbnails)
      tiles.py             # /maps/*-tiles (NDVI/LST/landuse + diff tiles สำหรับ swipe)
      analysis/            # /analysis/* — districts · urban · timeseries · cooling · context · landuse · custom-area
    recommend/             # /recommend · AI priority heatmap (endpoints + scoring + species + tile_cache)

green-area-frontend/
  src/
    App.js                 # shell — auth · theme · landing gate · consent (entry chunk)
    Dashboard.js           # แผนที่ + sidebar + overlay ทั้งหมด · lazy chunk (โหลดหลังล็อกอิน)
    constants.js           # API_BASE, CURRENT_YEAR, PROVINCE_TH, map styles
    lib/supabaseClient.js  # supabase-js singleton (auth session)
    hooks/                 # useAuth, useProvinceData, useDistrictData, useLanduseData,
                           #   useRecommendData, useRasterOverlay, useSavedAreas, ... (21 hooks)
    components/
      auth/                # AuthGate, SignIn/SignUp/Forgot/Reset screens, LegalModal
      tabs/                # Stats · Trend · Cooling · Compare · Recommend + sub-panels
      draw/                # DrawToolbar, DrawResultCard (custom area)
      ui/                  # Accordion, ExportBar, Metric, Pill (design tokens)
      Landing, AppHeader, Sidebar, MapLegend, SavedAreasPanel, AccountModal, UserMenu, ...
    utils/
      apiClient.js         # authenticated fetch (แนบ Supabase access token)
      export/, reportPdf/  # PDF/CSV report (code-split ออกจาก main bundle)
      mapLayers/, fetchTiles.js, sharedAccount.js, ...
  public/
    thailand.json          # ขอบเขตจังหวัด (GADM 4.1)
    thailand_districts.json # ขอบเขตอำเภอ — generate ด้วย generate_districts.py
```

Backend บน Render free tier หลับเมื่อไม่มีคนเรียก 15 นาที — ตั้ง cron-job.org ให้ยิง `/health` ทุก 10 นาที ช่วง 07:00–22:50 น. ให้เครื่องตื่นไว้ (วิธีตั้งและโควตา 750 ชม./เดือนอยู่ใน [docs/keep-backend-warm.md](docs/keep-backend-warm.md))

รายการ endpoint ทั้งหมดดู [green-area-backend/README.md](green-area-backend/README.md#endpoints-สรุป) หรือ Swagger ที่ `/docs`

---

## Tests

```powershell
# Frontend (Vitest)
cd green-area-frontend
npm test

# Backend (pytest)
cd green-area-backend
pytest tests/ -v
```

- **Frontend** — smoke render + colorUtils + formatArea + CSV/PDF export helpers + hooks
  (`useProvinceData`, `useDistrictData`) + `ImpactSection`
- **Backend** — pure helpers (stats, WHO status, impact, land use, polygon), auth
  dependencies (verify JWT / admin-or-user), keyed lock, TTL cache, และ endpoint tests ผ่าน
  FastAPI `TestClient` + mock `supa_call` (ดู [green-area-backend/README.md](green-area-backend/README.md#tests))

CI รันทั้งสอง suite + lint (ruff / eslint) + build (vite) + pip-audit ทุก push/PR
(ดู [.github/workflows/ci.yml](.github/workflows/ci.yml))

---

## Deploy notes

- **Frontend** → Vercel/Netlify (Vite static · build `npm run build` → `build/`)
  - ตั้ง env `VITE_API_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` ใน dashboard
  - อย่าลืมเพิ่ม URL production เข้า **Supabase → Authentication → URL Configuration** (Redirect URLs)
- **Backend** → Render/Railway (Python web service)
  - Build: `pip install -r requirements.txt`
  - Start: `uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
    - `--proxy-headers` จำเป็นเมื่ออยู่หลัง reverse proxy เพื่อให้ rate-limit เห็น IP จริงของผู้ใช้ (มี [`Procfile`](green-area-backend/Procfile) ให้ใช้แล้ว)
    - production ต้องตั้ง `ADMIN_TOKEN` เป็น secret สุ่มยาว ≥ 16 ตัว — ไม่งั้น backend จะ refuse start
  - ตั้ง `ALLOWED_ORIGINS` ให้ตรงกับ frontend URL
- **Frontend** security headers ตั้งไว้ใน [`vercel.json`](green-area-frontend/vercel.json) / [`netlify.toml`](green-area-frontend/netlify.toml) · CSP เป็น Report-Only — ทดสอบใน browser แล้วค่อยเปลี่ยนเป็น enforcing
- **GeoJSON** (`thailand.json` / `thailand_districts.json`) ระหว่าง 2 service — backend หาตามลำดับ:
  1. ENV `THAILAND_GEOJSON_PATH` / `DISTRICTS_GEOJSON_PATH` (override)
  2. `green-area-backend/data/` (production — copy 2 ไฟล์เข้า image)
  3. `../green-area-frontend/public/` (legacy dev-local แบบ monorepo)

---

## License & data attribution

- **โค้ด** — MIT License (ดู [LICENSE](LICENSE))
- **ข้อมูล/dataset** — แต่ละชุดมี license ของตัวเอง ผู้ใช้ต้องปฏิบัติตามเมื่อนำไปใช้/เผยแพร่ต่อ:
  - Sentinel-2 (ESA Copernicus) · Landsat 8/9 (USGS/NASA, public domain)
  - ESA WorldCover v200 (CC BY 4.0) · WorldPop (CC BY 4.0) · Dynamic World (CC BY 4.0)
  - LDD land use (กรมพัฒนาที่ดิน — ผู้ใช้จัดหา/อัปโหลด GEE asset เอง)
  - GADM 4.1 boundaries (academic/non-commercial) · CARTO + OpenStreetMap basemaps (© OSM, ODbL)
- รายละเอียด dataset + ระเบียบวิธี + อ้างอิงเชิงวิชาการ ดูได้ในเว็บที่ปุ่ม **ⓘ ข้อมูลและระเบียบวิธี** (มุมขวาบน)

import logging
import os
import sys
import time

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
import ee

# Logging — UTF-8 handler (รองรับ emoji + ไทย บน Windows console)
# ตั้งก่อน import router เพื่อให้ทุก module ใช้ config เดียวกัน
try:
    sys.stdout.reconfigure(encoding='utf-8')
except (AttributeError, OSError):
    pass
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

from dependencies import (supa_call, require_admin, require_user, ensure_province,
                          PROVINCE_GEOMETRIES, latest_full_year, resolve_year, drop_unfinished,
                          YearParam, OptionalYearParam, WHO_STANDARD_M2)
from routers import ndvi, lst, recommend, maps, saved, planting, account, admin
from schemas import RankingResponse, TimelapseResponse
from gis_app import mount_gis, gis_rate_limit_handler
from gis_deployment import runtime_from_env

GEE_PROJECT = os.getenv("GEE_PROJECT")
ALLOWED_ORIGINS = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:3000"
).split(",") if o.strip()]

# Production = ALLOWED_ORIGINS ถูกตั้งเป็น URL จริง (ไม่ใช่ localhost default)
IS_PRODUCTION = ALLOWED_ORIGINS != ["http://localhost:3000"]
_DEFAULT_ADMIN_TOKEN = "change-me-to-a-random-secret"  # ค่าตัวอย่างใน .env.example

# Startup config checks — fail fast ใน production ถ้า security config อ่อน
# (dev = แค่ warn เพื่อไม่ขวางการพัฒนา)
_admin_token = os.getenv("ADMIN_TOKEN")
if not _admin_token:
    _msg = "ADMIN_TOKEN ไม่ได้ตั้ง — DELETE /cache จะถูก reject ทุก request"
    if IS_PRODUCTION:
        raise RuntimeError(f"❌ {_msg} · production ต้องตั้ง ADMIN_TOKEN เป็น secret สุ่มยาว ≥ 16 ตัว")
    logger.warning("⚠️  %s", _msg)
elif _admin_token == _DEFAULT_ADMIN_TOKEN or len(_admin_token) < 16:
    _msg = "ADMIN_TOKEN เป็นค่า default หรือสั้นเกินไป (< 16 ตัว) — เดา/brute-force ได้ง่าย"
    if IS_PRODUCTION:
        raise RuntimeError(f"❌ {_msg} · ตั้งใหม่เป็น secret สุ่มยาว")
    logger.warning("⚠️  %s", _msg)

if not IS_PRODUCTION:
    logger.warning("⚠️  ALLOWED_ORIGINS = localhost · production ต้องเปลี่ยนเป็น URL ของ frontend")

# เว็บจริงไม่เปิด /docs /redoc /openapi.json ให้คนนอกเห็นรายชื่อ route ทั้งหมด (รวม /admin/*)
# เครื่อง dev (ALLOWED_ORIGINS = localhost) ยังเปิดได้ตามเดิม
_docs = {} if not IS_PRODUCTION else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(**_docs)
# GIS defaults disabled here; a runtime exists only for a deployment that
# declared a target, and only after that target has attested itself. A GIS
# misconfiguration must not take the rest of the API down with it: the routes
# are still mounted and answer 503, which is what they did before a target
# could be declared at all. The error is logged loudly because nothing else
# will say why, and a restart is needed once the configuration is fixed.
# Register its body guard before CORS; GIS never inherits the legacy admin header.
try:
    _gis_runtime = runtime_from_env()
except Exception as _gis_error:
    _gis_runtime = None
    # DeploymentError/TargetError carry a fixed code and no configuration
    # values; anything else is reported by type so no secret can reach the log.
    _gis_reason = str(_gis_error) if type(_gis_error).__name__ in (
        "DeploymentError", "TargetError") else type(_gis_error).__name__
    logger.error("❌ GIS runtime ไม่ได้เริ่ม (%s) · /gis จะตอบ 503 จนกว่าจะแก้ค่าตั้งแล้ว restart", _gis_reason)
if _gis_runtime is None and (os.getenv("GIS_TARGET") or "").strip():
    logger.warning("⚠️  GIS_TARGET ถูกตั้งไว้ แต่สร้าง runtime ไม่สำเร็จ")
mount_gis(app, _gis_runtime)

# Rate limit แบบ global ต่อ IP — กันใช้ผิดประเภท + GEE quota หมด
# default 60 req/min ครอบคลุมทุก endpoint · override ผ่าน env RATE_LIMIT
#
# ⚠️  หลัง reverse proxy (Render/Railway) ต้องรัน uvicorn ด้วย
#     --proxy-headers --forwarded-allow-ips='*' ไม่งั้น get_remote_address จะเห็น
#     IP ของ proxy → ทุกคนใช้ rate-limit bucket เดียวกัน (ดู Procfile / README)
_rate_limit = os.getenv("RATE_LIMIT", "60/minute")
limiter = Limiter(key_func=get_remote_address, default_limits=[_rate_limit])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, gis_rate_limit_handler)
app.add_middleware(SlowAPIMiddleware)

# CORS — จำกัดเฉพาะ method/header ที่ API ใช้จริง (least privilege)
# ไม่เปิด allow_credentials เพราะ API ใช้ token header ไม่ใช่ cookie
# POST ใช้สำหรับ /analysis/custom-area (ส่ง GeoJSON polygon ใน body)
# PATCH ใช้สำหรับ /account/me (แก้ display_name) · Authorization = Supabase access token
# Idempotency-Key ใช้กับคำสั่งแก้ไขของ /gis
#
# ต้องเพิ่มหลัง SlowAPIMiddleware (ตัวที่เพิ่มทีหลังอยู่ชั้นนอก) ไม่งั้นคำตอบ 429 ไม่มี header ของ CORS
# เบราว์เซอร์บล็อกไว้ หน้าเว็บจึงบอกว่าอินเทอร์เน็ตมีปัญหาแล้วยิงซ้ำ ทั้งที่แค่เรียกถี่เกินไป
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["X-Admin-Token", "Authorization", "Content-Type", "Idempotency-Key"],
)

# Observability — log request ที่ช้าผิดปกติ (ส่วนใหญ่คือ GEE compute ที่ block .getInfo())
# เพื่อเห็นคอขวด/endpoint ที่ควร cache · ใส่ X-Process-Time-Ms ทุก response ไว้ debug
# ผ่าน curl/devtools · threshold ปรับผ่าน env SLOW_REQUEST_MS (default 5000ms)
SLOW_REQUEST_MS = int(os.getenv("SLOW_REQUEST_MS", "5000"))


@app.middleware("http")
async def log_slow_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.0f}"
    if elapsed_ms >= SLOW_REQUEST_MS:
        logger.warning("🐢 ช้า %.0fms · %s %s", elapsed_ms,
                       request.method, request.url.path)
    return response

# Production (Render/Railway) ไม่มีขั้นตอน `earthengine authenticate` แบบ interactive
# ให้รัน — ถ้าตั้ง EE_CREDENTIALS_JSON (เนื้อไฟล์ ~/.config/earthengine/credentials
# ทั้งก้อน) ไว้เป็น env var ให้เขียนไฟล์นั้นลงตำแหน่งเดิมก่อน ee.Initialize() อ่าน
_EE_CREDENTIALS_JSON = os.getenv("EE_CREDENTIALS_JSON")
if _EE_CREDENTIALS_JSON:
    _ee_cred_path = os.path.expanduser("~/.config/earthengine/credentials")
    os.makedirs(os.path.dirname(_ee_cred_path), exist_ok=True)
    with open(_ee_cred_path, "w") as _f:
        _f.write(_EE_CREDENTIALS_JSON)

if not GEE_PROJECT:
    logger.warning("⚠️  ไม่พบ GEE_PROJECT ใน .env — endpoint ที่ต้องใช้ GEE จะใช้งานไม่ได้")
else:
    try:
        ee.Initialize(project=GEE_PROJECT)
        logger.info("✅ GEE เชื่อมต่อสำเร็จ (project: %s)", GEE_PROJECT)
    except Exception as e:
        logger.error("❌ GEE เชื่อมต่อไม่สำเร็จ: %s", e)

# ล็อกอินก่อนถึงเรียก endpoint เหล่านี้ได้ — สอดคล้องกับ frontend ที่กันทั้ง
# dashboard ไว้หลัง AuthGate อยู่แล้ว (ดู App.js) ตรงนี้ปิดช่องที่ยิง API ตรง
# ข้าม UI ได้ (กัน GEE quota โดนใช้ฟรีโดยไม่ผ่านล็อกอิน) · saved.router รวมด้วย
# ตั้งแต่ saved areas ผูกกับ user_id ของบัญชี (migration 013) และตัด X-Owner-Token
# ทิ้งไปแล้วใน migration 019 — user_id เป็นทางเดียวที่ระบุเจ้าของ
app.include_router(ndvi.router, dependencies=[Depends(require_user)])
app.include_router(lst.router, dependencies=[Depends(require_user)])
app.include_router(recommend.router, dependencies=[Depends(require_user)])
app.include_router(maps.router, dependencies=[Depends(require_user)])
app.include_router(saved.router, dependencies=[Depends(require_user)])
app.include_router(planting.router, dependencies=[Depends(require_user)])
app.include_router(account.router)
# admin.router กั้นสิทธิ์เองรายรายการ (current_admin / require_admin)
# จึงไม่ผูก require_user ระดับ router เหมือนตัวอื่น
app.include_router(admin.router)


@app.get("/health")
def health():
    """Liveness probe น้ำหนักเบา — ไม่แตะ DB/GEE เหมาะกับ load-balancer healthcheck
    (ใช้ตัวนี้แทน / ที่ query Supabase 2 ครั้งทุกการเรียก)"""
    return {"ok": True}


@app.get("/")
def read_root():
    # count-only query (Prefer: count=exact) — เดิม select ทั้งตารางมา len() ทุกครั้ง
    # ดึงแค่ count ผ่าน header ไม่โอนทุกแถว (ndvi_monthly = 77 จว. × หลายปี × 12 เดือน)
    annual  = supa_call(lambda s: s.table("ndvi_annual").select("year", count="exact").limit(1).execute())
    monthly = supa_call(lambda s: s.table("ndvi_monthly").select("year", count="exact").limit(1).execute())
    return {
        "message":        "Green Area API is running! 🌿",
        "cached_annual":  annual.count,
        "cached_monthly": monthly.count,
    }


# จำกัดจำนวนจังหวัดต่อ 1 request — กัน abuse ที่ส่ง list ยาวไป build query ใหญ่
MAX_COMPARE_PROVINCES = 50


@app.get("/compare", dependencies=[Depends(require_user)])
def compare_provinces(provinces: str, year: OptionalYearParam = None):
    year = resolve_year(year)
    province_list = [p.strip() for p in provinces.split(",") if p.strip()]
    if not province_list:
        raise HTTPException(status_code=400, detail="ต้องระบุจังหวัดอย่างน้อย 1 จังหวัด")
    if len(province_list) > MAX_COMPARE_PROVINCES:
        raise HTTPException(status_code=400,
            detail=f"เปรียบเทียบได้สูงสุด {MAX_COMPARE_PROVINCES} จังหวัดต่อครั้ง")
    missing = [p for p in province_list if p not in PROVINCE_GEOMETRIES]
    if missing:
        raise HTTPException(status_code=404, detail=f"ไม่พบจังหวัด: {', '.join(missing)}")

    result = supa_call(lambda s: s.table("ndvi_annual")
                       .select("province,ndvi_mean,green_area_pct,green_area_km2,green_area_m2_per_person")
                       .in_("province", province_list)
                       .eq("year", year)
                       .execute())
    found = {row["province"]: row for row in result.data}
    data = [
        {"province": p, "available": True, **found[p]} if p in found
        else {"province": p, "available": False}
        for p in province_list
    ]
    return {"year": year, "data": data}


# แผนที่ choropleth ต้องการแค่ "NDVI ปีล่าสุดต่อจังหวัด" = 77 ตัวเลข — เดิม frontend
# ดึง /cache ทั้งก้อน (annual ทุกจังหวัด×ทุกปี 6 คอลัมน์ + monthly ทั้งตารางที่ไม่ได้ใช้เลย)
# แล้วยุบเหลือค่าเดียวต่อจังหวัดในเบราว์เซอร์ · payload โตทุกปีที่ compute เพิ่ม ทั้งที่
# ผลลัพธ์ที่ใช้จริงคงที่ 77 ค่า → endpoint นี้ยุบฝั่ง server แทน (ดู useNdviCache.js)
@app.get("/cache/ndvi-latest", dependencies=[Depends(require_user)])
def get_latest_ndvi_cache():
    """NDVI ปีล่าสุดที่มีค่าของแต่ละจังหวัด — `{จังหวัด: ndvi_mean}` สำหรับระบายสีแผนที่.

    order by year desc → แถวแรกที่เจอของแต่ละจังหวัดคือปีล่าสุด (ตรรกะเดียวกับที่
    frontend เคยทำเอง) · กรอง ndvi_mean IS NULL ที่ฝั่ง DB เพื่อไม่ให้แถวที่ยัง
    compute ไม่เสร็จมาบังปีเก่าที่มีค่าจริง · ไม่เกินปีล่าสุดที่ครบปี เพราะค่าปีปัจจุบัน
    มาจากภาพไม่ครบปี (หน้าเว็บเปิดที่ปีนั้นเป็นค่าเริ่มต้นด้วย แผนที่จึงตรงกับแผง)
    """
    result = supa_call(lambda s: s.table("ndvi_annual")
                       .select("province,year,ndvi_mean,created_at")
                       .not_.is_("ndvi_mean", "null")
                       .lte("year", latest_full_year())
                       .order("year", desc=True)
                       .execute())
    data: dict[str, float] = {}
    for row in drop_unfinished(result.data):
        data.setdefault(row["province"], row["ndvi_mean"])
    return {"count": len(data), "data": data}


# เพดานแถวของ endpoint ตรวจสอบ cache ด้านล่าง — ปัจจุบัน 77 จว. × ~11 ปี ต่อ
# ตาราง ยังห่างเพดานมาก แต่ตั้งไว้ให้ "ถูกตัด" กลายเป็นสิ่งที่เห็นได้ (flag `truncated`)
# แทนที่จะโดน max-rows ของ PostgREST ตัดเงียบๆ ถ้าวันหลังมีการตั้งค่านั้น
CACHE_INSPECT_LIMIT = 2000


@app.get("/cache", dependencies=[Depends(require_user)])
def get_cache():
    """ดัมป์ cache ไว้ตรวจสอบ/ดีบัก (ไม่ได้อยู่บน hot path ของ UI แล้ว —
    แผนที่ใช้ /cache/ndvi-latest ที่ยุบเหลือ 77 ค่าแทน)"""
    annual  = supa_call(lambda s: s.table("ndvi_annual").select("province,year,ndvi_mean,green_area_pct,created_at").limit(CACHE_INSPECT_LIMIT).execute())
    monthly = supa_call(lambda s: s.table("ndvi_monthly").select("province,year,created_at").limit(CACHE_INSPECT_LIMIT).execute())
    return {
        "annual": annual.data, "monthly": monthly.data,
        "limit": CACHE_INSPECT_LIMIT,
        "truncated": (len(annual.data) >= CACHE_INSPECT_LIMIT
                      or len(monthly.data) >= CACHE_INSPECT_LIMIT),
    }


@app.get("/cache/districts", dependencies=[Depends(require_user)])
def get_district_cache(province: str | None = None):
    def _query(s):
        q = s.table("district_ndvi_annual").select(
            "province,district,year,ndvi_mean,green_area_pct,created_at"
        ).limit(CACHE_INSPECT_LIMIT)
        if province:
            q = q.eq("province", province)
        return q.execute()
    annual = supa_call(_query).data
    return {"annual": annual, "limit": CACHE_INSPECT_LIMIT,
            "truncated": len(annual) >= CACHE_INSPECT_LIMIT}


# planting_records เป็นข้อมูลผู้ใช้ ไม่ใช่ cache ห้ามใส่ในนี้
CACHE_TABLES = (
    "ndvi_annual", "ndvi_monthly",
    "province_lst_annual", "province_lst_monthly",
    "district_ndvi_annual", "district_ndvi_monthly",
    "district_lst_annual", "district_lst_monthly",
    "urban_ndvi_annual",
    "planting_recommendations",
)


@app.delete("/cache", dependencies=[Depends(require_admin)])
def clear_cache(request: Request):
    client = request.client.host if request.client else "unknown"
    logger.warning("🗑️  ADMIN cache clear (ALL %d tables) จาก %s", len(CACHE_TABLES), client)
    for table in CACHE_TABLES:
        supa_call(lambda s, t=table: s.table(t).delete().neq("id", 0).execute())
    return {"message": "✅ Cache cleared", "tables": list(CACHE_TABLES)}


@app.delete("/cache/{province_name}", dependencies=[Depends(require_admin)])
def clear_province_cache(province_name: str, request: Request):
    # Whitelist check — กัน admin พิมพ์ผิดแล้วลบ 0 row เงียบๆ
    ensure_province(province_name)
    client = request.client.host if request.client else "unknown"
    logger.warning("🗑️  ADMIN cache clear (%s) จาก %s", province_name, client)
    for table in CACHE_TABLES:
        supa_call(lambda s, t=table: s.table(t).delete().eq("province", province_name).execute())
    return {"message": f"✅ Cache cleared for {province_name}"}


def _timelapse_provinces(table: str, value_col: str,
                         start_year: int, end_year: int) -> dict:
    """รวมค่า annual ของทุกจังหวัดใน range จาก cache — ใช้ร่วม NDVI/LST timelapse
    คืนเฉพาะปีที่มี cache อยู่จริงใน Supabase (ไม่ trigger GEE compute)"""
    if start_year > end_year:
        raise HTTPException(status_code=400,
            detail="start_year ต้องน้อยกว่าหรือเท่ากับ end_year")

    result = supa_call(lambda s: s.table(table)
                       .select(f"province,year,created_at,{value_col}")
                       .gte("year", start_year)
                       .lte("year", end_year)
                       .execute())
    data: dict[str, dict[str, float]] = {}
    years_set: set[int] = set()
    # แถวที่คำนวณก่อนปีนั้นจบ = ภาพไม่ครบปี ไม่ใส่เป็นเฟรมของปีนั้น (กฎเดียวกับ ranking)
    for row in drop_unfinished(result.data):
        if row.get(value_col) is None:
            continue
        p, y = row["province"], row["year"]
        data.setdefault(p, {})[str(y)] = row[value_col]
        years_set.add(y)

    return {
        "start_year": start_year,
        "end_year": end_year,
        "years": sorted(years_set),
        "province_count": len(data),
        "data": data,
    }


@app.get("/timelapse/ndvi/provinces", response_model=TimelapseResponse,
        dependencies=[Depends(require_user)])
def get_timelapse_ndvi(start_year: YearParam = 2015,
                       end_year: OptionalYearParam = None):
    """รวม NDVI annual ของทุกจังหวัดใน range — สำหรับ time-lapse animation"""
    return _timelapse_provinces("ndvi_annual", "ndvi_mean", start_year, resolve_year(end_year))


@app.get("/timelapse/lst/provinces", response_model=TimelapseResponse,
        dependencies=[Depends(require_user)])
def get_timelapse_lst(start_year: YearParam = 2015,
                      end_year: OptionalYearParam = None):
    """รวม LST annual (°C) ของทุกจังหวัด — time-lapse ความร้อนพื้นผิวคู่กับ NDVI"""
    return _timelapse_provinces("province_lst_annual", "lst_mean",
                                start_year, resolve_year(end_year))


# จงใจไม่ใส่ require_user — Landing.js (หน้าก่อนล็อกอิน) เรียก endpoint นี้เป็น
# teaser (index จังหวัดวิกฤต/ดีที่สุด) ให้ผู้เยี่ยมชมเห็นก่อนสมัคร · หน้า dashboard
# (useRankingData) ก็เรียกซ้ำ endpoint เดียวกันหลังล็อกอินแล้วเช่นกัน
#
# อ่านจาก urban_ndvi_annual (เขต built-up) ไม่ใช่ ndvi_annual ทั้งจังหวัด เพราะค่าทั้ง
# จังหวัดนับป่า/เกษตรรวมด้วย ต่ำสุดยังได้ ~87 m²/คน อันดับจึงไม่สะท้อนความต่างจริง
# กรอง district IS NULL — ตารางนี้เก็บแถวระดับจังหวัดและอำเภอปนกัน
@app.get("/analysis/ranking", response_model=RankingResponse)
def get_ranking(year: OptionalYearParam = None):
    year = resolve_year(year)
    result = supa_call(lambda s: s.table("urban_ndvi_annual")
                       .select("province,ndvi_mean_urban,green_share_in_urban_pct,"
                               "green_in_urban_km2,urban_area_km2,population_urban,"
                               "m2_per_person_urban,year,created_at")
                       .eq("year", year)
                       .is_("district", "null")
                       .execute())
    data = drop_unfinished(result.data, strip=True)
    rankable = [r for r in data if r.get("m2_per_person_urban") is not None]
    ranked = sorted(rankable, key=lambda x: x["m2_per_person_urban"])
    for i, row in enumerate(ranked):
        row["rank"] = i + 1
    # นับว่ากี่จังหวัดอยู่เหนือ/ใต้ค่าอ้างอิง 10 m²/คน ไม่ใช่การตัดสินผ่าน/ไม่ผ่าน
    above = sum(1 for r in rankable if r["m2_per_person_urban"] >= WHO_STANDARD_M2)
    below = len(rankable) - above
    return {
        "year": year,
        "total_cached": len(rankable),
        "above_who_reference_count": above,
        "below_who_reference_count": below,
        "data": ranked,
    }

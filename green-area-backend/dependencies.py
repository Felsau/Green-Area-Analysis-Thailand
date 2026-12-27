from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Annotated
from fastapi import Header, HTTPException, Query
from supabase import create_client, Client
from dotenv import load_dotenv
from datetime import datetime, timezone
import httpx
import jwt
from jwt import PyJWKClient
import json
import logging
import os
import secrets
import time

load_dotenv()
logger = logging.getLogger(__name__)

CURRENT_YEAR = datetime.now().year
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")
# ค่าอ้างอิง m²/คน = เป้าหมาย Green Bangkok 2030 (10 m²/คน) · ค่า "WHO 9" ไม่พบในเอกสาร WHO จึงเลิกใช้
# ชื่อตัวแปรและฟิลด์ API (*_who_reference_count) คงไว้ตามเดิมเพื่อไม่ให้สัญญา API เปลี่ยน
WHO_STANDARD_M2 = 10

# ปี WorldPop (GP/100m/pop) ที่ใช้คำนวณประชากร — coverage ใน GEE = 2000–2020
# 2021 ไม่มีจริงสำหรับ THA → default 2020 (ปีล่าสุด) · override ผ่าน env ได้
# นิยามที่เดียวให้ทั้ง /recommend (scoring) และ /analysis/urban-subset ใช้ร่วมกัน กันค่า drift
WORLDPOP_YEAR = int(os.getenv("WORLDPOP_YEAR", "2020"))

# Cache schema version — bump เมื่อเปลี่ยน compute logic ที่ทำให้ค่าเก่าไม่ valid
# (เช่น เพิ่ม water mask, เปลี่ยน NDVI threshold)
# _is_stale() จะถือว่า row ที่ cache_version < CURRENT_CACHE_VERSION = stale
# v1 → v2: เปลี่ยน cloud masking จาก QA60 เป็น Cloud Score+ (gee_utils) → NDVI ทุกค่า
#          ที่ cache ด้วย QA60 (โดยเฉพาะปี 2022–2024 ที่ QA60 ว่าง) ถือว่า stale
# v2 → v3: สามเรื่องที่ทำให้ค่าที่ cache ไว้ไม่ตรงกับวิธีคำนวณปัจจุบัน
#          (1) LST mask QA_PIXEL ครบ 4 bit (เพิ่ม Dilated Cloud + Cirrus) — เดิมขอบเมฆ
#              กับเมฆบางรั่วเข้า median ทำให้ค่าต่ำกว่าจริง · วัด 4 จังหวัด ปี 2024
#              ได้ +0.10 ถึง +0.43 °C โดยพื้นที่ที่มีข้อมูลไม่ลดลงเลย
#          (2) เกณฑ์เมฆ Sentinel-2 รวมมาที่ gee_utils.s2_clean_collection ที่เดียว —
#              เดิมกราฟรายเดือน/urban/tiles ใช้ < 80% ส่วนค่ารายปีใช้ < 20% ค่าที่
#              cache ไว้จากเส้นทางเหล่านั้นจึงมาจาก composite คนละชุดกับค่ารายปี
#          (3) urban subset อ่าน WorldCover แบบสัดส่วน (fractional) แทน mask ที่อ่าน
#              ผ่าน pyramid MODE → ประชากรในเขตเมืองเปลี่ยน −2.8 ถึง −5.5%
#              (กรุงเทพฯ ปี 2024: 30.64 → 32.25 m²/คน)
CURRENT_CACHE_VERSION = 3

# NDVI annual v4: dense_area_pct/km2 now count pixels with NDVI >= 0.6
# instead of NDVI > 0.5. Keep monthly NDVI, LST and urban caches at v3:
# their compute logic and values did not change.
NDVI_ANNUAL_CACHE_VERSION = 4

# Recommend cache version — แยกจาก CURRENT_CACHE_VERSION (NDVI/LST/urban) เพราะ
# compute logic ของ /recommend เปลี่ยนคนละจังหวะ · bump เมื่อแก้ priority/plantable/
# impact logic ที่ทำให้ค่า cache เก่าไม่ valid · v1 = plantability mask (ESA WorldCover)
# + Cloud Score+ NDVI + relative-LST anomaly · row เก่าถูก migration 008 ตั้งเป็น 0 → stale
# v1 → v2: unmask(0) ให้ ndvi_deficit → priority นิยามครบทุก pixel แม้ S2 median masked
#          (heatmap ไม่เป็นรู) ทำให้ top_locations/impact ที่ cache ด้วย v1 ต่างไป → stale
# v2 → v3: เพิ่มปัจจัยที่ 4 access_need (ระยะถึงพื้นที่สีเขียวเดิม) + rebalance default
#          weights → priority/top_locations เปลี่ยน → row ที่ cache ด้วย v2 stale
# v3 → v4: ปักหมุด scale ของ fastDistanceTransform (access_need) ให้ distance เป็นเมตรจริง
#          ไม่เพี้ยนตาม scale → access_need (จึง priority/top_locations) ที่ cache ด้วย v3 stale
# v4 → v5: top_locations เปลี่ยนวิธี sample — คัด priority เปอร์เซ็นไทล์สูง (เฉพาะ plantable)
#          ก่อนแล้วทุ่ม sample ลงโซน hotspot + seed คงที่ (เดิมสุ่มทั่ว geom จับ pixel สูงสุด
#          จริงพลาดในจังหวัดใหญ่) → top_locations ที่ cache ด้วย v4 ต่างไป → stale
# v5 → v6: เพิ่มปัจจัย peri-urban (โอกาสลดร้อนสูงสุดที่ขอบเมืองกำลังขยาย, จาก Moukomla
#          et al. 2026) เป็น slice คงที่ W_PERI ใน priority → heatmap/top_locations ที่
#          cache ด้วย v5 ต่างไป (+ factors เพิ่ม peri_urban) → stale
# v6 → v7: top_locations ติดป้าย landuse (ประเภทการใช้ที่ดิน 5 ประเภทตาม LDD จาก
#          Dynamic World — ดู landuse.py) ต่อจุด · คะแนน/ตำแหน่งไม่เปลี่ยน แต่ row
#          v6 ไม่มี field นี้ → recompute ให้ครบ
# v7 → v8: ระบบปลูกใช้ land use จริง — ป้าย landuse ต่อจุดเพิ่ม `guidance` (แนวทาง
#          การปลูกตามประเภทที่ดิน) และ impact เพิ่ม `plantable_landuse` (breakdown
#          พื้นที่ควรปลูกตามประเภทที่ดิน) · คะแนน/ตำแหน่งไม่เปลี่ยน แต่ row v7
#          ไม่มีสอง field นี้ → recompute ให้ครบ
# v8 → v9: เพิ่มปัจจัยที่ 6 feasibility (ความง่ายในการปลูก — ที่ดินง่าย/ยาก + ลาดชัน
#          เป็น slice คงที่ W_FEAS ใน priority, FR-26) → heatmap/top_locations ที่
#          cache ด้วย v8 ต่างไป (+ factors เพิ่ม feasibility) → stale
# v9 → v10: สองเรื่อง (1) ตรวจ plantable ซ้ำที่พิกัดจริง (10 m) ก่อนคืนจุดแนะนำ —
#          เดิมกรองที่ระดับเซลล์ 200 m เท่านั้น ทำให้จุดที่คืนมาตกบนอาคาร/ป่าเดิมได้
#          (วัดจริง 12 จังหวัด ปี 2024 พบ 29/100 จุด เหลือ 0/100 หลังแก้) →
#          top_locations ที่ cache ด้วย v9 มีจุดที่ปลูกจริงไม่ได้ปนอยู่
#          (2) พันธุ์ไม้แต่ละชนิดแนบ `verification` (BGCI/Kew WCVP/GBIF) → row v9
#          ไม่มีฟิลด์นี้ การ์ดพันธุ์ไม้จะไม่มีแหล่งอ้างอิงแสดง
# v10 → v11: สองเรื่องที่เปลี่ยนทั้งคะแนนและพื้นที่ที่แนะนำ
#          (1) ndvi_deficit ใช้เกณฑ์เมฆเดียวกับค่า NDVI ที่หน้าเว็บแสดง (เดิม < 80%
#              ขณะที่ค่าที่แสดงใช้ < 20%) → คะแนน priority ทุกพิกเซลขยับ
#          (2) เกณฑ์ "ควรปลูกจริง" 0.5 → 0.35 (impact.PRIORITY_THRESHOLD) — 0.5 สูงกว่า
#              เปอร์เซ็นไทล์ที่ 99 ของจังหวัดชนบททุกแห่งที่วัด (ขอนแก่นปลูกได้ 7,420 km²
#              แต่ผ่านเกณฑ์ 9.3 km² = 0.13%) → พื้นที่/จำนวนต้น/CO₂/มูลค่า เปลี่ยนทั้งชุด
#              (กรุงเทพฯ ปี 2024: 14.30 → 74.44 km²)
# การตรวจจุดกับแปลง LDD ไม่ได้ขยับเลขนี้ — แถวของจังหวัดที่มี LDD ดูจากป้าย `ldd` ของจุดแทน
#          (ldd.ldd_row_usable) ถ้าขยับ แถวของจังหวัดที่ไม่มี LDD จะถูกทิ้งไปคำนวณใหม่ทั้งที่ผลเท่าเดิม
RECOMMEND_CACHE_VERSION = 11
MONTH_NAMES = ['ม.ค.', 'ก.พ.', 'มี.ค.', 'เม.ย.', 'พ.ค.', 'มิ.ย.',
               'ก.ค.', 'ส.ค.', 'ก.ย.', 'ต.ค.', 'พ.ย.', 'ธ.ค.']

# ขอบเขตปีที่ยอมรับได้ — Sentinel-2 เริ่ม 2015, Landsat 8 เริ่ม 2013
# เลือก 1980 เป็น lower bound เผื่อ dataset อื่นในอนาคต, +1 เผื่อปีหน้าตอน rollover
YEAR_MIN = 1980
YEAR_MAX = CURRENT_YEAR + 1
YearParam = Annotated[int, Query(
    ge=YEAR_MIN, le=YEAR_MAX,
    description=f"ปี ค.ศ. ระหว่าง {YEAR_MIN}–{YEAR_MAX}",
)]

# Query param ปีที่ "ไม่ระบุ = ปีล่าสุดที่ครบปี" — ต่างจาก YearParam ตรงที่ endpoint ต้อง
# เรียก resolve_year(year) เองในตัว function แทนการพึ่ง default ค่าคงที่ (ดู
# resolve_year ด้านล่างว่าทำไม `= CURRENT_YEAR` ตรงๆ ถึงมีปัญหา)
OptionalYearParam = Annotated[int | None, Query(
    ge=YEAR_MIN, le=YEAR_MAX,
    description=f"ปี ค.ศ. ระหว่าง {YEAR_MIN}–{YEAR_MAX} (ไม่ระบุ = ปีล่าสุดที่ครบปี)",
)]


def latest_full_year() -> int:
    """ปีล่าสุดที่มีภาพดาวเทียมครบ 12 เดือน = ปีปฏิทินก่อนหน้า ณ เวลาที่เรียก.

    ปีปัจจุบันยังไม่จบ composite รายปีจึงมาจากภาพเท่าที่ถ่ายได้ถึงวันนี้ ต้นเดือนมกราคม
    มีแค่ไม่กี่วัน (ทดสอบผู้ใช้ 5-7 ม.ค. 2027 จะเจอปี 2027 ที่แทบไม่มีภาพ) ค่าเริ่มต้น
    ทุกที่จึงใช้ปีนี้ ส่วนปีปัจจุบันยังขอได้ถ้าส่ง year มาเอง
    """
    return datetime.now().year - 1


def row_created_at(row: dict) -> datetime | None:
    """created_at ของแถว cache เป็นเวลา UTC · None = ไม่มีหรืออ่านไม่ออก (legacy, ข้อมูลทดสอบ)"""
    try:
        at = datetime.fromisoformat(str(row.get("created_at")).replace("Z", "+00:00"))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def computed_before_year_end(row: dict) -> bool:
    """แถว cache ของปี Y ที่คำนวณตอนปี Y ยังไม่จบ และตอนนี้ปี Y จบแล้ว → ต้องคำนวณใหม่.

    ค่าของปีที่ยังไม่จบมาจากภาพเท่าที่ถ่ายได้ถึงวันคำนวณ ถ้าไม่ทิ้ง พอขึ้นปีใหม่ปีนั้นจะ
    กลายเป็นปีเริ่มต้นของหน้าเว็บ (latest_full_year) โดยยังแสดงค่าจากภาพไม่ครบปีไปตลอด
    endpoint ลบแถวเก่าแล้ว insert แถวใหม่ created_at จึงเป็นเวลาคำนวณล่าสุดเสมอ แถวที่
    คำนวณหลังปีจบแล้วจึงไม่วนคำนวณซ้ำ · เส้นแบ่ง 1 ม.ค. ปีถัดไป UTC (วันที่ของภาพ)
    แถวที่ไม่มี year หรือ created_at (legacy, ข้อมูลทดสอบ) ไม่นับ
    """
    year, at = row.get("year"), row_created_at(row)
    if not year or at is None:
        return False
    year_end = datetime(int(year) + 1, 1, 1, tzinfo=timezone.utc)
    return at < year_end <= datetime.now(timezone.utc)


def monthly_row_outdated(row: dict) -> bool:
    """แถว cache รายเดือนที่ต้องคำนวณใหม่ เพราะมีเดือนที่จบไปแล้วหลังจากที่คำนวณ.

    ปีที่จบแล้วใช้กฎเดียวกับ computed_before_year_end · ปีที่ยังไม่จบ แถวที่คำนวณก่อนวันที่ 1
    ของเดือนนี้ยังไม่มีเดือนล่าสุด หรือมีค่าจากภาพไม่ครบเดือน ถ้าไม่ทิ้งจะค้างอย่างนั้นจนสิ้นปี
    แต่ละแถวจึงคำนวณใหม่อย่างมากเดือนละครั้ง และเฉพาะเมื่อมีคนเปิดดู
    """
    if computed_before_year_end(row):
        return True
    year, at, now = row.get("year"), row_created_at(row), datetime.now(timezone.utc)
    return bool(year) and at is not None and int(year) == now.year and (
        at < datetime(now.year, now.month, 1, tzinfo=timezone.utc))


def drop_unfinished(rows: list[dict], strip: bool = False) -> list[dict]:
    """ตัดแถวที่ computed_before_year_end ออก สำหรับ endpoint ที่อ่าน cache อย่างเดียว
    (คำนวณใหม่เองไม่ได้ จึงถือเหมือนยังไม่มีค่า) · strip=True ตัด created_at ออกจาก
    แถวที่เหลือด้วย เมื่อ endpoint ส่งแถวออกไปตรง ๆ"""
    kept = [r for r in rows if not computed_before_year_end(r)]
    if strip:
        kept = [{k: v for k, v in r.items() if k != "created_at"} for r in kept]
    return kept


def resolve_year(year: int | None) -> int:
    """คืน year ถ้าถูกส่งมา ไม่งั้นคืนปีล่าสุดที่ครบปี (latest_full_year) ณ เวลาที่เรียก.

    ใช้คู่กับ OptionalYearParam แทนการปล่อยให้ `year: YearParam = CURRENT_YEAR`
    เป็น default ตรงๆ — CURRENT_YEAR ถูกคำนวณครั้งเดียวตอน import module (ตรึงไว้
    ตลอดอายุ process) ถ้า deploy รันข้ามคืน 31 ธ.ค. โดยไม่ restart endpoint ที่ผู้ใช้
    ไม่ได้ส่ง year มาเองจะยังคำนวณ/คืนข้อมูลของปีเก่าต่อไปเรื่อยๆ จนกว่าจะ deploy ใหม่
    """
    return year if year is not None else latest_full_year()


# น้ำหนัก priority (NDVI/LST/pop) — บังคับ 0–1 ตั้งแต่ชั้น validation กัน
# ค่าติดลบที่ผ่าน normalize_weights() (total > 0) แล้วได้ priority image พิกล
# โดยไม่มี error · ค่าจะถูก normalize ให้รวมเป็น 1 อีกชั้นใน scoring
WeightParam = Annotated[float, Query(
    ge=0, le=1,
    description="น้ำหนัก 0–1 (normalize รวมเป็น 1 อัตโนมัติ)",
)]


def _unauthenticated() -> HTTPException:
    return HTTPException(status_code=401, detail="กรุณาเข้าสู่ระบบใหม่อีกครั้ง")


def _auth_unavailable() -> HTTPException:
    """ยังไม่รู้ว่า token ใช้ได้ไหมเพราะติดต่อ Supabase ไม่ได้ — ต่างจาก token ใช้ไม่ได้
    ตอบ 503 เพื่อให้หน้าเว็บลองซ้ำเอง ไม่ใช่บอกให้เข้าสู่ระบบใหม่ทั้งที่เข้าใหม่ก็ไม่ช่วย
    """
    return HTTPException(status_code=503,
                         detail="ตรวจสอบการเข้าสู่ระบบไม่ได้ชั่วคราว กรุณาลองอีกครั้ง")


# เผื่อนาฬิกาคลาดกัน และเผื่อคำขอที่ค้างรอเซิร์ฟเวอร์ตื่นจน token หมดอายุกลางทาง
JWT_LEEWAY_S = 60


def _log_token_rejected(token: str, err: Exception) -> None:
    """บันทึกว่าไม่รับ token เพราะอะไร · 25 ธ.ค. 2569 เซิร์ฟเวอร์ตอบ 401 ทั้ง 33 คำขอหลังตื่น
    รอบหนึ่ง แล้วหาสาเหตุย้อนหลังไม่ได้เพราะไม่มี log · ลงแค่ชนิด error กับ iat/exp ที่ห่าง
    จากนาฬิกาเครื่องนี้กี่วินาที (iat เป็นบวก = นาฬิกาเครื่องนี้ช้า) ไม่ลงตัว token หรืออีเมล
    """
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
        now = time.time()
        times = " ".join(f"{k}{claims[k] - now:+.0f}s" for k in ("iat", "exp"))
    except Exception:
        times = "อ่านเวลาใน token ไม่ได้"
    logger.warning("🔑 ไม่รับ token: %s (%s)", type(err).__name__, times)


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    jwks_url = f"{SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)


def _verify_jwt_locally(token: str) -> dict | None:
    """ตรวจ Supabase access token ในเครื่องด้วย public key จาก Supabase JWKS —
    ไม่ยิง network ไป Supabase Auth ทุก request (ต่างจาก auth.get_user() เดิม)

    ใช้ได้เฉพาะโปรเจกต์ที่เปิด asymmetric signing keys (ES256/RS256) เพราะ JWKS
    ไม่ publish shared secret ของโปรเจกต์ legacy ที่เซ็นด้วย HS256 · คืน payload
    (dict) ถ้าตรวจผ่าน · None ถ้าตรวจไม่ได้เลย (ให้ caller fallback ไป network) ·
    raise _unauthenticated() ถ้า JWKS ยืนยันแล้วว่า token หมดอายุ/ปลอม — ไม่ต้อง
    fallback ไป network ซ้ำเพราะผลตรงกันแน่นอน
    """
    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
    except Exception as e:
        # ไม่มี key ที่ตรง kid (โปรเจกต์ legacy HS256) หรือดึง JWKS ไม่สำเร็จ → fallback
        logger.warning("🔑 ตรวจ token ในเครื่องไม่ได้ (%s) ถาม Supabase แทน", type(e).__name__)
        return None
    try:
        # verify_iat=False: ค่าเริ่มต้นของ PyJWT ไม่รับ token ที่ iat อยู่ในอนาคตแม้วินาทีเดียว
        # นาฬิกาเซิร์ฟเวอร์ช้ากว่า Supabase นิดเดียว คนที่เพิ่งล็อกอินก็โดน 401 ทั้งที่ลายเซ็นถูกต้อง
        # ลายเซ็นยืนยันแล้วว่า Supabase เป็นคนออก เวลาที่ออกจึงไม่ใช่เรื่องสิทธิ์ · exp ยังตรวจตามเดิม
        return jwt.decode(token, signing_key.key, algorithms=["ES256", "RS256"],
                          audience="authenticated", leeway=JWT_LEEWAY_S,
                          options={"verify_iat": False})
    except jwt.InvalidTokenError as e:
        _log_token_rejected(token, e)
        raise _unauthenticated()


def require_user(authorization: str | None = Header(default=None)) -> dict:
    """ตรวจ Supabase access token (Authorization: Bearer <jwt>) จาก session ฝั่ง
    frontend (supabase-js) → คืน {"id", "email"} ของผู้ใช้ที่ล็อกอินอยู่.

    ลอง verify ในเครื่องก่อน (_verify_jwt_locally, เร็ว — ไม่มี network round-trip)
    ถ้าใช้ไม่ได้ (โปรเจกต์ legacy HS256) → fallback ไป get_supabase().auth.get_user(jwt)
    ซึ่งส่ง jwt ของผู้ใช้ตรงไปแทนที่ client's own key สำหรับ call นี้ครั้งเดียว — ไม่ได้ยกระดับสิทธิ์
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise _unauthenticated()
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise _unauthenticated()

    if SUPABASE_URL:
        payload = _verify_jwt_locally(token)
        if payload is not None:
            user_id = payload.get("sub")
            if not user_id:
                raise _unauthenticated()
            return {"id": user_id, "email": payload.get("email")}

    try:
        resp = get_supabase().auth.get_user(token)
    except Exception as e:
        # 4xx = Supabase ตอบแล้วว่าไม่รับ token นี้ · นอกนั้น (เน็ตขาด, 429, 5xx) คือยังไม่รู้คำตอบ
        status = getattr(e, "status", None) or 0
        if 400 <= status < 500 and status != 429:
            _log_token_rejected(token, e)
            raise _unauthenticated()
        logger.error("🔑 ถาม Supabase เรื่อง token ไม่สำเร็จ: %s", type(e).__name__)
        raise _auth_unavailable()
    user = getattr(resp, "user", None)
    if not user:
        raise _unauthenticated()
    return {"id": user.id, "email": user.email}


def current_admin(x_admin_token: str | None = Header(default=None),
                  authorization: str | None = Header(default=None)) -> dict | None:
    """อนุญาตถ้า (1) X-Admin-Token ตรง ADMIN_TOKEN (script/CI) หรือ (2) ผู้ใช้
    ล็อกอินที่มี profiles.role = 'admin' (ใช้งานผ่านหน้าเว็บด้วยบัญชีตัวเอง โดย
    ไม่ต้องพก ADMIN_TOKEN แยก) — ใช้กับ endpoint admin ที่ควรกดได้จากในแอปด้วย

    คืน {"id", "email"} ของแอดมินที่ล็อกอิน · คืน None เมื่อผ่านด้วย X-Admin-Token
    (สคริปต์/CI ไม่มีตัวตนผู้ใช้) — endpoint ที่ต้องรู้ว่า "ใครกด" เช่น กันแอดมิน
    ลดสิทธิ์ตัวเองจนไม่มีใครเข้าจัดการระบบได้ ให้ Depends ตัวนี้แทน
    """
    if x_admin_token and ADMIN_TOKEN and secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        return None
    if authorization:
        user = require_user(authorization)
        result = supa_call(lambda s: s.table("profiles").select("role")
                           .eq("id", user["id"]).limit(1).execute())
        if result.data and result.data[0].get("role") == "admin":
            return user
    raise HTTPException(status_code=401, detail="Unauthorized")


def require_admin(x_admin_token: str | None = Header(default=None),
                  authorization: str | None = Header(default=None)) -> None:
    """เหมือน current_admin แต่ไม่คืนตัวตน — ใช้เป็น dependency กั้น endpoint เฉย ๆ"""
    current_admin(x_admin_token, authorization)


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("SUPABASE_URL / SUPABASE_KEY ไม่ถูกตั้งค่าใน .env")
    return create_client(SUPABASE_URL, SUPABASE_KEY)


# httpx exceptions ที่บ่งชี้ว่า connection ตายระหว่างทาง
# (Supabase / Cloudflare ตัด idle connection แต่ httpx ยัง pool ค้างไว้)
_TRANSIENT_ERRORS = (
    httpx.RemoteProtocolError,
    httpx.ReadError,
    httpx.WriteError,
    httpx.ConnectError,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
)


def internal_error(message: str = "เกิดข้อผิดพลาดภายในระบบ — ดู logs สำหรับรายละเอียด"):
    """สร้าง HTTPException 500 ที่ไม่ leak stack trace/secrets ไป client
    เรียก helper นี้แทน `HTTPException(500, detail=str(e))` ทุกที่"""
    return HTTPException(status_code=500, detail=message)


def worldpop_unavailable_error(year: int = WORLDPOP_YEAR):
    """HTTPException 503 มาตรฐานเมื่อ WorldPop ไม่มีปีที่ตั้งไว้ใน GEE catalog.

    ข้อความเดียวกันทุก path (recommend / urban-subset / custom-area) กัน drift —
    WorldPop ขาด = config issue ฝั่ง server (WORLDPOP_YEAR) ไม่ใช่เรื่องของปีที่ผู้ใช้ขอ
    คู่กับ gee_utils.worldpop_pop_collection ที่ build collection"""
    return HTTPException(status_code=503, detail=(
        f"WorldPop ปี {year} ไม่มีในระบบ — ตั้งค่า WORLDPOP_YEAR "
        "เป็นปีที่มีข้อมูลใน GEE catalog (ปกติ 2000–2020)"
    ))


def supa_call(builder_fn, retries: int = 1):
    """เรียก Supabase พร้อม retry เมื่อเจอ stale connection.

    Args:
        builder_fn: callable(supabase_client) -> APIResponse
                    ต้องสร้าง query chain ใหม่ทุกครั้ง เพราะหลัง disconnect
                    client ตัวเก่าใช้ไม่ได้แล้ว
        retries:    จำนวนครั้งที่ retry เพิ่มเติม (default 1 → รวมทั้งหมด 2 ครั้ง)
    """
    last_exc = None
    for attempt in range(retries + 1):
        try:
            return builder_fn(get_supabase())
        except _TRANSIENT_ERRORS as e:
            last_exc = e
            if attempt < retries:
                logger.warning("⚠️  Supabase %s: %s — recreate client + retry (%d/%d)",
                               type(e).__name__, e, attempt + 1, retries)
                # ทิ้ง client เก่าทั้ง connection pool แล้วสร้างใหม่ในรอบถัดไป
                get_supabase.cache_clear()
                time.sleep(0.3 * (attempt + 1))  # backoff สั้นๆ
                continue
            raise
    # ไม่ควรมาถึง — แต่กัน type checker
    raise last_exc  # type: ignore[misc]


def gather(*funcs):
    """รัน callable หลายตัวขนานกันใน thread แล้วคืนผลตามลำดับเดิม.

    ใช้กับ endpoint ที่ query DB หลายตารางแบบไม่พึ่งผลกัน (เช่น NDVI + LST รายอำเภอ) —
    httpx.Client ที่ supabase-py ใช้ thread-safe จึง share client ข้าม thread ได้ ·
    exception จาก func ใดๆ จะ propagate ออกมา (error handling เดิมไม่เปลี่ยน)
    """
    with ThreadPoolExecutor(max_workers=len(funcs)) as ex:
        futures = [ex.submit(fn) for fn in funcs]
        return [f.result() for f in futures]


def get_population(province_name: str, year: int) -> tuple[int | None, int | None]:
    """คืน (population, population_year) ของจังหวัด.

    ถ้าปีที่ขอไม่มีใน province_population → fallback ไปปีล่าสุดที่มี แล้ว *คืนปีจริง*
    ที่ใช้มาด้วย เพื่อให้ caller บอกผู้ใช้ได้ว่า m²/คน คำนวณบนประชากรปีไหน (NDVI อาจ
    เป็นคนละปี เช่น ขอ NDVI 2024 แต่ประชากรมีถึง 2022) · คืน (None, None) ถ้าไม่มี
    ข้อมูลประชากรของจังหวัดนี้เลย
    ใช้ supa_call เพื่อให้ได้ retry-on-disconnect — ไม่ต้องรับ Client มาเองแล้ว"""
    result = supa_call(lambda s: s.table("province_population")
                       .select("population,year")
                       .eq("province", province_name)
                       .eq("year", year)
                       .execute())
    if result.data:
        return result.data[0]["population"], year
    fallback = supa_call(lambda s: s.table("province_population")
                         .select("population,year")
                         .eq("province", province_name)
                         .order("year", desc=True)
                         .limit(1)
                         .execute())
    if fallback.data:
        return fallback.data[0]["population"], fallback.data[0]["year"]
    return None, None


BACKEND_ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND_DATA_DIR = os.path.join(BACKEND_ROOT, 'data')
# legacy dev-local path — รองรับ monorepo workflow ที่ frontend/backend อยู่คู่กัน
LEGACY_FRONTEND_PUBLIC = os.path.join(BACKEND_ROOT, '..',
                                      'green-area-frontend', 'public')


def _validate_geojson_path(path: str) -> str:
    """Resolve + validate ว่าเป็นไฟล์ .json ที่อ่านได้ (ป้องกัน path traversal)"""
    resolved = os.path.realpath(path)
    if not os.path.isfile(resolved):
        raise FileNotFoundError(f"ไม่พบไฟล์: {path} (resolved: {resolved})")
    if not resolved.lower().endswith('.json'):
        raise ValueError(f"GeoJSON path ต้องลงท้ายด้วย .json: {resolved}")
    return resolved


def _resolve_geojson_path(env_var: str, fallback_name: str) -> str | None:
    """หา path ของ geojson ตามลำดับ:
       1) env var override → 2) backend/data/ → 3) ../green-area-frontend/public/ (legacy)

    ทุก path ผ่าน _validate_geojson_path กัน path traversal/symlink + ไฟล์ไม่ใช่ .json
    Return None ถ้าหาไม่เจอเลย (caller ตัดสินใจว่าจะ warn หรือ raise)

    env override ที่ตั้งมาแต่ใช้ไม่ได้ = **raise ทันที ไม่ fallback** — การตั้ง env นี้
    เป็นการสั่งอย่างชัดเจนว่า "ใช้ไฟล์นี้" ถ้าเงียบแล้วถอยไปใช้ candidate ถัดไป ผู้ดูแล
    ที่พิมพ์ path ผิดจะเห็นระบบทำงานได้ปกติแล้วเข้าใจว่าตั้งค่าสำเร็จ ทั้งที่ระบบกำลังอ่าน
    ไฟล์อื่น (หรือชุดข้อมูลคนละชุด) อยู่ — ปัญหาชนิดที่หายากที่สุดเวลาไล่ทีหลัง
    """
    override = os.getenv(env_var)
    if override:
        try:
            return _validate_geojson_path(override)
        except (FileNotFoundError, ValueError) as e:
            raise RuntimeError(
                f"env {env_var} ตั้งไว้เป็น '{override}' แต่ใช้ไม่ได้: {e} · "
                f"แก้ path ให้ถูก หรือ unset {env_var} เพื่อให้ระบบใช้ "
                f"green-area-backend/data/{fallback_name} ตามค่าปกติ"
            ) from e

    for cand in (os.path.join(BACKEND_DATA_DIR, fallback_name),
                 os.path.join(LEGACY_FRONTEND_PUBLIC, fallback_name)):
        try:
            return _validate_geojson_path(cand)
        except (FileNotFoundError, ValueError):
            continue
    return None


def _load_province_geometries() -> dict:
    path = _resolve_geojson_path('THAILAND_GEOJSON_PATH', 'thailand.json')
    if not path:
        raise RuntimeError(
            "ไม่พบ thailand.json — วางที่ green-area-backend/data/thailand.json "
            "หรือตั้ง env THAILAND_GEOJSON_PATH"
        )
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    return {feat['properties']['name']: feat['geometry'] for feat in data['features']}


def _load_district_geometries() -> dict:
    path = _resolve_geojson_path('DISTRICTS_GEOJSON_PATH', 'thailand_districts.json')
    if not path:
        # ไฟล์นี้ถูก commit ไว้ที่ data/ แล้ว — หาไม่เจอ = image/checkout ไม่สมบูรณ์
        # ไม่ใช่สภาพปกติที่ยอมรับได้ · ไม่ raise เพราะจะพาระดับจังหวัดที่ยังใช้ได้ล่มไปด้วย
        # แต่ต้อง log ระดับ ERROR พร้อมบอกผลกระทบตรง ๆ ไม่ใช่ warning กลาง ๆ ที่คนเลื่อนผ่าน
        logger.error(
            "❌ ไม่พบ thailand_districts.json — endpoint ระดับอำเภอทุกตัวจะคืน 404 · "
            "ต้องมีที่ green-area-backend/data/thailand_districts.json (อยู่ใน git) "
            "หรือรัน generate_districts.py + add_district_th_names.py ใหม่"
        )
        return {}
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    result = {}
    for feat in data['features']:
        p = feat['properties'].get('province', '')
        d = feat['properties'].get('name', '')
        if p and d:
            result[(p, d)] = feat['geometry']
    return result


def load_thailand_geojson_raw() -> dict | None:
    """โหลด thailand.json ดิบ (ทั้ง FeatureCollection) — ใช้ใน maps.py สำหรับ render
    mini-map. กลับ None ถ้าไม่เจอไฟล์"""
    path = _resolve_geojson_path('THAILAND_GEOJSON_PATH', 'thailand.json')
    if not path:
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


PROVINCE_GEOMETRIES = _load_province_geometries()
logger.info("✅ โหลดขอบเขต %d จังหวัดจาก GADM", len(PROVINCE_GEOMETRIES))


def ensure_province(province_name: str) -> None:
    """Raise 404 ถ้าจังหวัดไม่อยู่ใน PROVINCE_GEOMETRIES.

    รวม guard ที่ทุก endpoint ระดับจังหวัดเคยเขียนซ้ำ ให้สถานะ/ข้อความ
    อยู่ที่เดียว — เรียกแทน `if province_name not in PROVINCE_GEOMETRIES: raise ...`
    """
    if province_name not in PROVINCE_GEOMETRIES:
        raise HTTPException(status_code=404, detail=f"ไม่พบจังหวัด '{province_name}'")

DISTRICT_GEOMETRIES = _load_district_geometries()
logger.info("✅ โหลดขอบเขต %d อำเภอ", len(DISTRICT_GEOMETRIES))


def get_province_geom(province_name: str) -> dict:
    """คืน geometry ของจังหวัด หรือ raise 404 ถ้าไม่เจอ.

    เหมือน ensure_province แต่คืน geom กลับมาด้วย — ใช้แทน pattern
    `geom = PROVINCE_GEOMETRIES.get(...); if not geom: raise 404` ที่ endpoint
    ระดับจังหวัดเขียนซ้ำ เมื่อยังต้องใช้ geom ต่อ
    """
    geom = PROVINCE_GEOMETRIES.get(province_name)
    if not geom:
        raise HTTPException(status_code=404, detail=f"ไม่พบจังหวัด '{province_name}'")
    return geom


def get_district_geom(province_name: str, district_name: str) -> dict:
    """คืน geometry ของอำเภอ หรือ raise 404 ถ้าไม่เจอ — คู่กับ get_province_geom."""
    geom = DISTRICT_GEOMETRIES.get((province_name, district_name))
    if not geom:
        raise HTTPException(
            status_code=404,
            detail=f"ไม่พบอำเภอ '{district_name}' ในจังหวัด '{province_name}'")
    return geom


def ensure_district(province_name: str, district_name: str) -> None:
    """Raise 404 ถ้าอำเภอไม่อยู่ใน DISTRICT_GEOMETRIES — คู่กับ ensure_province
    (validate อย่างเดียว ไม่คืน geom · ใช้ใน endpoint ที่ไม่ต้องใช้ geom เช่น timeseries)"""
    if (province_name, district_name) not in DISTRICT_GEOMETRIES:
        raise HTTPException(
            status_code=404,
            detail=f"ไม่พบอำเภอ '{district_name}' ในจังหวัด '{province_name}'")

"""เกณฑ์ "พื้นที่สีเขียวเพียงพอ" รายจังหวัดตามกฎ 3-30-300 (คอมเมนต์อาจารย์ 27 พ.ย. 2569)

ทำไมไม่ใช้ m²/คน: m2_per_person_urban นับพืชพรรณทุกชนิดในเขตเมือง ทุกจังหวัดจึงเกิน
เกณฑ์แบบ m²/คนที่มีแหล่งอ้างอิงทุกตัว (ต่ำสุด กทม. ~36 m²/คน ค่ากลาง ~950 m²/คน ปี 2025)
แผนที่จะเป็นสีเดียวทั้งประเทศ · ขา 3-30-300 ที่ดาวเทียมวัดได้มีสองขา:

  "30"  เรือนยอดไม้ปกคลุม ≥ 30% (Konijnendijk 2023) — canopy_pct จาก ndvi_annual.canopy
        (ESA WorldCover 2021 ทั้งจังหวัด · ดู canopy.py) มีครบทุกจังหวัดที่ warm แล้ว
  "300" % ประชากรที่อยู่ในระยะ 300 ม. จากต้นไม้ — access_300m (ดู access.py) ข้อมูล
        WorldCover/WorldPop เป็น epoch คงที่ จึงใช้แถวล่าสุดที่ cache_version ปัจจุบัน
        ของจังหวัดนั้นได้ไม่ว่าจะเก็บไว้ใต้ปีไหน

endpoint นี้อ่าน cache อย่างเดียว ไม่เรียก GEE · จังหวัดที่ยังไม่มีค่าได้ None (ไม่เดาค่าแทน)
การนับว่าผ่านกี่ขาทำที่หน้าเว็บ (utils/sufficiency.js) ที่เดียว
"""
import logging

from fastapi import APIRouter

from canopy import CANOPY_TARGET_PCT, WORLDCOVER_EPOCH_YEAR
from dependencies import (supa_call, resolve_year, CURRENT_CACHE_VERSION, OptionalYearParam,
                          drop_unfinished)
from .access import ACCESS_DISTANCE_M

router = APIRouter()
logger = logging.getLogger(__name__)


def _latest_access(rows: list[dict]) -> dict[str, dict]:
    """แถว access_300m ระดับจังหวัดที่ใหม่สุดต่อจังหวัด เฉพาะ cache_version ปัจจุบัน"""
    best: dict[str, dict] = {}
    for r in rows:
        if r.get("district") is not None or r.get("pct_within") is None:
            continue
        if (r.get("cache_version") or 1) < CURRENT_CACHE_VERSION:
            continue
        prev = best.get(r["province"])
        if prev is None or (r.get("year") or 0) > (prev.get("year") or 0):
            best[r["province"]] = r
    return best


@router.get("/analysis/sufficiency")
def get_sufficiency(year: OptionalYearParam = None):
    year = resolve_year(year)
    canopy_rows = supa_call(lambda s: s.table("ndvi_annual")
                            .select("province,year,canopy,created_at")
                            .eq("year", year)
                            .execute()).data or []
    canopy_rows = drop_unfinished(canopy_rows)
    try:
        access_rows = supa_call(lambda s: s.table("access_300m")
                                .select("province,district,year,pct_within,cache_version")
                                .is_("district", "null")
                                .execute()).data or []
    except Exception as e:  # ตารางเป็น optional (ดู access.py) — ไม่มีก็แสดงแค่ขา 30
        logger.warning("⚠️ Sufficiency: access_300m lookup skipped (non-fatal): %s", e)
        access_rows = []
    access = _latest_access(access_rows)

    data = []
    for r in canopy_rows:
        canopy = r.get("canopy") or {}
        a = access.get(r["province"])
        data.append({
            "province": r["province"],
            "canopy_pct": canopy.get("canopy_pct"),
            "access_pct": a["pct_within"] if a else None,
        })
    data.sort(key=lambda d: d["province"])
    return {
        "year": year,
        "canopy_target_pct": CANOPY_TARGET_PCT,
        "canopy_epoch_year": WORLDCOVER_EPOCH_YEAR,
        "access_distance_m": ACCESS_DISTANCE_M,
        "provinces_with_canopy": sum(1 for d in data if d["canopy_pct"] is not None),
        "provinces_with_access": sum(1 for d in data if d["access_pct"] is not None),
        "data": data,
    }

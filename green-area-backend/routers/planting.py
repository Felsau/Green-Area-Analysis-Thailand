"""Planting records — บันทึกการปลูกจริงตามจุดที่ระบบแนะนำ (use case 10)

เป็น *ข้อมูลผู้ใช้* (ไม่ใช่ cache) → ไม่อยู่ใน CACHE_TABLES, DELETE /cache ไม่แตะ
ระบบเก็บตามที่ผู้ใช้กรอก ไม่ได้ตรวจสอบภาคสนาม

สิทธิ์ (require_user ที่ include_router ใน main.py):
  - ผู้ใช้ที่ล็อกอินทุกคนเห็นบันทึกทั้งหมดของจังหวัดที่เลือก (ประวัติร่วมกัน)
  - response ไม่เคยส่ง user_id หรือตัวตนของผู้บันทึกออกไป มีแค่ flag `mine`
  - ลบได้เฉพาะเจ้าของ หรือ admin · แก้ไขไม่ได้

คำตอบ 422 ของ POST เป็นข้อความไทยก้อนเดียวใน detail เพราะหน้าเว็บแสดงรูปแบบ list
ของ pydantic ไม่ได้ จึงรับค่าแบบหลวม (Any) แล้วตรวจเอง
"""
import logging
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from dependencies import (supa_call, internal_error, require_user, admin_token_matches,
                          has_admin_role, ensure_province, ensure_district,
                          PROVINCE_GEOMETRIES, DISTRICT_GEOMETRIES)
from polygon_utils import km_outside_geometry, point_in_geometry

router = APIRouter()
logger = logging.getLogger(__name__)

MAX_SPECIES_LEN = 100
MAX_QUANTITY = 1_000_000
MAX_TREE_AGE = 200
MIN_PLANTING_DATE = date(1900, 1, 1)
MAX_RECORDS_PER_USER = 1000
LIST_LIMIT = 200
# เส้นขอบจังหวัดถูกลดรายละเอียด จุดหักห่างกันราว 650 ม. จุดจริงริมขอบจึงอาจไปตกในจังหวัดข้าง ๆ
BORDER_MARGIN_KM = 0.7
# ชายฝั่งกับชายแดน: เลยขอบออกไปแล้วไม่มีจังหวัดไหนในแผนที่ จึงผ่อนให้ได้มากกว่า
PROVINCE_MARGIN_KM = 2.0
SPOT_TOLERANCE_DEG = 0.0001
_THAI_TZ = timezone(timedelta(hours=7))  # ไทยไม่มี DST ไม่ต้องพึ่ง tzdata
_LIST_FIELDS = ("id", "province", "district", "year", "location", "species",
                "quantity", "planting_date", "tree_age", "created_at")


class PlantingRecordCreate(BaseModel):
    """Body ของ POST /planting-records"""
    province: Any = None
    district: Any = None             # อำเภอของคำแนะนำที่เลือก · None = ทั้งจังหวัด
    recommendation_year: Any = None
    spot: Any = None                 # จุดที่ระบบแนะนำ
    location: Any = None             # ตำแหน่งที่ปลูกจริง
    species: Any = None
    quantity: Any = None
    planting_date: Any = None
    tree_age: Any = None


def _thai_now() -> datetime:
    return datetime.now(_THAI_TZ)


def _number(value: Any) -> float | None:
    """ตัวเลขจริงที่ใช้ได้ · None = ไม่ใช่ตัวเลข, NaN, Infinity หรือใหญ่เกิน float"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _point(value: Any) -> dict | None:
    """{"lat", "lng"} ที่อยู่ในช่วงพิกัดโลก · None = ใช้ไม่ได้"""
    if not isinstance(value, dict):
        return None
    lat, lng = _number(value.get("lat")), _number(value.get("lng"))
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return {"lat": lat, "lng": lng}


def _check_form(req: PlantingRecordCreate, today: date) -> tuple[dict, list[str]]:
    """ตรวจช่องที่ผู้ใช้กรอก คืน (ค่าที่จะเก็บ, สิ่งที่ต้องแก้ทุกข้อ)"""
    errors: list[str] = []

    species = req.species.strip() if isinstance(req.species, str) else ""
    if not species:
        errors.append("กรอกพันธุ์ไม้ที่ปลูก")
    elif len(species) > MAX_SPECIES_LEN:
        errors.append(f"กรอกชื่อพันธุ์ไม้ไม่เกิน {MAX_SPECIES_LEN} ตัวอักษร")

    quantity = _number(req.quantity)
    if quantity is None or not quantity.is_integer() or not 1 <= quantity <= MAX_QUANTITY:
        errors.append(f"กรอกจำนวนต้นเป็นจำนวนเต็ม ตั้งแต่ 1 ถึง {MAX_QUANTITY:,} ต้น")

    has_date = req.planting_date not in (None, "")
    has_age = req.tree_age not in (None, "")
    if not (has_date or has_age):
        errors.append("กรอกวันที่ปลูก หรืออายุต้นไม้ อย่างน้อยหนึ่งช่อง")

    planting_date = None
    if has_date:
        try:
            planting_date = datetime.strptime(req.planting_date, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            errors.append("เลือกวันที่ปลูกใหม่ วันที่ที่กรอกไม่ถูกต้อง")
        else:
            if planting_date > today:
                errors.append("วันที่ปลูกต้องไม่เกินวันนี้")
            elif planting_date < MIN_PLANTING_DATE:
                errors.append(f"วันที่ปลูกต้องไม่ก่อนปี พ.ศ. {MIN_PLANTING_DATE.year + 543}")

    tree_age = None
    if has_age:
        tree_age = _number(req.tree_age)
        if tree_age is None or not 0 <= tree_age <= MAX_TREE_AGE:
            errors.append(f"กรอกอายุต้นไม้เป็นตัวเลข ตั้งแต่ 0 ถึง {MAX_TREE_AGE} ปี")

    row = {
        "species": species,
        "quantity": int(quantity) if quantity is not None and quantity.is_integer() else None,
        "planting_date": planting_date.isoformat() if planting_date else None,
        "tree_age": tree_age,
    }
    return row, errors


def _province_label(province: str) -> str:
    """ชื่อไทยของจังหวัดจากฐานข้อมูล · ชื่อไทยในไฟล์เส้นขอบใช้ไม่ได้ (Bangkok เขียนว่าเชียงใหม่)"""
    try:
        rows = supa_call(lambda s: s.table("provinces").select("name_th")
                         .eq("name_en", province).execute()).data
        name = rows[0]["name_th"]
    except Exception:
        logger.warning("⚠️  อ่านชื่อไทยของ %s ไม่สำเร็จ", province, exc_info=True)
        return ""
    return name if name == "กรุงเทพมหานคร" else f"จังหวัด{name}"


def _position_error(province: str, lat: float, lng: float) -> str | None:
    """เหตุผลที่ตำแหน่งนี้ไม่ใช่ของจังหวัดที่เลือก · None = รับได้"""
    away_km = km_outside_geometry(PROVINCE_GEOMETRIES[province], lat, lng)
    if away_km <= BORDER_MARGIN_KM:
        return None
    other = next((p for p, geom in PROVINCE_GEOMETRIES.items()
                  if p != province and point_in_geometry(geom, lat, lng)), None)
    if other:
        place = _province_label(other) or "จังหวัดอื่น"
        return f"ตำแหน่งที่ปลูกอยู่ใน{place} ไม่ใช่จังหวัดที่เลือก ตรวจละติจูดและลองจิจูดอีกครั้ง"
    if away_km <= PROVINCE_MARGIN_KM:
        return None
    return ("ตำแหน่งที่ปลูกอยู่นอกจังหวัดที่เลือก ตรวจละติจูดและลองจิจูดอีกครั้ง "
            "(เกาะเล็กบางเกาะยังไม่มีในแผนที่ของระบบ จึงยังบันทึกไม่ได้)")


def _district_at(province: str, sent: str | None, lat: float, lng: float) -> str | None:
    """อำเภอที่จุดปลูกตกอยู่จริง · จุดริมขอบที่ไม่ตกในอำเภอไหนเลยใช้อำเภอที่ใกล้ที่สุด

    ไม่ถอยไปใช้อำเภอของคำแนะนำ เพราะผู้ใช้อาจย้ายจุดไปไกลจากอำเภอนั้นแล้ว
    """
    # เส้นขอบที่ลดรายละเอียดอาจซ้อนกันเล็กน้อย จึงลองอำเภอที่ส่งมาก่อน
    if sent and point_in_geometry(DISTRICT_GEOMETRIES[(province, sent)], lat, lng):
        return sent
    outlines = {d: geom for (p, d), geom in DISTRICT_GEOMETRIES.items() if p == province}
    return min(outlines, key=lambda d: km_outside_geometry(outlines[d], lat, lng), default=None)


def _find_recommendation(province: str, district: str | None,
                         year: Any, spot: dict | None) -> int | None:
    """id ของคำแนะนำที่มีจุดนี้อยู่จริง · หาไม่เจอหรือค้นไม่สำเร็จ = None (ยังบันทึกได้)"""
    if spot is None or type(year) is not int or not 1980 <= year <= 2100:
        return None

    def _query(s):
        q = (s.table("planting_recommendations").select("id,top_locations")
             .eq("province", province).eq("year", year))
        q = q.is_("district", "null") if district is None else q.eq("district", district)
        return q.execute()

    try:
        for row in supa_call(_query).data:
            for item in row.get("top_locations") or []:
                point = _point(item)
                if (point and abs(point["lat"] - spot["lat"]) <= SPOT_TOLERANCE_DEG
                        and abs(point["lng"] - spot["lng"]) <= SPOT_TOLERANCE_DEG):
                    return row["id"]
    except Exception:
        logger.warning("⚠️  ค้นคำแนะนำของจุดปลูกไม่สำเร็จ (บันทึกต่อได้)", exc_info=True)
    return None


@router.post("/planting-records")
def create_planting_record(req: PlantingRecordCreate, user: dict = Depends(require_user)):
    """บันทึกการปลูก · ปีที่บันทึกและอำเภอกำหนดโดย server"""
    province = req.province if isinstance(req.province, str) and req.province else None
    district = req.district if isinstance(req.district, str) and req.district else None
    if province:
        ensure_province(province)
        if district:
            ensure_district(province, district)

    now = _thai_now()
    row, errors = _check_form(req, now.date())
    if not province:
        errors.insert(0, "เลือกจังหวัด")
    location = _point(req.location)
    if location is None:
        errors.append("ตรวจละติจูดและลองจิจูดของตำแหน่งที่ปลูก ต้องเป็นตัวเลขและไม่สลับช่องกัน")
    elif province and (problem := _position_error(province, location["lat"], location["lng"])):
        errors.append(problem)
    if errors:
        raise HTTPException(status_code=422,
                            detail="ยังบันทึกไม่ได้ กรุณาแก้ไข: " + ", ".join(errors))

    spot = _point(req.spot)
    row.update({
        "user_id": user["id"],
        "province": province,
        "district": _district_at(province, district, location["lat"], location["lng"]),
        "year": now.year,
        "location": {**location, "recommended": spot} if spot else location,
        "recommendation_id": _find_recommendation(
            province, district, req.recommendation_year, spot),
    })
    try:
        owned = supa_call(lambda s: s.table("planting_records").select("id", count="exact")
                          .eq("user_id", user["id"]).limit(1).execute())
        if (owned.count or 0) >= MAX_RECORDS_PER_USER:
            raise HTTPException(status_code=409, detail=(
                f"บันทึกได้สูงสุด {MAX_RECORDS_PER_USER:,} รายการต่อบัญชี "
                "ลบรายการเก่าก่อนแล้วลองใหม่"))
        # ห้ามลองซ้ำเอง: การเชื่อมต่ออาจขาดหลังฐานข้อมูลเก็บแถวไปแล้ว ลองอีกครั้งจะได้สองรายการ
        # ส่วนการเชื่อมต่อที่ค้างมานานถูกเปิดใหม่ไปแล้วตอนนับรายการข้างบน
        res = supa_call(lambda s: s.table("planting_records").insert(row).execute(), retries=0)
    except HTTPException:
        raise
    except Exception:
        logger.error("❌ Save planting record error", exc_info=True)
        raise internal_error("บันทึกการปลูกไม่สำเร็จ กรุณาลองอีกครั้ง")
    saved = res.data[0] if res.data else row
    logger.info("🌱 Saved planting record #%s (%s)", saved.get("id", "?"), province)
    return {**{k: v for k, v in saved.items() if k != "user_id"}, "mine": True}


@router.get("/planting-records")
def list_planting_records(province: str, user: dict = Depends(require_user)):
    """บันทึกของทุกคนในจังหวัดนั้น ใหม่สุดก่อน · ไม่บอกว่าใครเป็นคนบันทึก

    เกิน LIST_LIMIT แล้วยังต้องเห็นของตัวเองครบ ไม่งั้นรายการเก่าของตัวเองจะลบไม่ได้
    """
    ensure_province(province)

    def _query(s, limit, **only):
        q = (s.table("planting_records")
             .select(",".join(_LIST_FIELDS) + ",user_id", count="exact").eq("province", province))
        for column, value in only.items():
            q = q.eq(column, value)
        return q.order("created_at", desc=True).limit(limit).execute()

    try:
        res = supa_call(lambda s: _query(s, LIST_LIMIT))
        rows = res.data
        if (res.count or 0) > len(rows):
            own = supa_call(lambda s: _query(s, MAX_RECORDS_PER_USER, user_id=user["id"])).data
            shown = {r["id"] for r in rows}
            rows = rows + [r for r in own if r["id"] not in shown]   # เก่ากว่า 200 รายการแรกทั้งหมด
    except Exception:
        logger.error("❌ List planting records error", exc_info=True)
        raise internal_error("โหลดประวัติการปลูกไม่สำเร็จ กรุณาลองอีกครั้ง")
    # เลือก field ที่ส่งออกเอง คอลัมน์ที่เพิ่มในอนาคตจะไม่หลุดออกไปโดยไม่ตั้งใจ
    data = [{**{k: r.get(k) for k in _LIST_FIELDS}, "mine": r.get("user_id") == user["id"]}
            for r in rows]
    return {"data": data, "total": res.count if res.count is not None else len(data)}


@router.delete("/planting-records/{record_id}")
def delete_planting_record(record_id: int, x_admin_token: str | None = Header(default=None),
                           user: dict = Depends(require_user)):
    """ลบได้เฉพาะเจ้าของ หรือ admin (บทบาท admin หรือ X-Admin-Token)"""
    failed = "ลบรายการปลูกไม่สำเร็จ กรุณาลองอีกครั้ง"
    try:
        res = supa_call(lambda s: s.table("planting_records").select("id,user_id")
                        .eq("id", record_id).execute())
        if not res.data:
            raise HTTPException(status_code=404, detail="ไม่พบรายการปลูกนี้ อาจถูกลบไปแล้ว")
        is_owner = res.data[0].get("user_id") == user["id"]
        if not (is_owner or admin_token_matches(x_admin_token) or has_admin_role(user["id"])):
            raise HTTPException(status_code=403, detail="ลบได้เฉพาะรายการที่คุณบันทึกเอง")
        supa_call(lambda s: s.table("planting_records").delete().eq("id", record_id).execute())
    except HTTPException:
        raise
    except Exception:
        logger.error("❌ Delete planting record error", exc_info=True)
        raise internal_error(failed)
    logger.info("🗑️  Deleted planting record #%d (%s)", record_id,
                "owner" if is_owner else "admin")
    return {"message": "ลบแล้ว", "id": record_id}

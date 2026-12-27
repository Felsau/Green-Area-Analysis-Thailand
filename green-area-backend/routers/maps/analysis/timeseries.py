"""Time-series (Phase B-2) — แนวโน้ม NDVI+LST หลายปี จากแถว cache รายปีหรือรายเดือน
และรายการภาพดาวเทียมที่อยู่เบื้องหลังจุดหนึ่งบนกราฟ
"""
import logging
import re
from datetime import datetime, timezone
from typing import Annotated, Literal

import ee
from fastapi import APIRouter, HTTPException, Query

from dependencies import (supa_call, gather, internal_error, ensure_province, ensure_district,
                          get_province_geom, get_district_geom, resolve_year, latest_full_year,
                          OptionalYearParam, YearParam, YEAR_MIN, YEAR_MAX,
                          drop_unfinished, row_created_at)
from gee_utils import S2_CLOUD_PROPERTY, _s2_scenes, get_lst_col, s2_clean_collection
from stats_utils import forecast_linear, mann_kendall

router = APIRouter()
logger = logging.getLogger(__name__)

MonthParam = Annotated[int | None, Query(ge=1, le=12)]

# ต้องตรงกับเกณฑ์ใน gee_utils.get_lst_col (มี test คุม) · ไม่ย้ายตัวเลขออกจากฟังก์ชันนั้น
# เพราะ GIS worker ตรวจ source ของฟังก์ชันด้วย hash แก้แล้วจะถูกปฏิเสธ
LST_CLOUD_LIMIT_PCT = 40


def _parse_years(text: str) -> list[int]:
    """"2021,2022,2025" → [2021, 2022, 2025] · รับ 1-20 ปี นอกนั้นตอบ 422"""
    # จำกัดความยาวก่อน split กัน query string ยักษ์
    parts = [p.strip() for p in text.split(",")] if len(text) <= 200 else []
    if parts and all(re.fullmatch(r"[0-9]{4}", p) for p in parts):
        years = sorted({int(p) for p in parts})
        if len(years) <= 20 and YEAR_MIN <= years[0] and years[-1] <= YEAR_MAX:
            return years
    raise HTTPException(status_code=422, detail=(
        f"ปีที่เลือกใช้ไม่ได้ เลือกได้ครั้งละ 1 ถึง 20 ปี ระหว่าง ค.ศ. {YEAR_MIN} ถึง {YEAR_MAX}"))


def _month_values(rows: list[dict], month: int, key: str) -> list[dict]:
    """ดึงเดือนเดียวจากแถวรายเดือน ให้หน้าตาเหมือนแถวรายปี.

    นับเฉพาะแถวที่คำนวณหลังเดือนนั้นจบแล้ว (UTC) ใช้แทน drop_unfinished เพราะ
    กันยายนของปีที่ยังไม่จบก็ครบแล้วเมื่อถึงธันวาคม
    """
    out = []
    for row in rows:
        year, at = row["year"], row_created_at(row)
        month_end = datetime(year + month // 12, month % 12 + 1, 1, tzinfo=timezone.utc)
        if at is None or at < month_end:
            continue
        for entry in row.get("monthly_data") or []:
            if entry.get("month_num") == month:
                out.append({"year": year, f"{key}_mean": entry.get(key),
                            f"{key}_image_count": entry.get("image_count")})
    return out


@router.get("/analysis/timeseries/{province_name}")
def get_timeseries(province_name: str,
                   start_year: OptionalYearParam = None,
                   end_year: OptionalYearParam = None,
                   district_name: str | None = None,
                   years: str | None = None,
                   month: MonthParam = None):
    """ดึง NDVI + LST ย้อนหลังจาก cache เพื่อแสดงแนวโน้ม.

    เฉพาะปีที่มี cached row เท่านั้น — ไม่ trigger GEE compute ใหม่ เพื่อให้ response ไว.
    ถ้า district_name ระบุ → ดึงตาราง district_* แทน

    start_year/end_year ไม่ระบุ = ปีล่าสุดที่ครบปี−4 / ปีล่าสุดที่ครบปี (คำนวณสดตอนเรียก ไม่ใช่ค่า
    ที่ตรึงไว้ตอน import — ดู resolve_year) ทั้งสองอิสระต่อกัน ไม่ได้ผูกกับอีกฝั่ง
    years = ใช้เฉพาะปีที่ระบุแทนช่วง · month = เทียบเดือนเดียวกันข้ามปีจากตารางรายเดือน
    """
    now_year = resolve_year(None)
    if start_year is None:
        start_year = now_year - 4
    if end_year is None:
        end_year = now_year
    if district_name:
        ensure_district(province_name, district_name)
    else:
        ensure_province(province_name)
    period = "annual" if month is None else "monthly"
    prefix = "district_" if district_name else ""
    ndvi_table = f"{prefix}ndvi_{period}"
    lst_table = f"{prefix or 'province_'}lst_{period}"

    if years is not None:
        year_range = _parse_years(years)
        start_year, end_year = year_range[0], year_range[-1]
    else:
        if start_year > end_year:
            start_year, end_year = end_year, start_year
        year_range = list(range(start_year, end_year + 1))
    if not year_range:
        raise HTTPException(status_code=400, detail="ช่วงปีไม่ถูกต้อง")

    def _q(table, fields, key):
        def go(s):
            q = (s.table(table).select(fields if month is None else "year,monthly_data,created_at")
                 .eq("province", province_name)
                 .in_("year", year_range))
            if district_name:
                q = q.eq("district", district_name)
            return q.execute()
        rows = supa_call(go).data
        if month is None:
            return drop_unfinished(rows, strip=True)
        return _month_values(rows, month, key)

    # NDVI + LST เป็น query คนละตารางที่ไม่พึ่งกัน → ยิงขนาน ลด latency
    ndvi_rows, lst_rows = gather(
        lambda: _q(ndvi_table,
                   "year,ndvi_mean,ndvi_min,ndvi_max,green_area_pct,green_area_km2,green_area_m2_per_person,created_at",
                   "ndvi"),
        lambda: _q(lst_table, "year,lst_mean,lst_min,lst_max,created_at", "lst"),
    )

    n_by_y = {r["year"]: r for r in ndvi_rows}
    l_by_y = {r["year"]: r for r in lst_rows}

    series = []
    for y in year_range:
        nrow, lrow = n_by_y.get(y), l_by_y.get(y)
        if not nrow and not lrow:
            continue
        point = {
            "year": y,
            "ndvi_mean": nrow.get("ndvi_mean") if nrow else None,
            "ndvi_min": nrow.get("ndvi_min") if nrow else None,
            "ndvi_max": nrow.get("ndvi_max") if nrow else None,
            "green_area_pct": nrow.get("green_area_pct") if nrow else None,
            "green_area_km2": nrow.get("green_area_km2") if nrow else None,
            "green_area_m2_per_person": nrow.get("green_area_m2_per_person") if nrow else None,
            "lst_mean": lrow.get("lst_mean") if lrow else None,
            "lst_min": lrow.get("lst_min") if lrow else None,
            "lst_max": lrow.get("lst_max") if lrow else None,
        }
        if month is not None:
            point["ndvi_image_count"] = nrow.get("ndvi_image_count") if nrow else None
            point["lst_image_count"] = lrow.get("lst_image_count") if lrow else None
        series.append(point)

    # คำนวณ delta สรุป (จุดแรก → จุดสุดท้าย) ถ้ามีข้อมูลครบทั้งสองข้าง
    summary = {}
    valid_ndvi = [s for s in series if s.get("ndvi_mean") is not None]
    valid_lst = [s for s in series if s.get("lst_mean") is not None]
    valid_pct = [s for s in series if s.get("green_area_pct") is not None]
    if len(valid_ndvi) >= 2:
        first, last = valid_ndvi[0], valid_ndvi[-1]
        summary["ndvi_delta"] = round(last["ndvi_mean"] - first["ndvi_mean"], 4)
        summary["ndvi_first_year"] = first["year"]
        summary["ndvi_last_year"] = last["year"]
    if len(valid_lst) >= 2:
        first, last = valid_lst[0], valid_lst[-1]
        summary["lst_delta"] = round(last["lst_mean"] - first["lst_mean"], 2)
        summary["lst_first_year"] = first["year"]
        summary["lst_last_year"] = last["year"]

    valid = {"ndvi_mean": valid_ndvi, "green_area_pct": valid_pct, "lst_mean": valid_lst}
    missing = {key: sorted(set(year_range) - {r["year"] for r in rows})
               for key, rows in valid.items()}
    # ปีที่ยังไม่จบแสดงบนกราฟได้ แต่ค่ายังขยับ จึงไม่เอาไปทดสอบหรือคาดการณ์ (เมื่อผู้ใช้เลือกปีเอง)
    excluded = []
    if years is not None and month is None:
        excluded = [s["year"] for s in series if s["year"] > latest_full_year()]
    used = {key: [r for r in rows if r["year"] not in excluded] for key, rows in valid.items()}
    if month is not None:
        # เทียบเดือนเดียวกันต้องมีครบทุกปีที่เลือก ขาดปีไหนก็ไม่ทดสอบและไม่คาดการณ์ตัวนั้น
        used = {key: [] if missing[key] else rows for key, rows in used.items()}

    # Mann-Kendall — ทดสอบว่าแนวโน้มมีนัยสำคัญทางสถิติไหม (ต้องมี >= 3 ปี)
    # เลี่ยงการ "เคลม" แนวโน้มจาก delta จุดแรก-จุดสุดท้ายเพียงอย่างเดียว
    mk_ndvi = mann_kendall([s["ndvi_mean"] for s in used["ndvi_mean"]])
    if mk_ndvi:
        summary["ndvi_trend"] = mk_ndvi
    mk_lst = mann_kendall([s["lst_mean"] for s in used["lst_mean"]])
    if mk_lst:
        summary["lst_trend"] = mk_lst
    summary["green_trend"] = mann_kendall([s["green_area_pct"] for s in used["green_area_pct"]])

    # Forecast — OLS projection 3 ปีข้างหน้า + 95% prediction interval ต่อ metric
    # ใช้เฉพาะปีที่มีค่าจริง · ต้อง ≥ 3 จุด (ดูเงื่อนไขใน forecast_linear)
    forecast = {}
    for key, clamp in (
        ("ndvi_mean", (-1.0, 1.0)),
        ("green_area_pct", (0.0, 100.0)),
        ("lst_mean", None),
    ):
        fc = forecast_linear([r["year"] for r in used[key]], [r[key] for r in used[key]],
                             horizon=3, clamp=clamp)
        if fc:
            forecast[key] = fc

    return {
        "province": province_name,
        "district": district_name,
        "start_year": start_year, "end_year": end_year,
        "month": month,
        "years": year_range,
        "years_with_data": len(series),
        "years_in_range": len(year_range),
        "data": series,
        "missing": missing,
        "excluded_years": excluded,
        "summary": summary,
        "forecast": forecast,
    }


def _landsat_total(geom, year: int, month: int | None):
    """ภาพ Landsat 8/9 ทุกภาพของช่วงนั้นก่อนคัดเมฆ · แหล่งและช่วงเวลาต้องตรงกับ gee_utils.get_lst_col"""
    def count(cid):
        col = (ee.ImageCollection(cid).filterBounds(geom)
               .filter(ee.Filter.calendarRange(year, year, 'year')))
        if month:
            col = col.filter(ee.Filter.calendarRange(month, month, 'month'))
        return col.size()

    return count('LANDSAT/LC08/C02/T1_L2').add(count('LANDSAT/LC09/C02/T1_L2'))


def _scene_query(metric: str, geom, year: int, month: int | None) -> dict:
    """สิ่งที่ต้องถาม GEE เพื่อบอกที่มาของค่าหนึ่งจุด (ยังไม่ส่งคำขอ)"""
    if metric == "ndvi":
        # ให้ s2_clean_collection ตัดสินเกณฑ์เมฆเอง (มีเกณฑ์สำรอง) แล้วอ่านรายชื่อจากชุดก่อน mask
        # เพราะภาพที่ mask แล้วเหลือแต่เวลาถ่าย ชื่อภาพกับ % เมฆถูกทิ้งไป
        _, limit = s2_clean_collection(geom, year, month)
        scenes = _s2_scenes(geom, year, limit, month)
        total, cloud = _s2_scenes(geom, year, 101, month).size(), S2_CLOUD_PROPERTY
    else:
        scenes, limit = get_lst_col(geom, year, month), LST_CLOUD_LIMIT_PCT
        total, cloud = _landsat_total(geom, year, month), "CLOUD_COVER"
    return {"times": scenes.aggregate_array("system:time_start"),
            "ids": scenes.aggregate_array("system:index"),
            "clouds": scenes.aggregate_array(cloud),
            "total": total, "cloud_pct": limit}


def _missing_months(year: int, images: list[dict]) -> list[int]:
    """เดือนที่ไม่มีภาพผ่านเกณฑ์เลย · นับเฉพาะเดือนที่จบแล้ว (UTC แบบเดียวกับตอนคัดภาพ)"""
    now = datetime.now(timezone.utc)
    ended = 12 if year < now.year else now.month - 1 if year == now.year else 0
    seen = {int(i["time"][5:7]) for i in images}
    return [m for m in range(1, ended + 1) if m not in seen]


@router.get("/analysis/timeseries/{province_name}/images")
def get_timeseries_images(province_name: str,
                          metric: Literal["ndvi", "lst"],
                          year: YearParam,
                          month: MonthParam = None,
                          district_name: str | None = None):
    """ภาพที่อยู่เบื้องหลังค่าหนึ่งจุด: จำนวนก่อนและหลังคัด เกณฑ์เมฆ เดือนที่ไม่มีภาพ และรายชื่อภาพ.

    ใช้ชุดภาพและเกณฑ์เมฆเดียวกับตอนคำนวณค่า อ่านจาก GEE เฉพาะข้อมูลกำกับภาพ ไม่เก็บลงฐานข้อมูล
    เวลาเป็น UTC ตามต้นฉบับ หน้าเว็บแปลงเป็นเวลาไทยเอง
    """
    raw_geom = (get_district_geom(province_name, district_name) if district_name
                else get_province_geom(province_name))
    try:
        info = ee.Dictionary(_scene_query(metric, ee.Geometry(raw_geom), year, month)).getInfo()
        # strict: aggregate_array ข้ามภาพที่ไม่มีค่านั้น ถ้ายาวไม่เท่ากันจะจับคู่ผิดภาพ
        images = [{
            "time": datetime.fromtimestamp(at / 1000, tz=timezone.utc).isoformat(timespec="seconds"),
            # LC08 กับ LC09 ที่ merge กันมีเลขชุดนำหน้า (1_LC08_...) ไม่ใช่ส่วนหนึ่งของชื่อภาพ
            "id": re.sub(r"^[12]_(?=LC0)", "", name),
            "cloud_pct": round(cloud, 1),
        } for at, name, cloud in sorted(zip(info["times"], info["ids"], info["clouds"], strict=True))]
    except Exception:
        logger.error("❌ Timeseries images error [%s/%s/%d/%s]",
                     province_name, district_name, year, month, exc_info=True)
        raise internal_error("โหลดรายการภาพดาวเทียมไม่สำเร็จ กรุณาลองอีกครั้ง")

    return {
        "metric": metric, "year": year, "month": month,
        "source": "Sentinel-2" if metric == "ndvi" else "Landsat 8/9",
        "sensor": "MSI" if metric == "ndvi" else "TIRS",
        "total_count": int(info["total"]),
        "image_count": len(images),
        "first_image": images[0]["time"] if images else None,
        "last_image": images[-1]["time"] if images else None,
        "cloud_limit_pct": int(info["cloud_pct"]),
        "missing_months": _missing_months(year, images) if month is None else None,
        "images": images,
    }

"""อุ่นแคชล่วงหน้าก่อนเดโม — กันหน้าจอค้างรอ GEE compute สด 30–60 วิ

ตรวจ Supabase จริง (4 ส.ค. 2569) พบว่า 165/170 แถวของ `ndvi_annual` จะถูกมองว่า
stale โดย `_is_stale()` (ขาด `validation`/`data_quality`/`canopy` หรือ
`cache_version` เก่า) รวมทั้ง 77/77 จังหวัดของปีปัจจุบันด้วย — เปิดจังหวัดไหนก่อน
ก็ตกไป recompute สดตอนนั้น (ตอนนั้น LST ยังไม่ตรวจความเก่าของแคช ตอนนี้ตรวจทั้ง
`cache_version` และปีที่คำนวณก่อนจบ เหมือน NDVI แล้ว)

สคริปต์นี้ไม่คำนวณเอง — เรียก endpoint จริงผ่าน TestClient ในโพรเซสเดียวกัน
ให้ endpoint ตัดสินใจเองว่า cache ที่มีพอหรือต้อง recompute เพื่อไม่ให้ตรรกะใน
สคริปต์เพี้ยนไปจากของจริงที่ผู้ใช้เจอ — แถวที่ fresh อยู่แล้วจะข้ามแทบไม่เสียเวลา
ซ้ำสคริปต์ได้เรื่อยๆ (idempotent) และถูกฆ่ากลางทางแล้วรันต่อได้โดยไม่เสียงานเดิม

ชั้นข้อมูล (`--layer`):
    ndvi / lst          ระดับจังหวัด — 77 รายการต่อปีต่อชั้น
    urban               urban subset (FR-12) เทียบค่าอ้างอิง m²/คน ในเขต built-up เท่านั้น
                        จำเป็นต่อการเทียบค่าอ้างอิง m²/คน ให้ตรงนิยาม — ค่า m²/คน ทั้งจังหวัด
                        เอาป่า/เกษตรนอกเมืองมาหารด้วย จึงไม่มีจังหวัดไหนต่ำกว่าค่าอ้างอิง 10
                        เลยสักจังหวัด (ต่ำสุดคือ กทม. ~87) ซึ่งขัดกับความเป็นจริง
    district-ndvi /     ระดับอำเภอ — 928 อำเภอทั้งประเทศ ถ้าไม่ใส่ `--only`
    district-lst        `/analysis/cooling/{province}` ต้องมีทั้งสองชั้นของปีเดียวกัน
                        และต้องได้อย่างน้อย 10 อำเภอและครึ่งหนึ่งของจังหวัด
                        (required_districts ใน cooling.py) ถึงจะคืนความชัน
                        → วอร์มทีละจังหวัดด้วย `--only`
    recommend /         จุดแนะนำปลูก ระดับจังหวัด / ระดับอำเภอ — คำนวณหนักที่สุดต่อพื้นที่
    district-recommend  จึงไม่รวมใน `all` ต้องสั่งชื่อเอง · อันดับพันธุ์ไม้อ่านค่าเฉลี่ย LST/NDVI
                        จากแคชของพื้นที่และปีเดียวกัน (_site_metrics ใน recommend/endpoints.py)
                        → ใส่ ndvi lst ไว้ก่อน recommend ในคำสั่งเดียวกันเสมอ

    "cache เดิม" ของสองชั้นนี้แปลว่าข้ามการหาจุดและผลประโยชน์ได้ แต่ยังเรียก GEE สร้าง tile
    ของแผนที่ความร้อนทุกครั้ง เพราะ tile URL อยู่ในหน่วยความจำของโพรเซสเท่านั้น และหมดอายุ
    30 นาทีหลังสร้างแม้มีคนใช้อยู่ตลอด (recommend/tile_cache.py) สคริปต์นี้รันคนละโพรเซสกับ
    เซิร์ฟเวอร์จริงจึงอุ่น tile ให้ไม่ได้ — แต่ละพื้นที่จะมีผู้ใช้ที่ต้องรอสร้าง tile ใหม่ทุก 30 นาที

`--district` จำกัดชั้นระดับอำเภอเฉพาะอำเภอที่ระบุ (ชื่อตามฟิลด์ name ใน
data/thailand_districts.json เช่น NongChok ไม่มีเว้นวรรค)

Run:
    cd green-area-backend
    python prefetch_cache.py                                  # ndvi+lst 77 จังหวัด (ปีนี้+ปีก่อน)
    python prefetch_cache.py --layer urban --years 2025       # urban subset ครบ 77 จังหวัด
    python prefetch_cache.py --layer district-ndvi district-lst \
        --only "Bangkok Metropolis" --years 2025              # ทุกอำเภอของ กทม. (50 อำเภอ)
    python prefetch_cache.py --layer ndvi --years 2025        # เฉพาะ NDVI ปี 2025

    # รอบทดลอง 5-7 ม.ค. 2570 (กทม. ทั้งจังหวัด + เขตหนองจอก) — ปี 2026 ต้องรันหลัง 07:00 น.
    # วันที่ 1 ม.ค. 2570 เวลาไทย (00:00 UTC) เพราะแถวที่คำนวณก่อนปีจบจะถูกทิ้งและคำนวณใหม่
    # ในการเรียกครั้งแรกหลังปีจบ (computed_before_year_end ใน dependencies.py)
    # (บรรทัดเดียวต่อคำสั่ง — PowerShell ต่อบรรทัดแบบ bash ไม่ได้)
    # คำสั่งแรกคืออันดับทั้ง 77 จังหวัดของปี 2026 ก่อนรันครบอันดับปีนั้นจะว่างหรือไม่ครบ
    # กราฟรายเดือน ประชากรในระยะ 300 ม. และค่าเฉพาะเขตเมืองระดับอำเภอ ไม่มีในสคริปต์นี้
    # ให้กดคำนวณในหน้าผู้ดูแลระบบ หัวข้อ "ความพร้อมของข้อมูล" ซึ่งใช้ตรวจผลหลังรันได้ด้วย
    python prefetch_cache.py --layer urban --years 2026
    python prefetch_cache.py --layer ndvi lst district-ndvi district-lst recommend district-recommend --only "Bangkok Metropolis" --district NongChok --years 2025
    python prefetch_cache.py --layer ndvi lst district-ndvi district-lst recommend district-recommend --only "Bangkok Metropolis" --district NongChok --years 2026
"""
import argparse
import logging
import os
import sys
import time

from fastapi.testclient import TestClient

from dependencies import (CURRENT_YEAR, DISTRICT_GEOMETRIES,
                          PROVINCE_GEOMETRIES, require_user)
from ldd import ldd_source_for

# ชั้นที่ทำงานทีละจังหวัด (1 รายการ = 1 จังหวัด/ปี)
PROVINCE_LAYERS = {
    "ndvi": "/ndvi/{province}",
    "lst": "/lst/{province}",
    "urban": "/analysis/urban-subset/{province}",
    "recommend": "/recommend/{province}",
}
# ชั้นที่ทำงานทีละอำเภอ (1 รายการ = 1 อำเภอ/ปี) — ขยายเป็นทุกอำเภอของจังหวัดที่เลือก
DISTRICT_LAYERS = {
    "district-ndvi": "/ndvi/{province}/districts/{district}",
    "district-lst": "/lst/{province}/districts/{district}",
    "district-recommend": "/recommend/{province}/districts/{district}",
}
ALL_LAYERS = {**PROVINCE_LAYERS, **DISTRICT_LAYERS}
# ชื่อย่อของ --layer · all ไม่ได้มาจาก PROVINCE_LAYERS ตรงๆ เพื่อไม่ให้ recommend ติดไปด้วย
LAYER_ALIASES = {"both": ["ndvi", "lst"], "all": ["ndvi", "lst", "urban"]}


def connect() -> TestClient:
    """เปิดแอปจริงในโพรเซสนี้ แล้วคืน client ที่ข้ามการล็อกอิน

    อยู่ในฟังก์ชัน ไม่ทำตอน import เพราะ main.py ต่อ GEE ทันทีที่ถูก import และผู้ใช้ปลอมมีผล
    กับทั้งแอป — ถ้าทำตอน import เทสต์ที่ import ไฟล์นี้จะพาผู้ใช้ปลอมไปค้างใน main.app
    จนเทสต์ที่ต้องได้ 401 ผ่านการล็อกอินไปด้วย
    """
    # ปลด slowapi (60/min) — มีไว้กันยิง GEE ผ่าน API จริง ไม่เกี่ยวกับสคริปต์วอร์มแคชในเครื่อง
    # ต้องตั้งก่อน import main (อ่านค่าครั้งเดียวตอน import) และทับค่าจาก .env ที่โหลดไปแล้ว
    os.environ["RATE_LIMIT"] = "100000/minute"
    import main
    main.app.dependency_overrides[require_user] = lambda: {
        "id": "prefetch-script", "email": "prefetch@local"}
    # ข้อผิดพลาดใน endpoint (เช่น Supabase ไม่ตอบ) ให้กลับมาเป็น HTTP 500 แล้วนับเป็นรายการที่ล้มเหลว
    # ค่าตั้งต้นของ TestClient จะโยน exception ออกมาจนสคริปต์หยุดทั้งรอบโดยไม่มีสรุป
    return TestClient(main.app, raise_server_exceptions=False)


def expand_layers(names: list[str]) -> list[str]:
    """ขยายชื่อย่อแล้วตัดซ้ำ โดยคงลำดับที่ผู้ใช้พิมพ์ไว้"""
    return list(dict.fromkeys(x for name in names for x in LAYER_ALIASES.get(name, [name])))


def warm_one(client: TestClient, layer: str, province: str, district: str | None,
             year: int) -> tuple[str, float]:
    """เรียก endpoint จริง → คืน (สถานะ, เวลาที่ใช้วิของการเรียกครั้งแรก)

    สถานะ: "cached" (endpoint ตอบจาก cache, ไม่เสีย GEE quota ยกเว้น tile ของชั้น
    recommend) / "computed" (recompute จริงและเก็บลงแคชแล้ว) / "error: ..." (HTTP ไม่ใช่ 200
    คำนวณได้แต่ไม่ได้เก็บ หรือตรวจจุดแนะนำกับ LDD ไม่สำเร็จ)

    ส่งแค่ year — ชั้น recommend ใช้แคชเฉพาะเมื่อน้ำหนักเท่ากับค่าเริ่มต้น (หน้าเว็บส่งค่าเริ่มต้น
    มาครบสี่ตัว จึงได้แถวเดียวกัน) น้ำหนักที่ต่างไปจะคำนวณสดทุกครั้งและไม่ถูกเก็บ

    404 ถือเป็น error ตามปกติ — แปลว่าปีนั้นไม่มีภาพดาวเทียมครอบคลุมพื้นที่นั้น
    ซึ่งเป็นข้อมูลที่ควรเห็นในสรุป ไม่ใช่กลืนเงียบ
    """
    path = ALL_LAYERS[layer].format(province=province, district=district)
    started = time.time()
    resp = client.get(path, params={"year": year})
    elapsed = time.time() - started
    if resp.status_code != 200:
        return f"error: HTTP {resp.status_code} {resp.text[:120]}", elapsed
    body = resp.json()
    if layer.endswith("recommend") and ldd_source_for(province) and "ldd_filter" not in body:
        return "error: ตรวจจุดกับ LDD ไม่สำเร็จ ผลนี้ใช้ได้ไม่เกิน 1 ชั่วโมง (ดูคำเตือนใน log ด้านบน)", elapsed
    if body.get("from_cache"):
        return "cached", elapsed
    # urban กับ recommend ตอบ 200 แม้เขียนแคชไม่สำเร็จ (endpoint แค่ log เตือน) จึงเรียกซ้ำดูว่า
    # รอบนี้มาจากแคชจริง ไม่อย่างนั้นสรุปจะบอกว่าครบ ทั้งที่ผู้ใช้คนแรกยังต้องรอคำนวณ
    again = client.get(path, params={"year": year})
    if again.status_code != 200 or not again.json().get("from_cache"):
        return "error: คำนวณได้แต่ไม่ได้เก็บลงแคช (ดูคำเตือนใน log ด้านบน)", elapsed
    return "computed", elapsed


def build_jobs(layers: list[str], provinces: list[str], years: list[int],
               only_districts: list[str] | None = None,
               ) -> list[tuple[str, str, str | None, int]]:
    """กาง (ชั้น × พื้นที่ × ปี) เป็นรายการงาน — ชั้นระดับอำเภอกางเป็นทุกอำเภอของจังหวัดนั้น
    หรือเฉพาะชื่อใน only_districts (ชื่อที่จังหวัดนั้นไม่มีจะไม่เกิดงาน)

    เรียงตามปี→ชั้น→จังหวัด ให้ผลลัพธ์ของปีหนึ่งครบก่อนขึ้นปีถัดไป (ถ้าถูกฆ่ากลางทาง
    จะได้ข้อมูลปีล่าสุดที่ใช้เดโมได้ครบก่อน)
    """
    jobs: list[tuple[str, str, str | None, int]] = []
    for year in years:
        for layer in layers:
            for province in provinces:
                if layer in DISTRICT_LAYERS:
                    districts = sorted(
                        d for (p, d) in DISTRICT_GEOMETRIES if p == province
                        and (only_districts is None or d in only_districts))
                    jobs.extend((layer, province, d, year) for d in districts)
                else:
                    jobs.append((layer, province, None, year))
    return jobs


def main_cli():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except (AttributeError, OSError):
        pass
    logging.basicConfig(level=logging.WARNING)

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--years", type=int, nargs="+",
                        default=[CURRENT_YEAR - 1, CURRENT_YEAR],
                        help="ปีที่จะวอร์ม (ค่าเริ่มต้น: ปีก่อนหน้า + ปีปัจจุบัน)")
    parser.add_argument("--layer", nargs="+", default=["ndvi", "lst"],
                        choices=list(ALL_LAYERS) + list(LAYER_ALIASES),
                        help="ชั้นข้อมูลที่จะวอร์ม (ใส่หลายตัวได้) · "
                             "both = ndvi+lst (ค่าเริ่มต้น) · all = ndvi+lst+urban "
                             "(ไม่รวม recommend)")
    parser.add_argument("--only", action="append", default=None,
                        help="จำกัดเฉพาะจังหวัดที่ระบุ (ใส่ซ้ำได้)")
    parser.add_argument("--district", action="append", default=None,
                        help="จำกัดชั้นระดับอำเภอเฉพาะอำเภอที่ระบุ (ใส่ซ้ำได้) เช่น NongChok")
    args = parser.parse_args()

    if not os.getenv("GEE_PROJECT"):
        print("❌ GEE_PROJECT ไม่ถูกตั้งใน .env")
        sys.exit(1)

    provinces = sorted(args.only or PROVINCE_GEOMETRIES.keys())
    unknown = [p for p in provinces if p not in PROVINCE_GEOMETRIES]
    if unknown:
        print(f"❌ ไม่รู้จักจังหวัด: {', '.join(unknown)}")
        sys.exit(1)

    layers = expand_layers(args.layer)
    district_layers_used = [x for x in layers if x in DISTRICT_LAYERS]
    if args.district:
        # หยุดตั้งแต่ตรงนี้ ไม่อย่างนั้นสคริปต์จบแบบ "สำเร็จ" ทั้งที่อำเภอที่ตั้งใจไม่ถูกวอร์ม
        if not district_layers_used:
            print(f"❌ --district ใช้กับชั้นระดับอำเภอเท่านั้น: {', '.join(DISTRICT_LAYERS)}")
            sys.exit(1)
        known = {d for (p, d) in DISTRICT_GEOMETRIES if p in provinces}
        unknown = [d for d in args.district if d not in known]
        if unknown:
            print(f"❌ ไม่รู้จักอำเภอในจังหวัดที่เลือก: {', '.join(unknown)}")
            sys.exit(1)

    jobs = build_jobs(layers, provinces, args.years, args.district)
    print(f"วอร์มแคช {len(jobs)} รายการ · จังหวัด {len(provinces)} × ปี {args.years} "
          f"× ชั้นข้อมูล {layers}")
    if district_layers_used and not args.only and not args.district:
        print(f"⚠️  ชั้นระดับอำเภอ {district_layers_used} ครอบคลุมทั้ง 928 อำเภอ "
              f"(ไม่ได้ใส่ --only) — อาจใช้เวลาหลายชั่วโมง")

    client = connect()
    started = time.time()
    counts = {"cached": 0, "computed": 0, "error": 0}
    errors: list[str] = []
    try:
        for i, (layer, province, district, year) in enumerate(jobs, 1):
            elapsed = time.time() - started
            eta_min = (elapsed / max(i - 1, 1)) * (len(jobs) - i + 1) / 60 if i > 1 else 0
            scope = f"{province}/{district}" if district else province
            print(f"⏳ [{i}/{len(jobs)}] {layer} {scope}/{year} ... "
                  f"(เหลือ ~{eta_min:.0f} นาที)", end=" ", flush=True)
            status, took = warm_one(client, layer, province, district, year)
            bucket = "error" if status.startswith("error") else status
            counts[bucket] += 1
            if bucket == "error":
                errors.append(f"{layer} {scope}/{year} — {status}")
            icon = {"cached": "✅ cache เดิม", "computed": "🛰️  compute ใหม่", "error": "❌"}[bucket]
            print(f"{icon} ({took:.1f}s)" + ("" if bucket != "error" else f" — {status}"))
    except KeyboardInterrupt:
        print("\n⚠️  ถูกยกเลิกกลางทาง — รันซ้ำได้ทันที (แถวที่วอร์มแล้วจะถูกข้าม)")

    total_min = (time.time() - started) / 60
    print(f"\nสรุป: cache เดิม {counts['cached']} · compute ใหม่ {counts['computed']} · "
          f"ล้มเหลว {counts['error']} · ใช้เวลา {total_min:.1f} นาที")
    if errors:
        # รวมรายการที่พังไว้ท้ายสุด — ไม่ต้องไล่หาใน log ยาวๆ ว่าอะไรไม่ผ่านบ้าง
        print(f"\nรายการที่ล้มเหลว ({len(errors)}):")
        for e in errors[:30]:
            print(f"  · {e}")
        if len(errors) > 30:
            print(f"  … และอีก {len(errors) - 30} รายการ")


if __name__ == "__main__":
    main_cli()

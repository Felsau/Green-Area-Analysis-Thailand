# C19 รอบแรก: ข้อมูล 77 จังหวัด ปี 2025 จากระบบจริง (สรุป)

- ผู้ทำ: ชยากร · สัปดาห์ที่ 5 (30 พ.ย. – 4 ธ.ค. 2569) · บรานช์ `30_04-chayakorn` สร้างจาก `origin/gis-unlock` ที่ `7501cc8` · ยังไม่ commit
- ที่มาของข้อมูล: backend ที่ deploy แล้ว `https://green-area-backend.onrender.com` (ข้อมูลจริง ไม่ใช่ synthetic) ดึงเมื่อ 2026-11-29 22:26 +07:00
- งานนี้เป็นหลักฐานอย่างเดียว ไม่ได้แก้โค้ดของระบบ

## ขอบเขตรอบนี้: ยิงเฉพาะ endpoint ที่อ่านอย่างเดียว

| คำขอ | ผล | ไฟล์ผลดิบ |
|---|---|---|
| `GET /analysis/ranking?year=2025` (ไม่ใช้ token) | 200 · 77 แถว | `raw/ranking-2025.json` |
| `GET /timelapse/lst/provinces?start_year=2025&end_year=2025` | 200 · 77 จังหวัด | `raw/timelapse-lst-2025.json` |
| `GET /timelapse/ndvi/provinces?start_year=2025&end_year=2025` | 200 · 77 จังหวัด | `raw/timelapse-ndvi-2025.json` |
| `GET /ndvi/{จังหวัด}?year=2025` × 77 | **ไม่ได้ยิง** | – |

เหตุที่ไม่ยิง `/ndvi/{จังหวัด}`: ในโค้ดที่ `7501cc8` (`green-area-backend/routers/ndvi/endpoints.py` บรรทัด 272–345)
ถ้าแถวปี 2025 ใน `ndvi_annual` ไม่มีหรือถูกนับว่าเก่า (`routers/ndvi/compute.py` `_is_stale`: `cache_version` < 2
หรือขาด `green_area_pct`, `total_area_km2`, `data_quality`, `canopy`, `validation`) endpoint จะลบแถวนั้นออกจาก Supabase จริง
คำนวณ GEE ใหม่ และ insert แถวใหม่ จึงรอการอนุมัติก่อน ผู้ใช้สั่งให้ยิงเฉพาะที่อ่านอย่างเดียวในรอบนี้
ส่วน ranking และ timelapse อ่านจาก cache อย่างเดียว (`main.py` บรรทัด 291–356) ไม่สั่ง GEE

## ได้ข้อมูลครบกี่จังหวัด

- 77 จังหวัด ทั้งใน ranking (`body.total_cached` = 77) และ timelapse ทั้งสองตัว (`body.province_count` = 77)
  ชื่อจังหวัดของทั้งสามคำขอตรงกันทุกตัวอักษร ไม่มีจังหวัดที่อยู่ในคำขอหนึ่งแต่ไม่อยู่ในอีกคำขอ
- ช่องที่ขาด: `population` และ `population_year` ว่างทั้ง 77 จังหวัด เพราะสองช่องนี้มาจาก `/ndvi/{จังหวัด}` ที่ยังไม่ได้ยิง
- ช่องอื่นมีค่าครบ 77/77 ไม่มีค่า null และไม่มี `urban_area_km2` เป็น 0 จึงคำนวณ `urban_density_per_km2` ได้ทุกจังหวัด
- ผลที่ตามมา: รายการที่ 1 และ 2 ใน `c19-lists.md` (ประชากรทั้งจังหวัด) ทำไม่ได้ในรอบนี้ รายการที่ 3 ทำได้

## คอลัมน์ของ c19-provinces.csv มาจากช่องไหน

| คอลัมน์ CSV | ที่มา (ชื่อช่องตามที่ API ส่งมาจริง) | หน่วย |
|---|---|---|
| `province` | ranking `body.data[].province` (ใช้ตามที่ได้ เช่น "Bangkok Metropolis") | – |
| `rank` | ranking `body.data[].rank` (1 = พื้นที่สีเขียวในเขตเมืองต่อคนน้อยที่สุด เรียงจากน้อยไปมาก) | – |
| `population_urban` | ranking `body.data[].population_urban` | คน |
| `urban_area_km2` | ranking `body.data[].urban_area_km2` | km² |
| `m2_per_person_urban` | ranking `body.data[].m2_per_person_urban` = green area per capita (ในเขตเมือง) | m²/คน |
| `ndvi_mean_urban` | ranking `body.data[].ndvi_mean_urban` = urban NDVI | – |
| `population` | `/ndvi/{จังหวัด}` `body.population` · ว่างในรอบนี้ | คน |
| `population_year` | `/ndvi/{จังหวัด}` `body.population_year` · ว่างในรอบนี้ | ปี |
| `lst_2025_c` | timelapse lst `body.data[จังหวัด]["2025"]` (อุณหภูมิพื้นผิวเฉลี่ยทั้งจังหวัด) | °C |
| `ndvi_2025` | timelapse ndvi `body.data[จังหวัด]["2025"]` (NDVI ทั้งจังหวัด) | – |
| `urban_density_per_km2` | คำนวณ = `population_urban / urban_area_km2` ปัดทศนิยม 2 ตำแหน่ง | คน/km² |

ranking ยังส่ง `green_share_in_urban_pct` และ `green_in_urban_km2` มาด้วย สองช่องนี้อยู่ในผลดิบแต่ไม่ได้ใส่ใน CSV เพราะไม่อยู่ในรายการคอลัมน์ที่สั่ง

## หมายเหตุ: ปีของประชากรในเขตเมือง

- ตามที่หัวหน้าแจ้ง `population_urban` มาจาก WorldPop ปี 2020 ไม่ใช่ปี 2025
- **ใน API ไม่มีช่องที่ยืนยันเรื่องนี้:** ranking ส่งแค่ `year` = 2025 (ปีของ NDVI) และไม่มีช่องปีของประชากร
  (ดูคีย์ใน `raw/ranking-2025.json`: province, rank, ndvi_mean_urban, green_share_in_urban_pct, green_in_urban_km2, urban_area_km2, population_urban, m2_per_person_urban)
- โค้ดสนับสนุนสิ่งที่หัวหน้าแจ้ง แต่ไม่ใช่หลักฐานจาก API:
  `dependencies.py` บรรทัด 29 `WORLDPOP_YEAR = int(os.getenv("WORLDPOP_YEAR", "2020"))` และ `routers/maps/analysis/urban.py`
  ใช้ `WORLDPOP_YEAR` คำนวณ `population_urban` และเก็บ `worldpop_year` ไว้ในผลคำนวณ แต่ ranking ไม่ได้เลือกช่องนั้นออกมา
  ยังไม่ได้ตรวจว่าเซิร์ฟเวอร์จริงตั้งค่า env `WORLDPOP_YEAR` ไว้เป็นอย่างอื่นหรือไม่
- ผลรวม `population_urban` ทั้ง 77 จังหวัด = 19,212,046 คน (คำนวณจาก `raw/ranking-2025.json`)

## population_year ที่ได้จริง

ยังไม่มี เพราะไม่ได้ยิง `/ndvi/{จังหวัด}` ในรอบนี้ (คอลัมน์ `population_year` ว่าง 77/77 ใน `c19-provinces.csv`)

## เวลาที่ใช้

ที่มา: `raw/fetch-log.csv`

- 3 คำขอ ใช้เวลารวม (ผลรวม `elapsed_s`) 2.078 วินาที · เริ่ม 22:26:03 จบคำขอสุดท้าย 22:26:06 +07:00 (รวมเว้น 1 วินาทีระหว่างคำขอ)
- เซิร์ฟเวอร์ตื่นอยู่แล้ว ranking ตอบใน 0.672 วินาที ไม่ต้องรอ ~40 วินาที
- คำขอที่ช้าที่สุด (มีแค่ 3 คำขอ จึงแสดงได้ 3 อันดับ):

| อันดับ | คำขอ | elapsed_s |
|---:|---|---:|
| 1 | timelapse lst | 0.906 |
| 2 | ranking | 0.672 |
| 3 | timelapse ndvi | 0.5 |

## ข้อสังเกตจากข้อมูล (รายงานอย่างเดียว)

- ranking: `above_who_reference_count` = 77 และ `below_who_reference_count` = 0 ทุกจังหวัดอยู่เหนือค่าอ้างอิง WHO 9 m²/คน
- `m2_per_person_urban` ต่ำสุด 35.72 (Bangkok Metropolis, rank 1) สูงสุด 3716.24 (Mae Hong Son, rank 77, `population_urban` = 5,897)
- อุณหภูมิพื้นผิวสูงสุด 5 อันดับดูได้ใน `c19-lists.md` รายการที่ 3 ค่าอันดับ 5 (35.88) กับ 6 (35.78) ไม่เท่ากัน

## ไฟล์

- `scripts/c19_fetch.py`: ดึงข้อมูล (อ่าน token จาก env `GAA_AUTH` อย่างเดียว ไม่เขียน token ลงไฟล์ ไม่เก็บ request headers)
- `scripts/c19_build.py`: สร้าง CSV และรายการจากผลดิบเท่านั้น
- `raw/*.json`, `raw/fetch-log.csv`: ผลดิบ
- `c19-provinces.csv` (UTF-8 with BOM), `c19-lists.md`, `c19-round1-summary.md`

คำสั่งที่ใช้ (รันจากโฟลเดอร์ `c19/` · ตัว python คือ `.venv` ใน clone, requests 2.34.2):

```
python -I -B scripts/c19_fetch.py --out .
python -I -B scripts/c19_build.py --c19 .
```

## ยังไม่ได้ทำ / ยังไม่ได้ตรวจ

- `GET /ndvi/{จังหวัด}` 77 จังหวัด (ประชากรทั้งจังหวัดและ `population_year`) รอการอนุมัติเพราะอาจคำนวณ GEE และเขียน Supabase จริง
- รายการที่ 1 และ 2 รอข้อมูลจากข้อข้างบน · รายการที่ 4 (ข่าวกรมอุตุนิยมวิทยา) ผู้ใช้ทำแยก
- ค่า env `WORLDPOP_YEAR` บนเซิร์ฟเวอร์จริง
- ยังไม่ commit และยังไม่ push

# C19 รอบแรก: ข้อมูล 77 จังหวัด ปี 2025 จากระบบจริง (สรุป)

- ผู้ทำ: ชยากร · สัปดาห์ที่ 5 (30 พ.ย. – 4 ธ.ค. 2569) · บรานช์ `30_04-chayakorn` สร้างจาก `origin/gis-unlock` ที่ `7501cc8`
- ที่มาของข้อมูล: backend ที่ deploy แล้ว `https://green-area-backend.onrender.com` (ข้อมูลจริง ไม่ใช่ synthetic)
- ดึง 2 ช่วง: ranking + timelapse เมื่อ 2026-11-29 22:26 +07:00 และ `/ndvi` 77 จังหวัด เมื่อ 22:44–22:47 +07:00
- งานนี้เป็นหลักฐานอย่างเดียว ไม่ได้แก้โค้ดของระบบ

## คำขอที่ยิง

| คำขอ | ผล | ไฟล์ผลดิบ |
|---|---|---|
| `GET /analysis/ranking?year=2025` (ไม่ใช้ token) | 200 · 77 แถว | `raw/ranking-2025.json` |
| `GET /timelapse/lst/provinces?start_year=2025&end_year=2025` | 200 · 77 จังหวัด | `raw/timelapse-lst-2025.json` |
| `GET /timelapse/ndvi/provinces?start_year=2025&end_year=2025` | 200 · 77 จังหวัด | `raw/timelapse-ndvi-2025.json` |
| `GET /ndvi/{จังหวัด}?year=2025` × 77 (ตามลำดับ rank ใน ranking) | 200 ทั้ง 77 | `raw/ndvi/<จังหวัด>.json` |

ทุกคำขอมีหนึ่งแถวใน `raw/fetch-log.csv` (80 แถว) · คอลัมน์ `from_cache` เพิ่มตอนดึง `/ndvi`
แถวของ ranking และ timelapse 3 แถวจึงใส่ `n/a` เพราะ endpoint เหล่านี้ไม่ส่งช่อง `from_cache` มา (ใส่ทีหลังด้วยมือตามที่ผู้ใช้สั่ง ไม่ใช่ค่าจาก API)

## ได้ข้อมูลครบกี่จังหวัด

- 77 จังหวัด ครบทุกคอลัมน์ใน `c19-provinces.csv` (ทุกคอลัมน์มีค่า 77/77)
- ชื่อจังหวัดของ ranking, timelapse ทั้งสองตัว และ `/ndvi` ตรงกันทุกตัวอักษร
- `population` ครบ 77/77 · ไม่มี `urban_area_km2` เป็น 0 จึงคำนวณ `urban_density_per_km2` ได้ทุกจังหวัด
- ไม่มีจังหวัดที่ขาด และไม่มีช่องที่ขาด

## คอลัมน์ของ c19-provinces.csv มาจากช่องไหน

| คอลัมน์ CSV | ที่มา (ชื่อช่องตามที่ API ส่งมาจริง) | หน่วย |
|---|---|---|
| `province` | ranking `body.data[].province` (ใช้ตามที่ได้ เช่น "Bangkok Metropolis") | – |
| `rank` | ranking `body.data[].rank` (1 = พื้นที่สีเขียวในเขตเมืองต่อคนน้อยที่สุด เรียงจากน้อยไปมาก) | – |
| `population_urban` | ranking `body.data[].population_urban` | คน |
| `urban_area_km2` | ranking `body.data[].urban_area_km2` | km² |
| `m2_per_person_urban` | ranking `body.data[].m2_per_person_urban` = green area per capita (ในเขตเมือง) | m²/คน |
| `ndvi_mean_urban` | ranking `body.data[].ndvi_mean_urban` = urban NDVI | – |
| `population` | `/ndvi/{จังหวัด}` `body.population` (ประชากรทั้งจังหวัด) | คน |
| `population_year` | `/ndvi/{จังหวัด}` `body.population_year` | ปี |
| `lst_2025_c` | timelapse lst `body.data[จังหวัด]["2025"]` (อุณหภูมิพื้นผิวเฉลี่ยทั้งจังหวัด) | °C |
| `ndvi_2025` | timelapse ndvi `body.data[จังหวัด]["2025"]` (NDVI ทั้งจังหวัด) | – |
| `urban_density_per_km2` | คำนวณ = `population_urban / urban_area_km2` ปัดทศนิยม 2 ตำแหน่ง | คน/km² |

ranking ยังส่ง `green_share_in_urban_pct` และ `green_in_urban_km2` และ `/ndvi` ส่งช่องอื่นอีกหลายช่อง (เช่น `ndvi_mean`, `green_area_pct`)
ช่องเหล่านี้อยู่ในผลดิบแต่ไม่ได้ใส่ใน CSV เพราะไม่อยู่ในรายการคอลัมน์ที่สั่ง

## population และ population_year

- `population` ครบ 77/77 · ผลรวม 77 จังหวัด = 71,649,200 คน (คำนวณจาก `c19-provinces.csv`)
- `population_year` ที่พบ: **2023 ทั้ง 77 จังหวัด** (ขอปี 2025 แต่ระบบใช้ปีล่าสุดที่มีในตาราง `province_population`
  ตามโค้ด `dependencies.py` `get_population` ที่ fallback ไปปีล่าสุดแล้วคืนปีจริงมาด้วย)
- ประชากรทั้งจังหวัด (`population`, ปี 2023) กับประชากรในเขตเมือง (`population_urban`) มาจากคนละแหล่งและคนละปี

## หมายเหตุ: ปีของประชากรในเขตเมือง

- ตามที่หัวหน้าแจ้ง `population_urban` มาจาก WorldPop ปี 2020 ไม่ใช่ปี 2025
- **ใน API ไม่มีช่องที่ยืนยันเรื่องนี้:** ranking ส่งแค่ `year` = 2025 (ปีของ NDVI) และไม่มีช่องปีของประชากร
  (ดูคีย์ใน `raw/ranking-2025.json`: province, rank, ndvi_mean_urban, green_share_in_urban_pct, green_in_urban_km2, urban_area_km2, population_urban, m2_per_person_urban)
- โค้ดที่ `7501cc8` สนับสนุนสิ่งที่หัวหน้าแจ้ง แต่ไม่ใช่หลักฐานจาก API:
  `dependencies.py` บรรทัด 29 `WORLDPOP_YEAR = int(os.getenv("WORLDPOP_YEAR", "2020"))` และ `routers/maps/analysis/urban.py`
  ใช้ `WORLDPOP_YEAR` คำนวณ `population_urban` แต่ ranking ไม่ได้เลือกช่อง `worldpop_year` ออกมา
  ยังไม่ได้ตรวจว่าเซิร์ฟเวอร์จริงตั้งค่า env `WORLDPOP_YEAR` ไว้เป็นอย่างอื่นหรือไม่
- ผลรวม `population_urban` ทั้ง 77 จังหวัด = 19,212,046 คน (คำนวณจาก `raw/ranking-2025.json`)

## from_cache และเวลาที่ใช้

ที่มา: `raw/fetch-log.csv` และ `body.from_cache` ใน `raw/ndvi/*.json`

- `from_cache`: **true 77 จังหวัด · false 0 จังหวัด** ไม่มีจังหวัดไหนคำนวณใหม่
- `/ndvi` 77 คำขอ: ผลรวม `elapsed_s` 86.235 วินาที · เริ่ม 22:44:41 จบคำขอสุดท้าย 22:47:23 +07:00 (ราว 2 นาที 42 วินาที รวมเว้น 1 วินาทีระหว่างคำขอ)
- ranking + timelapse 3 คำขอ: ผลรวม `elapsed_s` 2.078 วินาที (22:26:03–22:26:06)
- คำขอ `/ndvi` ที่ช้าที่สุด 5 อันดับ:

| อันดับ | จังหวัด | elapsed_s | from_cache |
|---:|---|---:|---|
| 1 | Bangkok Metropolis | 49.453 | true |
| 2 | Nan | 0.641 | true |
| 3 | Tak | 0.625 | true |
| 4 | Nonthaburi | 0.594 | true |
| 5 | Pathum Thani | 0.563 | true |

- Bangkok Metropolis เป็นคำขอแรกของรอบ `/ndvi` หลังเว้นจากรอบ ranking ราว 18 นาที และได้ `from_cache` = true
  จึงน่าจะเป็นเวลาที่เซิร์ฟเวอร์ Render ตื่นจากหลับ ไม่ใช่การคำนวณ (ยังไม่ได้ตรวจ log ของเซิร์ฟเวอร์)
- ช้าที่สุดเมื่อรวมทุกคำขอ: Bangkok Metropolis 49.453 · timelapse lst 0.906 · ranking 0.672 · Nan 0.641 · Tak 0.625

## ข้อสังเกต (รายงานอย่างเดียว)

- **`/ndvi` อาจเขียนลง Supabase จริง:** ในโค้ดที่ `7501cc8` (`routers/ndvi/endpoints.py` บรรทัด 272–345)
  ถ้าแถวปี 2025 ใน `ndvi_annual` ไม่มีหรือถูกนับว่าเก่า (`routers/ndvi/compute.py` `_is_stale`: `cache_version` < 2
  หรือขาด `green_area_pct`, `total_area_km2`, `data_quality`, `canopy`, `validation`) endpoint จะลบแถวนั้นออกจาก Supabase จริง
  คำนวณ GEE ใหม่ และ insert แถวใหม่ · ผู้ใช้อนุมัติให้ยิงในแชตแล้ว · **ผลจริง: คำนวณใหม่ 0 จังหวัด** (`from_cache` = true ทั้ง 77)
- **ไม่ทราบว่าเซิร์ฟเวอร์ deploy commit ไหน · ช่องที่ได้ตรงกับ NDVIResponse ทั้งที่ 7501cc8 และ ccca287 (ยังไม่มีหลักฐาน)**
  `/ndvi/{province_name}` ประกาศ `response_model=NDVIResponse` (`routers/ndvi/endpoints.py` บรรทัด 272 ที่ `7501cc8`, บรรทัด 261 ที่ `ccca287` = origin/main)
  และ `class NDVIResponse` (`schemas.py` บรรทัด 126–145 เหมือนกันทั้งสอง commit) มี `dense_area_pct`, `dense_area_km2` แต่ไม่มี `cached_at`
  FastAPI จึงตัด `cached_at` ที่ endpoint คืนมาทิ้งก่อนส่งทุกครั้ง · body ที่ได้มี 17 ช่องตรงกับ NDVIResponse
  จึงใช้แยกไม่ได้ว่าเซิร์ฟเวอร์รัน commit ไหน
- ranking: `above_who_reference_count` = 77 และ `below_who_reference_count` = 0 ทุกจังหวัดอยู่เหนือค่าอ้างอิง WHO 9 m²/คน
- `m2_per_person_urban` ต่ำสุด 35.72 (Bangkok Metropolis, rank 1) สูงสุด 3716.24 (Mae Hong Son, rank 77, `population_urban` = 5,897)
- รายการทั้ง 3 ใน `c19-lists.md` ค่าอันดับ 5 กับ 6 ไม่เท่ากันทุกรายการ

## ไฟล์

- `scripts/c19_fetch.py`: ดึง ranking + timelapse
- `scripts/c19_fetch_ndvi.py`: ดึง `/ndvi` 77 จังหวัด (ทำต่อจากจังหวัดที่ค้างได้ · หยุดเมื่อเกินเวลา, status ไม่ใช่ 200 หรือไม่มี population)
- `scripts/c19_build.py`: สร้าง CSV และรายการจากผลดิบเท่านั้น
- ทุกสคริปต์อ่าน token จาก env `GAA_AUTH` อย่างเดียว ไม่เขียน token ลงไฟล์ ไม่เก็บ request headers
- `raw/*.json`, `raw/ndvi/*.json` (77 ไฟล์), `raw/fetch-log.csv`: ผลดิบ
- `c19-provinces.csv` (UTF-8 with BOM), `c19-lists.md`, `c19-round1-summary.md`

คำสั่งที่ใช้ (รันจากโฟลเดอร์ `c19/` · ตัว python คือ `.venv` ใน clone, requests 2.34.2):

```
python -I -B scripts/c19_fetch.py --out .
python -I -B scripts/c19_fetch_ndvi.py --out .
python -I -B scripts/c19_build.py --c19 .
```

## ยังไม่ได้ทำ / ยังไม่ได้ตรวจ

- รายการที่ 4 (ข่าวกรมอุตุนิยมวิทยา) ผู้ใช้ทำแยก
- ค่า env `WORLDPOP_YEAR` และ commit ที่ deploy บนเซิร์ฟเวอร์จริง
- log ของเซิร์ฟเวอร์ (ยืนยันว่า 49 วินาทีของ Bangkok Metropolis คือเวลาตื่นจากหลับ)

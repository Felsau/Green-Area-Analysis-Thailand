-- Migration 060: planting_records — บันทึกการปลูกจริงตามจุดที่ระบบแนะนำ (use case 10)
-- รันบน Supabase SQL Editor · ต้องมีแค่ 000-026 ไม่พึ่งตาราง GIS (027-059)
--
-- เป็นข้อมูลผู้ใช้ ไม่ใช่ cache → ห้ามเพิ่มใน CACHE_TABLES ของ main.py
-- ระบบเก็บตามที่ผู้ใช้กรอก ไม่ได้ตรวจสอบภาคสนาม
--
-- recommendation_id ใช้ ON DELETE SET NULL เพราะ planting_recommendations เป็น cache
-- ที่ถูกลบแล้วคำนวณใหม่ บันทึกของผู้ใช้ต้องอยู่ต่อ (ตำแหน่งจุดที่แนะนำเก็บซ้ำไว้ใน location)
-- user_id ใช้ ON DELETE CASCADE เหมือน saved_areas (013) — ลบบัญชีแล้วบันทึกถูกลบตาม
--
-- รันซ้ำได้

BEGIN;

CREATE TABLE IF NOT EXISTS planting_records (
  id                BIGSERIAL PRIMARY KEY,
  user_id           UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  recommendation_id BIGINT REFERENCES planting_recommendations(id) ON DELETE SET NULL,
  province          TEXT NOT NULL REFERENCES provinces(name_en),
  district          TEXT,                     -- NULL = ระบุอำเภอไม่ได้
  year              INTEGER NOT NULL,         -- ปีที่บันทึกผล (เวลาไทย)
  location          JSONB NOT NULL,           -- {lat, lng, recommended?: {lat, lng}}
  species           TEXT NOT NULL,
  quantity          INTEGER NOT NULL,
  planting_date     DATE,
  tree_age          DOUBLE PRECISION,         -- อายุต้นไม้ (ปี) ณ วันที่บันทึก
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  -- MATCH SIMPLE ไม่เช็คแถวที่ district เป็น NULL (เหมือน migration 021)
  CONSTRAINT fk_planting_records_district
    FOREIGN KEY (province, district) REFERENCES districts(province, name_en),
  CONSTRAINT planting_records_year_range CHECK (year BETWEEN 1980 AND 2100),
  CONSTRAINT planting_records_species_length
    CHECK (char_length(btrim(species)) BETWEEN 1 AND 100),
  CONSTRAINT planting_records_quantity_range CHECK (quantity BETWEEN 1 AND 1000000),
  CONSTRAINT planting_records_tree_age_range
    CHECK (tree_age IS NULL OR tree_age BETWEEN 0 AND 200),
  CONSTRAINT planting_records_date_or_age
    CHECK (planting_date IS NOT NULL OR tree_age IS NOT NULL),
  -- ใช้ CASE เพราะ CHECK ปล่อยผ่านเมื่อผลเป็น NULL (ไม่มี key lat/lng)
  CONSTRAINT planting_records_location_point CHECK (
    CASE WHEN jsonb_typeof(location->'lat') = 'number'
          AND jsonb_typeof(location->'lng') = 'number'
         THEN (location->>'lat')::numeric BETWEEN -90 AND 90
          AND (location->>'lng')::numeric BETWEEN -180 AND 180
         ELSE FALSE
    END)
);

CREATE INDEX IF NOT EXISTS idx_planting_records_province_created
  ON planting_records(province, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_planting_records_user_id
  ON planting_records(user_id);
CREATE INDEX IF NOT EXISTS idx_planting_records_recommendation_id
  ON planting_records(recommendation_id);

-- deny-all เหมือนตารางอื่น (migration 018) — backend ใช้ service-role เท่านั้น
ALTER TABLE planting_records ENABLE ROW LEVEL SECURITY;

COMMIT;

-- ตรวจผล — ต้องได้ rowsecurity = true และ constraint ครบ (recommendation_id เป็น SET NULL):
--   SELECT rowsecurity FROM pg_tables WHERE tablename = 'planting_records';
--   SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint
--    WHERE conrelid = 'planting_records'::regclass ORDER BY conname;

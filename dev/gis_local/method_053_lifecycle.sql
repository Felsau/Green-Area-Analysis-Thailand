-- 053 rolled-back lifecycle (caller: BEGIN; settings; migration; ledger; this; ROLLBACK).
-- Settings from the caller (method_v2_local.py), all built by the Python registry, never by the SQL under test:
--   t.methods  gis_worker.gee_contracts.method_for(product, month) under LEGACY_V2, keyed 'product:month' (26 docs)
--   t.case_v2  a mock case validated by gis_worker.gee_mock_queue.mock_case (NDVI annual, legacy-v2)
--   t.case_v1  the same case with the request and output method set to the legacy-v1 Method
SET LOCAL ROLE gis_owner;
DO $t$ DECLARE expected jsonb:=current_setting('t.methods')::jsonb; v2 jsonb:=current_setting('t.case_v2')::jsonb;
 v1 jsonb:=current_setting('t.case_v1')::jsonb; product text; m integer; got jsonb; ok boolean;
BEGIN
 IF (SELECT count(*) FROM jsonb_object_keys(expected))<>26 THEN RAISE EXCEPTION 'T_EXPECTED_SIZE'; END IF;
 -- 1. The Live/Genuine validators' Method is exactly the Python legacy-v2 Method for every product and month.
 FOREACH product IN ARRAY ARRAY['ndvi','lst'] LOOP
  FOR m IN 0..12 LOOP
   got:=gis.gee_live_method(product,m);
   IF got IS DISTINCT FROM expected->(product||':'||m) THEN RAISE EXCEPTION 'T_METHOD_MISMATCH % % %',product,m,left(got::text,240); END IF;
   IF got->>'version' IS DISTINCT FROM product||(CASE WHEN m=0 THEN '-annual-legacy-v2' ELSE '-monthly-legacy-v2' END) THEN
    RAISE EXCEPTION 'T_METHOD_NOT_V2 % %',product,m; END IF;
  END LOOP;
 END LOOP;
 IF gis.gee_live_method('ndvi',13) IS NOT NULL OR gis.gee_live_method('canopy',0) IS NOT NULL THEN RAISE EXCEPTION 'T_METHOD_OUT_OF_RANGE'; END IF;
 -- 2. New mock cases (043 trigger as replaced by 053): legacy-v1 is refused, legacy-v2 is accepted.
 IF v1->'request'->>'method_version'<>'ndvi-annual-legacy-v1' OR v2->'request'->>'method_version'<>'ndvi-annual-legacy-v2' THEN
  RAISE EXCEPTION 'T_CASE_FIXTURE'; END IF;
 ok:=false;
 BEGIN INSERT INTO gis.gee_mock_cases(value) VALUES(v1);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_GEE_MOCK_OUTPUT_INVALID'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_V1_CASE_ACCEPTED'; END IF;
 INSERT INTO gis.gee_mock_cases(value) VALUES(v2);
 IF NOT EXISTS(SELECT 1 FROM gis.gee_mock_cases WHERE value->>'request_sha256'=v2->>'request_sha256') THEN RAISE EXCEPTION 'T_V2_CASE_MISSING'; END IF;
 -- 3. The ledger row this transaction wrote is the only change to the ledger.
 IF (SELECT max(version) FROM gis.schema_migrations)<>53 THEN RAISE EXCEPTION 'T_LEDGER'; END IF;
 RAISE NOTICE 'LIFECYCLE_053_PASS';
END $t$;
RESET ROLE;

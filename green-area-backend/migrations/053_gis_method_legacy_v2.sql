-- 053 NDVI/LST method legacy-v2 (W7 decision, docs/gis/w7-legacy-v1-scope.md option 2).
-- main commit 78f0219 corrected the Dashboard science: Landsat QA_PIXEL mask bits (3,4) -> (1,2,3,4), and
-- monthly NDVI now uses the annual scene filter (< 20 %, falling back to < 80 % when a month has no scene
-- under 20 %) instead of a fixed < 80 %. It also moved values between gee_utils.py and routers/ndvi/compute.py,
-- so the reviewed legacy-v1 source identity no longer matches the code on disk.
-- legacy-v1 is not edited: 035/044 and every recorded input, case, request, manifest and candidate keep the
-- v1 identity they were made with (all those rows are immutable and are not re-validated here). From this
-- migration on, new Live/Genuine inputs and new mock cases must name legacy-v2; a queued v1 request is not
-- computed by the worker (PROCESSING_METHOD_UNREVIEWED / GEE_METHOD_MISMATCH) and must be resubmitted as v2.
-- The v2 Method documents below are exactly gis_worker.gee_contracts.method_for(product, month) under
-- method_registry.LEGACY_V2 (tests/test_source_integrity.py compares them byte for byte as JSON). Their
-- legacy_sources are function-level bindings (scheme python-ast-subset-sha256-v1): only the functions and
-- constants the computation uses are hashed, so comments or unrelated Dashboard code do not change them.
-- Offline-synthetic and gee_dashboard manifests (035/048 processing_manifest) move to v2 in migration 054.
-- The attested operator supplies BEGIN/runtime proof and the INSERT-only ledger entry.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=52 AND sha256='329ce1a52a47db9735a8fca99488e00f0881c0403a4878268f07c77f6f229875')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=53)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_052_REQUIRED';END IF;
END $guard$;
SET LOCAL ROLE gis_owner;
SELECT gis.assert_environment();

-- 1. Live/Genuine input validators (044 validate_gee_live_case, 047 replacement) compare every new input's
--    method with this function. Same signature, language, volatility and search_path as 044; owner and ACL
--    are kept by CREATE OR REPLACE.
CREATE OR REPLACE FUNCTION gis.gee_live_method(product text,month integer) RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $f$ SELECT CASE WHEN product='ndvi' AND month=0 THEN '{"version":"ndvi-annual-legacy-v2","product":"ndvi","frequency":"annual","collections":["COPERNICUS/S2_SR_HARMONIZED","GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"],"bands":["B8","B4","cs"],"units":"unitless","scene_cloud_lt":20,"fallback_cloud_lt":80,"clear_score_gte":0.6,"reflectance_divisor":10000,"qa_mask_bits":[],"st_multiplier":null,"st_offset_kelvin":null,"celsius_subtract":null,"composite":"median_bands_then_normalized_difference","mask_negative_ndvi":true,"reduction_scale_m":500,"best_effort":true,"tile_scale":4,"max_pixels":10000000000,"legacy_sources":[["gee_utils.py","9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a"],["routers/ndvi/compute.py","795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247"],["routers/lst.py","1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b"]]}'::jsonb WHEN product='ndvi' AND month BETWEEN 1 AND 12 THEN '{"version":"ndvi-monthly-legacy-v2","product":"ndvi","frequency":"monthly","collections":["COPERNICUS/S2_SR_HARMONIZED","GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"],"bands":["B8","B4","cs"],"units":"unitless","scene_cloud_lt":20,"fallback_cloud_lt":80,"clear_score_gte":0.6,"reflectance_divisor":10000,"qa_mask_bits":[],"st_multiplier":null,"st_offset_kelvin":null,"celsius_subtract":null,"composite":"median_bands_then_normalized_difference","mask_negative_ndvi":false,"reduction_scale_m":500,"best_effort":true,"tile_scale":null,"max_pixels":10000000000,"legacy_sources":[["gee_utils.py","9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a"],["routers/ndvi/compute.py","795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247"],["routers/lst.py","1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b"]]}'::jsonb WHEN product='lst' AND month=0 THEN '{"version":"lst-annual-legacy-v2","product":"lst","frequency":"annual","collections":["LANDSAT/LC08/C02/T1_L2","LANDSAT/LC09/C02/T1_L2"],"bands":["ST_B10","QA_PIXEL"],"units":"celsius","scene_cloud_lt":40,"fallback_cloud_lt":null,"clear_score_gte":null,"reflectance_divisor":null,"qa_mask_bits":[1,2,3,4],"st_multiplier":0.00341802,"st_offset_kelvin":149.0,"celsius_subtract":273.15,"composite":"scale_then_median","mask_negative_ndvi":false,"reduction_scale_m":500,"best_effort":true,"tile_scale":null,"max_pixels":10000000000,"legacy_sources":[["gee_utils.py","9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a"],["routers/ndvi/compute.py","795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247"],["routers/lst.py","1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b"]]}'::jsonb WHEN product='lst' AND month BETWEEN 1 AND 12 THEN '{"version":"lst-monthly-legacy-v2","product":"lst","frequency":"monthly","collections":["LANDSAT/LC08/C02/T1_L2","LANDSAT/LC09/C02/T1_L2"],"bands":["ST_B10","QA_PIXEL"],"units":"celsius","scene_cloud_lt":40,"fallback_cloud_lt":null,"clear_score_gte":null,"reflectance_divisor":null,"qa_mask_bits":[1,2,3,4],"st_multiplier":0.00341802,"st_offset_kelvin":149.0,"celsius_subtract":273.15,"composite":"scale_then_median","mask_negative_ndvi":false,"reduction_scale_m":500,"best_effort":true,"tile_scale":null,"max_pixels":10000000000,"legacy_sources":[["gee_utils.py","9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a"],["routers/ndvi/compute.py","795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247"],["routers/lst.py","1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b"]]}'::jsonb END $f$;

-- 2. Mock cases (043): the exact 043 body with the method version changed from legacy-v1 to legacy-v2.
CREATE OR REPLACE FUNCTION gis.validate_gee_mock_case() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE v jsonb:=NEW.value; r jsonb; o jsonb; y integer; m integer; product text; method text; start_value date; end_value date;
BEGIN
 PERFORM gis.assert_environment();
 PERFORM gis.keys(v,ARRAY['request','request_canonical','request_sha256','geometry','geometry_canonical','geometry_sha256','output','output_canonical','output_sha256']);
 IF NOT v ?& ARRAY['request','request_canonical','request_sha256','geometry','geometry_canonical','geometry_sha256','output','output_canonical','output_sha256']
 OR octet_length(v::text)>32768 THEN RAISE EXCEPTION 'GIS_GEE_MOCK_CASE_INVALID'; END IF;
 IF COALESCE(v->>'request_sha256','') !~ '^[0-9a-f]{64}$'
 OR COALESCE(v->>'geometry_sha256','') !~ '^[0-9a-f]{64}$'
 OR COALESCE(v->>'output_sha256','') !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'GIS_GEE_MOCK_HASH_MISMATCH'; END IF;
 r:=v->'request';o:=v->'output'->'content';
 IF r->'schema_version' IS DISTINCT FROM '1'::jsonb OR r->>'mode' IS DISTINCT FROM 'live_gee'
 OR r->'input_revision' IS DISTINCT FROM '1'::jsonb OR r->'boundary'->>'scope' IS DISTINCT FROM 'province'
 OR r->'boundary'->>'crs' IS DISTINCT FROM 'EPSG:4326'
 OR r->>'product' NOT IN ('ndvi','lst') OR r->>'product' IS NULL
 OR COALESCE(r->'period'->>'year','') !~ '^[0-9]{4}$' OR COALESCE(r->'period'->>'month','') !~ '^[0-9]{1,2}$'
 OR NOT EXISTS(SELECT 1 FROM public.provinces WHERE name_en=r->'boundary'->>'province') THEN
  RAISE EXCEPTION 'GIS_GEE_MOCK_REQUEST_INVALID'; END IF;
 y:=(r->'period'->>'year')::integer;m:=(r->'period'->>'month')::integer;product:=r->>'product';
 IF y<(CASE WHEN product='ndvi' THEN 2017 ELSE 2013 END) OR y>2200 OR m NOT BETWEEN 0 AND 12 THEN RAISE EXCEPTION 'GIS_GEE_MOCK_PERIOD_INVALID'; END IF;
 start_value:=make_date(y,CASE WHEN m=0 THEN 1 ELSE m END,1);
 end_value:=CASE WHEN m=0 THEN make_date(y+1,1,1) ELSE (start_value+interval '1 month')::date END;
 method:=product||CASE WHEN m=0 THEN '-annual-legacy-v2' ELSE '-monthly-legacy-v2' END;
 IF r->'period'->>'start' IS DISTINCT FROM start_value::text OR r->'period'->>'end_exclusive' IS DISTINCT FROM end_value::text
 OR r->>'method_version' IS DISTINCT FROM method
 OR o->'schema_version' IS DISTINCT FROM '1'::jsonb OR o->>'mode' IS DISTINCT FROM 'live_gee'
 OR o->>'execution' IS DISTINCT FROM 'mock' OR o->'synthetic' IS DISTINCT FROM 'true'::jsonb
 OR o->'publishable' IS DISTINCT FROM 'false'::jsonb OR o->>'endpoint_parity' IS DISTINCT FROM 'summary_only'
 OR o->'boundary' IS DISTINCT FROM r->'boundary' OR o->'period' IS DISTINCT FROM r->'period'
 OR o->'input_revision' IS DISTINCT FROM r->'input_revision' OR o->'method'->>'version' IS DISTINCT FROM method
 OR o->'method'->>'product' IS DISTINCT FROM product
 OR o->'method'->>'units' IS DISTINCT FROM (CASE WHEN product='ndvi' THEN 'unitless' ELSE 'celsius' END)
 OR o->>'status' NOT IN ('candidate','no_data','incomplete','failed') OR o->>'status' IS NULL THEN
  RAISE EXCEPTION 'GIS_GEE_MOCK_OUTPUT_INVALID'; END IF;
 -- Python's A6.1 validator owns canonical formatting and scientific invariants.
 -- SQL independently binds exact parsed documents and their declared byte hashes;
 -- workers/clients have no permission to register or replace those documents.
 IF (v->>'request_canonical')::jsonb IS DISTINCT FROM jsonb_build_object('request',r-'request_id','method',o->'method')
 OR (v->>'geometry_canonical')::jsonb IS DISTINCT FROM v->'geometry'
 OR (v->>'output_canonical')::jsonb IS DISTINCT FROM o
 OR v->>'request_sha256' IS DISTINCT FROM encode(sha256(convert_to(v->>'request_canonical','UTF8')),'hex')
 OR v->>'geometry_sha256' IS DISTINCT FROM encode(sha256(convert_to(v->>'geometry_canonical','UTF8')),'hex')
 OR v->>'output_sha256' IS DISTINCT FROM encode(sha256(convert_to(v->>'output_canonical','UTF8')),'hex')
 OR r->'boundary'->>'geometry_sha256' IS DISTINCT FROM v->>'geometry_sha256'
 OR o->>'request_hash' IS DISTINCT FROM v->>'request_sha256'
 OR v->'output'->>'output_sha256' IS DISTINCT FROM v->>'output_sha256' THEN
  RAISE EXCEPTION 'GIS_GEE_MOCK_HASH_MISMATCH'; END IF;
 RETURN NEW;
END $f$;

RESET ROLE;

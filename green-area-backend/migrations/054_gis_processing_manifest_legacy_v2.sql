-- 054 Offline-synthetic and gee_dashboard processing manifests move to method legacy-v2 (W7 option 2).
-- gis.processing_manifest (035, wrapped by 048) builds every processing manifest from gis.processing_source,
-- which still wrote the legacy-v1 labels: cloud_mask 'landsat-qa-bits3-4-scene40' / '...-monthly80' and the v1
-- legacy_pipeline_sha256. gee_dashboard jobs are computed by the Dashboard code, which runs the legacy-v2
-- science (main 78f0219: Landsat QA bits 1-4, monthly NDVI < 20 % with a < 80 % fallback), so their labels
-- were wrong; offline-synthetic manifests were v1-pinned, so the worker refused every new one.
-- From this migration on processing_source writes the legacy-v2 labels and identity (the function-level
-- binding of method_registry.LEGACY_V2; tests/test_source_integrity.py checks them against Python).
-- Recorded manifests keep the v1 labels they were made with: a v1-labelled manifest is accepted only for an
-- edition created before this migration (gis.u054_v2_cutover), and every other field of it is still checked
-- exactly as before by rebuilding it through the v2 builder. A new v1-labelled manifest is refused
-- (GIS_PROCESSING_METHOD_V1_REJECT_ONLY). No row, earlier function body or applied file is edited.
-- The attested operator supplies BEGIN/runtime proof and the INSERT-only ledger entry.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=53 AND sha256='f1f7d66571e96517443d42abf217d3c209663f5c691676b8de2a48f2b86ea9fb')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=54)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_053_REQUIRED';END IF;
END $guard$;
SET LOCAL ROLE gis_owner;
SELECT gis.assert_environment();

-- 1. The cutover: editions created before this transaction are the only ones that may carry v1 labels.
DO $cutover$ BEGIN
 EXECUTE format('CREATE FUNCTION gis.u054_v2_cutover() RETURNS timestamptz LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS %L',
  format('SELECT %L::timestamptz',clock_timestamp()));
END $cutover$;

-- 2. The manifest labels of each method (legacy-v1 values are exactly those 035 wrote).
CREATE FUNCTION gis.u054_labels(p_method text,p_metric text) RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $f$
 SELECT CASE p_method
  WHEN 'legacy-v1' THEN jsonb_build_object('cloud_mask',CASE WHEN p_metric='ndvi' THEN 's2-cloud-score-plus-0.6-scene20-fallback80-monthly80' ELSE 'landsat-qa-bits3-4-scene40' END,'legacy_pipeline_sha256','{"gee_utils.py":"d1f25fdca1c0562379d5f98002e9bea0a3c94d36f71df6bea45ec6bf94a9a175","ndvi_compute.py":"87b22a35e9dd610e6359f375de5dd9cfebd666bdcee28a22363179155b1febcd","lst.py":"748dcc2d6cc33108bdb7f07effadc2bcbb202e6436703fec68d7d0017004176f"}'::jsonb)
  WHEN 'legacy-v2' THEN jsonb_build_object('cloud_mask',CASE WHEN p_metric='ndvi' THEN 's2-cloud-score-plus-0.6-scene20-fallback80-monthly20-fallback80' ELSE 'landsat-qa-bits1-2-3-4-scene40' END,'legacy_pipeline_sha256','{"gee_utils.py":"9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a","ndvi_compute.py":"795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247","lst.py":"1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b"}'::jsonb)
 END
$f$;
-- Same manifest with the labels of p_method (schema 9 manifests carry no legacy_pipeline_sha256).
CREATE FUNCTION gis.u054_relabel(p_manifest jsonb,p_method text) RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,gis AS $f$
 SELECT p_manifest||CASE WHEN p_manifest ? 'legacy_pipeline_sha256' THEN gis.u054_labels(p_method,p_manifest->>'metric')
  ELSE jsonb_build_object('cloud_mask',gis.u054_labels(p_method,p_manifest->>'metric')->'cloud_mask') END
$f$;

-- 3. New manifests: the 035 source fields with the legacy-v2 labels.
ALTER FUNCTION gis.processing_source(text,text) RENAME TO u054_v1_processing_source;
CREATE FUNCTION gis.processing_source(p_metric text,p_scenario text) RETURNS jsonb
LANGUAGE sql IMMUTABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
 SELECT gis.u054_v1_processing_source(p_metric,p_scenario)||gis.u054_labels('legacy-v2',p_metric)
$f$;

-- 4. Recorded v1 manifests still hash and validate; new ones cannot be v1.
ALTER FUNCTION gis.manifest_hash(jsonb) RENAME TO u054_previous_manifest_hash;
CREATE FUNCTION gis.manifest_hash(p_manifest jsonb) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
BEGIN
 IF jsonb_typeof(p_manifest)='object' AND p_manifest->'schema_version' IN ('3'::jsonb,'9'::jsonb)
   AND p_manifest->>'metric' IN ('ndvi','lst') AND p_manifest IS NOT DISTINCT FROM gis.u054_relabel(p_manifest,'legacy-v1') THEN
   IF NOT EXISTS(SELECT 1 FROM gis.editions e WHERE e.manifest=p_manifest AND e.created_at<gis.u054_v2_cutover()) THEN
     RAISE EXCEPTION 'GIS_PROCESSING_METHOD_V1_REJECT_ONLY'; END IF;
   PERFORM gis.u054_previous_manifest_hash(gis.u054_relabel(p_manifest,'legacy-v2'));
   RETURN encode(sha256(convert_to(p_manifest::text,'UTF8')),'hex');
 END IF;
 RETURN gis.u054_previous_manifest_hash(p_manifest);
END $f$;

-- 5. The processing catalog check (exact 048 body plus the marked 054 lines) compares a recorded v1
--    edition with its rebuilt manifest under the v1 labels.
CREATE OR REPLACE FUNCTION gis.check_processing_catalog() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE eid uuid; jid uuid; e gis.editions%ROWTYPE; d gis.datasets%ROWTYPE; request gis.processing_requests%ROWTYPE;
 j gis.jobs%ROWTYPE; a gis.attempts%ROWTYPE; r gis.results%ROWTYPE; manifest_value jsonb; gee boolean;
BEGIN
 IF TG_TABLE_NAME IN ('editions','processing_requests') THEN
   IF TG_TABLE_NAME='editions' THEN eid:=NEW.id; ELSE eid:=NEW.edition_id; END IF;
 ELSE
   IF TG_TABLE_NAME='jobs' THEN jid:=NEW.id; ELSE jid:=NEW.job_id; END IF;
   SELECT edition_id INTO eid FROM gis.jobs WHERE id=jid;
 END IF;
 SELECT * INTO e FROM gis.editions WHERE id=eid;
 SELECT * INTO request FROM gis.processing_requests WHERE edition_id=eid;
 IF request.id IS NULL THEN
   IF e.manifest->'schema_version' IN ('3'::jsonb,'9'::jsonb) OR (jid IS NOT NULL AND EXISTS(SELECT 1 FROM gis.jobs WHERE id=jid AND kind='process_offline_edition')) THEN
     RAISE EXCEPTION 'GIS_PROCESSING_ASSOCIATION_REQUIRED'; END IF;
   RETURN NULL;
 END IF;
 gee:=request.mode='gee_dashboard';
 SELECT * INTO d FROM gis.datasets WHERE id=e.dataset_id;
 manifest_value:=gis.processing_manifest(jsonb_build_object('province',request.province,'district',request.district,'metric',request.metric,
   'data_year',request.data_year,'month',request.month,'mode',request.mode,'scenario',request.scenario,'expected_revision',1)
   ||CASE WHEN gee THEN jsonb_build_object('requested_on',to_char((request.created_at AT TIME ZONE 'UTC')::date,'YYYY-MM-DD')) ELSE '{}'::jsonb END);
 -- 054: an edition recorded before legacy-v2 keeps the v1 labels it was made with; everything else is rebuilt as before.
 IF e.created_at<gis.u054_v2_cutover() AND e.manifest IS NOT DISTINCT FROM gis.u054_relabel(e.manifest,'legacy-v1') THEN
   manifest_value:=gis.u054_relabel(manifest_value,'legacy-v1'); END IF;
 IF e.dataset_id IS DISTINCT FROM request.dataset_id OR e.manifest IS DISTINCT FROM manifest_value
   OR e.input_hash IS DISTINCT FROM gis.manifest_hash(manifest_value) OR e.input_revision<>1
   OR d.province IS DISTINCT FROM request.province OR d.data_year IS DISTINCT FROM request.data_year OR d.month IS DISTINCT FROM request.month
   OR d.kind IS DISTINCT FROM 'geotiff' OR d.purpose IS DISTINCT FROM request.metric
   OR e.validated_result_id IS NOT NULL OR e.state NOT IN ('draft','validating') OR d.active_edition_id=e.id THEN
   RAISE EXCEPTION 'GIS_PROCESSING_INPUT_INVARIANT'; END IF;
 FOR j IN SELECT * FROM gis.jobs WHERE edition_id=e.id LOOP
   IF j.kind<>'process_offline_edition' OR j.validator_version<>(CASE WHEN gee THEN 'gee-dashboard-v1' ELSE 'gee-offline-v1' END) THEN
     RAISE EXCEPTION 'GIS_WORKER_PROTOCOL_MISMATCH'; END IF;
   IF j.state='succeeded' THEN
     SELECT * INTO a FROM gis.attempts WHERE job_id=j.id AND attempt_no=j.attempt_count;
     SELECT * INTO r FROM gis.results WHERE job_id=j.id;
     PERFORM gis.validate_processing_report(a.validation_report,e,j);
     IF a.state IS DISTINCT FROM 'succeeded' OR r.report IS DISTINCT FROM a.validation_report
       OR a.validation_report->'valid' IS DISTINCT FROM 'true'::jsonb
       OR r.provider IS DISTINCT FROM (CASE WHEN gee THEN 'gee_dashboard' ELSE 'offline_processing' END) THEN
       RAISE EXCEPTION 'GIS_PROCESSING_RESULT_INVARIANT'; END IF;
   END IF;
 END LOOP;
 IF TG_TABLE_NAME='attempts' THEN
   IF NEW.state='failed' THEN
     SELECT * INTO j FROM gis.jobs WHERE id=NEW.job_id;
     PERFORM gis.validate_processing_report(NEW.validation_report,e,j);
     IF NEW.validation_report->'valid' IS DISTINCT FROM 'false'::jsonb THEN RAISE EXCEPTION 'GIS_PROCESSING_REPORT_INVALID'; END IF;
   END IF;
 END IF;
 RETURN NULL;
END $f$;

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='gis' AND (p.proname IN ('processing_source','manifest_hash','check_processing_catalog') OR p.proname LIKE 'u054\_%') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,anon,authenticated,service_role,gis_worker,gis_native_worker,gis_gee_mock_worker,gis_gee_live_worker,gis_gee_safety_worker,gis_gee_transport_recorder,gis_gee_https_worker,gis_gee_https_recorder',f.sig);
 END LOOP;
END $acl$;
RESET ROLE;

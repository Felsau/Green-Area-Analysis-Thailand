-- 054 probe, part 1: runs BEFORE migration 054 inside the same rolled-back transaction (caller: BEGIN; settings;
-- this; RESET ROLE; migration; ledger; manifest_054_lifecycle.sql; ROLLBACK).
-- Records one offline-synthetic and one gee_dashboard job exactly as production 048 code does, so their editions
-- carry the legacy-v1 labels and were created before the 054 cutover.
-- Settings t.actor (officer), t.worker (another profile), t.province come from gee_dashboard_local._prelude
-- (which also requires an idle queue); t.labels comes from processing_provider.source_spec per method.
SET LOCAL ROLE gis_owner;
DO $b$ DECLARE a uuid:=current_setting('t.actor')::uuid; p text:=current_setting('t.province');
 labels jsonb:=current_setting('t.labels')::jsonb; c jsonb; g jsonb;
BEGIN
 IF EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=54) THEN RAISE EXCEPTION 'T_BEFORE_RUNS_AFTER_054'; END IF;
 c:=gis.processing_command(a,'eeeeeeee-0540-4000-8000-000000000001','create',jsonb_build_object('province',p,'district',null,'metric','ndvi',
   'data_year',2024,'month',0,'mode','offline_synthetic','scenario','standard','expected_revision',1));
 IF c->'status'<>'202'::jsonb OR c->'body'->'metadata'->>'cloud_mask' IS DISTINCT FROM labels#>>'{legacy-v1,ndvi}'
   OR c->'body'->'metadata'->'legacy_pipeline_sha256' IS DISTINCT FROM labels#>'{legacy-v1,identity}' THEN RAISE EXCEPTION 'T_RECORDED_OFFLINE_NOT_V1 %',c; END IF;
 g:=gis.processing_command(a,'eeeeeeee-0540-4000-8000-000000000002','create',jsonb_build_object('province',p,'district',null,'metric','lst',
   'data_year',2023,'month',4,'mode','gee_dashboard','scenario','standard','expected_revision',1));
 IF g->'status'<>'202'::jsonb OR g->'body'->'metadata'->>'cloud_mask' IS DISTINCT FROM labels#>>'{legacy-v1,lst}'
   OR g->'body'->'metadata'->>'cache_table'<>'province_lst_monthly' THEN RAISE EXCEPTION 'T_RECORDED_GEE_NOT_V1 %',g; END IF;
 PERFORM set_config('t.recorded_offline',c->'body'->>'id',true), set_config('t.recorded_gee',g->'body'->>'id',true);
END $b$;
-- The 048 catalog check accepts both rows before 054 replaces it.
SET CONSTRAINTS ALL IMMEDIATE;
SET CONSTRAINTS ALL DEFERRED;

-- 054 probe, part 2: runs AFTER migration 054 and its ledger row, inside the same rolled-back transaction.
-- t.recorded_offline / t.recorded_gee are the jobs manifest_054_before.sql recorded with legacy-v1 labels.
-- t.labels holds processing_provider.source_spec labels and identity per method (computed in Python).
SET LOCAL ROLE gis_owner;
DO $t$ DECLARE a uuid:=current_setting('t.actor')::uuid; p text:=current_setting('t.province');
 labels jsonb:=current_setting('t.labels')::jsonb; rec_off uuid:=current_setting('t.recorded_offline')::uuid;
 rec_gee uuid:=current_setting('t.recorded_gee')::uuid; e gis.editions; cutover timestamptz; m jsonb; c jsonb; ok boolean;
 today text:=to_char((clock_timestamp() AT TIME ZONE 'UTC')::date,'YYYY-MM-DD');
BEGIN
 IF labels#>>'{legacy-v1,lst}'=labels#>>'{legacy-v2,lst}' OR labels#>>'{legacy-v1,ndvi}'=labels#>>'{legacy-v2,ndvi}'
   OR labels#>'{legacy-v1,identity}'=labels#>'{legacy-v2,identity}' THEN RAISE EXCEPTION 'T_LABELS_NOT_DISTINCT'; END IF;
 cutover:=gis.u054_v2_cutover();
 IF cutover>=clock_timestamp() OR EXISTS(SELECT 1 FROM gis.editions x JOIN gis.jobs j ON j.edition_id=x.id
   WHERE j.id IN (rec_off,rec_gee) AND x.created_at>=cutover) THEN RAISE EXCEPTION 'T_CUTOVER'; END IF;

 -- 1. New manifests carry the legacy-v2 labels and identity (offline-synthetic schema 3, gee_dashboard schema 9).
 FOR m IN SELECT gis.processing_manifest(jsonb_build_object('province',p,'district',null,'metric',x,'data_year',2022,'month',0,
     'mode','offline_synthetic','scenario','standard','expected_revision',1)) FROM unnest(ARRAY['ndvi','lst']) x LOOP
  IF m->>'cloud_mask' IS DISTINCT FROM labels->'legacy-v2'->>(m->>'metric')
    OR m->'legacy_pipeline_sha256' IS DISTINCT FROM labels#>'{legacy-v2,identity}' THEN RAISE EXCEPTION 'T_OFFLINE_NOT_V2 %',m; END IF;
 END LOOP;
 FOR m IN SELECT gis.processing_manifest(jsonb_build_object('province',p,'district',null,'metric',x,'data_year',2022,'month',3,
     'mode','gee_dashboard','scenario','standard','expected_revision',1,'requested_on',today)) FROM unnest(ARRAY['ndvi','lst']) x LOOP
  IF m->>'cloud_mask' IS DISTINCT FROM labels->'legacy-v2'->>(m->>'metric') OR m ? 'legacy_pipeline_sha256' OR m->'schema_version'<>'9'::jsonb THEN
    RAISE EXCEPTION 'T_GEE_NOT_V2 %',m; END IF;
 END LOOP;
 c:=gis.processing_command(a,'eeeeeeee-0541-4000-8000-000000000001','create',jsonb_build_object('province',p,'district',null,'metric','ndvi',
   'data_year',2022,'month',0,'mode','offline_synthetic','scenario','standard','expected_revision',1));
 IF c->'status'<>'202'::jsonb OR c->'body'->'metadata'->>'cloud_mask' IS DISTINCT FROM labels#>>'{legacy-v2,ndvi}'
   OR c->'body'->'metadata'->'legacy_pipeline_sha256' IS DISTINCT FROM labels#>'{legacy-v2,identity}' THEN RAISE EXCEPTION 'T_NEW_OFFLINE %',c; END IF;
 c:=gis.processing_command(a,'eeeeeeee-0541-4000-8000-000000000002','create',jsonb_build_object('province',p,'district',null,'metric','lst',
   'data_year',2022,'month',5,'mode','gee_dashboard','scenario','standard','expected_revision',1));
 IF c->'status'<>'202'::jsonb OR c->'body'->'metadata'->>'cloud_mask' IS DISTINCT FROM labels#>>'{legacy-v2,lst}' THEN RAISE EXCEPTION 'T_NEW_GEE %',c; END IF;
 -- The scope of the recorded gee job, requested again today: a new v2 job, never the recorded v1 one.
 c:=gis.processing_command(a,'eeeeeeee-0541-4000-8000-000000000003','create',jsonb_build_object('province',p,'district',null,'metric','lst',
   'data_year',2023,'month',4,'mode','gee_dashboard','scenario','standard','expected_revision',1));
 IF c->'status'<>'202'::jsonb OR (c->'body'->>'id')::uuid=rec_gee OR c->'body'->'metadata'->>'cloud_mask' IS DISTINCT FROM labels#>>'{legacy-v2,lst}' THEN
   RAISE EXCEPTION 'T_SAME_SCOPE_REUSED_V1 %',c; END IF;

 -- 2. A new v1-labelled manifest is refused, for both schemas; a client-side relabel cannot sneak one in.
 FOR m IN SELECT gis.u054_relabel(x,'legacy-v1') FROM unnest(ARRAY[
     gis.processing_manifest(jsonb_build_object('province',p,'district',null,'metric','lst','data_year',2021,'month',0,
       'mode','offline_synthetic','scenario','standard','expected_revision',1)),
     gis.processing_manifest(jsonb_build_object('province',p,'district',null,'metric','ndvi','data_year',2021,'month',3,
       'mode','gee_dashboard','scenario','standard','expected_revision',1,'requested_on',today))]) x LOOP
  IF m->>'cloud_mask' IS DISTINCT FROM labels->'legacy-v1'->>(m->>'metric') THEN RAISE EXCEPTION 'T_RELABEL %',m; END IF;
  ok:=false;
  BEGIN PERFORM gis.manifest_hash(m); EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_PROCESSING_METHOD_V1_REJECT_ONLY'; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_NEW_V1_ACCEPTED %',m->>'schema_version'; END IF;
 END LOOP;

 -- 3. Recorded v1 manifests still hash to their recorded input_hash.
 FOR e IN SELECT x.* FROM gis.editions x JOIN gis.jobs j ON j.edition_id=x.id WHERE j.id IN (rec_off,rec_gee) LOOP
  IF e.manifest->>'cloud_mask' IS DISTINCT FROM labels->'legacy-v1'->>(e.manifest->>'metric') OR gis.manifest_hash(e.manifest)<>e.input_hash THEN
    RAISE EXCEPTION 'T_RECORDED_HASH %',e.id; END IF;
 END LOOP;
 IF (SELECT count(*) FROM gis.editions x JOIN gis.jobs j ON j.edition_id=x.id WHERE j.id IN (rec_off,rec_gee))<>2 THEN RAISE EXCEPTION 'T_RECORDED_MISSING'; END IF;
END $t$;
SET CONSTRAINTS ALL IMMEDIATE;
SET CONSTRAINTS ALL DEFERRED;

-- 4. Workers still claim (and, for gee_dashboard, complete) the recorded v1 jobs next to the new v2 ones;
--    the deferred catalog check (054 body) runs on every job, attempt and result row written here.
DO $t2$ DECLARE w uuid:=current_setting('t.worker')::uuid; p text:=current_setting('t.province');
 labels jsonb:=current_setting('t.labels')::jsonb; rec_off uuid:=current_setting('t.recorded_offline')::uuid;
 rec_gee uuid:=current_setting('t.recorded_gee')::uuid; job jsonb; rep jsonb; r jsonb; i integer; seen uuid[]:='{}'; method text;
BEGIN
 FOR i IN 1..4 LOOP
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'gee_dashboard')->'job';
  EXIT WHEN job IS NULL OR job='null'::jsonb;
  method:=CASE WHEN (job->>'id')::uuid=rec_gee THEN 'legacy-v1' ELSE 'legacy-v2' END;
  IF job->'manifest'->>'metric'<>'lst' OR job->'manifest'->>'cloud_mask' IS DISTINCT FROM labels->method->>'lst' THEN
    RAISE EXCEPTION 'T_CLAIMED_LABEL % %',method,job->'manifest'; END IF;
  rep:=jsonb_build_object('schema_version',1,'provider_build','gee-dashboard-v1','mode','gee_dashboard','synthetic',false,
    'processing_id',job->>'processing_id','input_hash',job->>'input_hash','input_revision',job->'input_revision','valid',true,'error_code',null,
    'statistics',jsonb_build_object('valid_pixels',null,'mean',31.27,'min',null,'max',null),'metadata',job->'manifest',
    'observation',jsonb_build_object('from_cache',false,'cached_at',null,'image_count',3,'data_quality',null),
    'cache',jsonb_build_object('table','province_lst_monthly','province',p,'district',null,'year',(job->'manifest'->>'data_year')::integer,
      'month',(job->'manifest'->>'month')::integer,'written',true));
  r:=gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'gee_dashboard');
  IF r->>'state'<>'succeeded' THEN RAISE EXCEPTION 'T_COMPLETE % %',method,r; END IF;
  seen:=seen||(job->>'id')::uuid;
 END LOOP;
 IF cardinality(seen)<>3 OR NOT rec_gee=ANY(seen) THEN RAISE EXCEPTION 'T_GEE_CLAIMS %',seen; END IF;
 -- The claim refuses while any job is running (one running job at a time, 048 claim), and the recorded
 -- offline job was queued first (available_at), so exactly it is claimed; it is left running.
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'gee_offline')->'job';
 IF job IS NULL OR job='null'::jsonb OR (job->>'id')::uuid<>rec_off
   OR job->'manifest'->'legacy_pipeline_sha256' IS DISTINCT FROM labels#>'{legacy-v1,identity}'
   OR job->'manifest'->>'cloud_mask' IS DISTINCT FROM labels#>>'{legacy-v1,ndvi}' THEN RAISE EXCEPTION 'T_OFFLINE_CLAIM %',job->>'id'; END IF;
 IF gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'gee_offline')->'job'<>'null'::jsonb THEN RAISE EXCEPTION 'T_SECOND_RUNNING_JOB'; END IF;
 IF NOT EXISTS(SELECT 1 FROM gis.jobs j JOIN gis.editions x ON x.id=j.edition_id WHERE j.state='queued' AND j.id<>rec_off
   AND x.manifest->'legacy_pipeline_sha256'=labels#>'{legacy-v2,identity}' AND x.manifest->>'mode'='offline_synthetic') THEN RAISE EXCEPTION 'T_NEW_OFFLINE_NOT_QUEUED'; END IF;
END $t2$;
SET CONSTRAINTS ALL IMMEDIATE;
DO $t3$ BEGIN
 IF (SELECT max(version) FROM gis.schema_migrations)<>54 THEN RAISE EXCEPTION 'T_LEDGER'; END IF;
 RAISE NOTICE 'LIFECYCLE_054_PASS';
END $t3$;
RESET ROLE;

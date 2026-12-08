-- 057 LDD outside-area review threshold computed across a set of uploads for the same dataset.
-- Uploads of one province/year may arrive split by district/tambon with an optional set_part tag.
-- Each part is validated individually without the per-file BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED check,
-- while still recording statistics.total_area_m2 and audit.boundary.outside_area_m2.
-- Thresholds live in gis.ldd_outside_policy() and are passed into validation jobs, prepare packets and set checks.
-- gis.ldd_set_outside picks the latest good upload per set_part by upload time (gis.ldd_uploads.created_at),
-- ignores withdrawn editions/parts, blocks on failed parts without a good/pending edition (any rejection code),
-- lists failed_files/part_status/withdrawn_parts, and gates preparation/publication via gis.publication_validation.
-- gis.ldd_prepare_worker snapshots set state on claim and fails prepare with GIS_SET_CHANGED_DURING_PREPARE
-- (jobs.error_code='transient' so retry works) if another set edition changes while preparing.
-- The attested operator supplies BEGIN/runtime proof and the INSERT-only ledger entry.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=56 AND sha256='51b05b3c6d4d941d36d501accec8658d0e408c7b3bcf1b40928777d4ef5e592e')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=57)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_056_REQUIRED';END IF;
END $guard$;
GRANT CREATE ON SCHEMA public TO gis_owner;
SET LOCAL ROLE gis_owner;
SELECT gis.assert_environment();

ALTER TABLE gis.upload_declarations ADD COLUMN set_part text CHECK(set_part IS NULL OR set_part ~ '^[A-Za-z0-9._-]{1,64}$');

CREATE FUNCTION gis.upload_declare_ldd(p_edition uuid,p_source jsonb,p_set_part text,p_actor uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE source_value text; old gis.upload_declarations%ROWTYPE; d gis.datasets%ROWTYPE;
BEGIN
 IF jsonb_typeof(p_source) IS DISTINCT FROM 'string' OR length(btrim(p_source#>>'{}')) NOT BETWEEN 1 AND 255
 OR (p_source#>>'{}') ~ '[[:cntrl:]]' THEN RAISE EXCEPTION 'GIS_UPLOAD_SOURCE_REQUIRED'; END IF;
 source_value:=btrim(p_source#>>'{}');
 IF p_set_part IS NOT NULL AND p_set_part !~ '^[A-Za-z0-9._-]{1,64}$' THEN RAISE EXCEPTION 'GIS_INVALID_PAYLOAD'; END IF;
 SELECT ds.* INTO d FROM gis.editions e JOIN gis.datasets ds ON ds.id=e.dataset_id WHERE e.id=p_edition;
 IF NOT FOUND OR d.kind<>'ldd_shapefile' THEN RAISE EXCEPTION 'GIS_LDD_DATASET_REQUIRED'; END IF;
 SELECT * INTO old FROM gis.upload_declarations WHERE edition_id=p_edition;
 IF FOUND THEN
  IF old.source_label IS DISTINCT FROM source_value OR old.set_part IS DISTINCT FROM p_set_part THEN
   RAISE EXCEPTION 'GIS_UPLOAD_DECLARATION_CONFLICT'; END IF;
 ELSE
  INSERT INTO gis.upload_declarations(edition_id,source_label,acquisition_date,set_part,declared_by)
   VALUES(p_edition,source_value,NULL,p_set_part,p_actor);
 END IF;
END $f$;

CREATE OR REPLACE FUNCTION gis.ldd_command(p_actor uuid,p_request_id uuid,p_operation text,p_payload jsonb,p_backend_sandbox boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE value jsonb; edition uuid; part_value text;
BEGIN
 IF p_operation IS DISTINCT FROM 'upload' THEN RETURN gis.u049_previous_ldd_command(p_actor,p_request_id,p_operation,p_payload,p_backend_sandbox); END IF;
 IF jsonb_typeof(p_payload)='object' AND p_payload ? 'set_part' AND p_payload->'set_part'<>'null'::jsonb THEN
  IF jsonb_typeof(p_payload->'set_part') IS DISTINCT FROM 'string' OR (p_payload->>'set_part') !~ '^[A-Za-z0-9._-]{1,64}$' THEN
   PERFORM gis.authorize(p_actor,false);
   RAISE EXCEPTION 'GIS_INVALID_PAYLOAD';
  END IF;
  part_value:=p_payload->>'set_part';
 END IF;
 value:=gis.u049_previous_ldd_command(p_actor,p_request_id,p_operation,CASE WHEN jsonb_typeof(p_payload)='object' THEN p_payload-'source_label'-'set_part' ELSE p_payload END,p_backend_sandbox);
 edition:=(value->'body'->>'edition_id')::uuid;
 PERFORM gis.upload_declare_ldd(edition,p_payload->'source_label',part_value,p_actor);
 RETURN jsonb_set(value,'{body}',(value->'body')||gis.upload_declaration_row(edition)
  ||jsonb_build_object('set_part',(SELECT set_part FROM gis.upload_declarations WHERE edition_id=edition)));
END $f$;

CREATE FUNCTION gis.ldd_outside_policy() RETURNS jsonb
LANGUAGE sql IMMUTABLE SECURITY DEFINER SET search_path=pg_catalog AS $f$
 SELECT jsonb_build_object('share_max',0.01,'min_m2',10000)
$f$;

ALTER FUNCTION gis.queue_protocol_kind(text,jsonb,text) RENAME TO u057_previous_queue_protocol_kind;
CREATE FUNCTION gis.queue_protocol_kind(p_action text,p_payload jsonb,p_protocol text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE result jsonb;
BEGIN
 result:=gis.u057_previous_queue_protocol_kind(p_action,p_payload,p_protocol);
 IF p_protocol='ldd' AND p_action='claim' AND jsonb_typeof(result->'job')='object' THEN
  result:=jsonb_set(result,'{job}',(result->'job')||jsonb_build_object('set_part',
   (SELECT set_part FROM gis.upload_declarations WHERE edition_id=(result->'job'->>'edition_id')::uuid),
   'outside_policy',gis.ldd_outside_policy()));
 END IF;
 RETURN result;
END $f$;

-- Preparation re-runs the native assessment from this packet, so carry outside_policy always and set_part for set parts.
ALTER FUNCTION gis.ldd_prepare_packet(uuid) RENAME TO u057_previous_ldd_prepare_packet;
CREATE FUNCTION gis.ldd_prepare_packet(p_job uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE packet jsonb; part_value text;
BEGIN
 packet:=gis.u057_previous_ldd_prepare_packet(p_job);
 SELECT d.set_part INTO part_value FROM gis.upload_declarations d WHERE d.edition_id=(packet->>'edition_id')::uuid;
 packet:=jsonb_set(packet,'{validation}',(packet->'validation')||jsonb_build_object('outside_policy',gis.ldd_outside_policy())
  ||CASE WHEN part_value IS NOT NULL THEN jsonb_build_object('set_part',part_value) ELSE '{}'::jsonb END);
 RETURN packet;
END $f$;

CREATE FUNCTION gis.ldd_set_outside(p_dataset uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE policy jsonb; share_max_val numeric; min_m2_val numeric;
 parts_count integer:=0; parts_list jsonb:='[]'::jsonb;
 total_m2 numeric:=0; outside_m2 numeric:=0; share_val numeric:=NULL;
 area_unknown boolean:=false; has_pending boolean:=false; has_failed boolean:=false;
 part_status_list jsonb:='[]'::jsonb; failed_files_list jsonb:='[]'::jsonb; withdrawn_parts_list jsonb:='[]'::jsonb;
 reasons text[]:=ARRAY[]::text[];
BEGIN
 PERFORM gis.assert_environment();
 policy:=gis.ldd_outside_policy();
 share_max_val:=(policy->>'share_max')::numeric;
 min_m2_val:=(policy->>'min_m2')::numeric;

 WITH set_editions AS (
  SELECT e.id,e.state,e.validated_result_id,
   COALESCE(u.created_at,e.created_at) AS uploaded_at,d.set_part,
   lj.job_id,lj.job_state,lj.job_error_code,lj.report_error_code
  FROM gis.editions e
  JOIN gis.upload_declarations d ON d.edition_id=e.id
  LEFT JOIN gis.ldd_uploads u ON u.edition_id=e.id
  LEFT JOIN LATERAL (
   SELECT j.id AS job_id,j.state AS job_state,j.error_code AS job_error_code,
    (SELECT a.validation_report->>'error_code' FROM gis.attempts a
     WHERE a.job_id=j.id ORDER BY a.attempt_no DESC,a.id DESC LIMIT 1) AS report_error_code
   FROM gis.jobs j
   WHERE j.edition_id=e.id AND j.kind='validate_ldd_edition'
   ORDER BY j.created_at DESC,j.id DESC LIMIT 1
  ) lj ON true
  WHERE e.dataset_id=p_dataset AND d.set_part IS NOT NULL
 ),
 chosen AS (
  SELECT DISTINCT ON (s.set_part)
   s.set_part,s.id AS edition_id,s.uploaded_at,
   CASE WHEN jsonb_typeof(r.report->'statistics'->'total_area_m2')='number'
    THEN (r.report->'statistics'->>'total_area_m2')::numeric ELSE 0 END AS part_total_m2,
   CASE WHEN jsonb_typeof(r.report->'audit'->'boundary'->'outside_area_m2')='number'
    THEN (r.report->'audit'->'boundary'->>'outside_area_m2')::numeric ELSE NULL END AS part_outside_m2
  FROM set_editions s
  JOIN gis.results r ON r.id=s.validated_result_id AND r.edition_id=s.id
  WHERE s.state='validated' AND s.validated_result_id IS NOT NULL
  ORDER BY s.set_part,s.uploaded_at DESC,s.id DESC
 ),
 failed_editions AS (
  SELECT s.* FROM set_editions s WHERE s.state='draft' AND s.job_state='failed'
 ),
 in_progress_editions AS (
  SELECT s.* FROM set_editions s
  WHERE s.state='validating' OR (s.state='draft' AND (s.job_state IS NULL OR s.job_state IN ('queued','running')))
 ),
 parts_distinct AS (
  SELECT DISTINCT s.set_part FROM set_editions s
 ),
 part_summary AS (
  SELECT p.set_part,
   CASE WHEN c.edition_id IS NOT NULL THEN 'counted'
        WHEN ip.id IS NOT NULL THEN 'pending'
        WHEN fe.id IS NOT NULL THEN 'failed'
        ELSE 'withdrawn' END AS status,
   CASE WHEN c.edition_id IS NOT NULL THEN c.edition_id
        WHEN ip.id IS NOT NULL THEN ip.id
        WHEN fe.id IS NOT NULL THEN fe.id
        ELSE NULL END AS edition_id,
   CASE WHEN c.edition_id IS NOT NULL THEN c.uploaded_at
        WHEN ip.id IS NOT NULL THEN ip.uploaded_at
        WHEN fe.id IS NOT NULL THEN fe.uploaded_at
        ELSE NULL END AS uploaded_at
  FROM parts_distinct p
  LEFT JOIN chosen c ON c.set_part=p.set_part
  LEFT JOIN LATERAL (
   SELECT i.id,i.uploaded_at FROM in_progress_editions i WHERE i.set_part=p.set_part ORDER BY i.uploaded_at DESC,i.id DESC LIMIT 1
  ) ip ON true
  LEFT JOIN LATERAL (
   SELECT f.id,f.uploaded_at FROM failed_editions f WHERE f.set_part=p.set_part ORDER BY f.uploaded_at DESC,f.id DESC LIMIT 1
  ) fe ON true
 )
 SELECT
  (SELECT count(*)::integer FROM chosen),
  COALESCE((SELECT jsonb_agg(c.set_part ORDER BY c.set_part) FROM chosen c),'[]'::jsonb),
  COALESCE((SELECT sum(c.part_total_m2) FROM chosen c),0),
  COALESCE((SELECT sum(COALESCE(c.part_outside_m2,0)) FROM chosen c),0),
  COALESCE((SELECT bool_or(c.part_outside_m2 IS NULL) FROM chosen c),false),
  EXISTS(
   SELECT 1 FROM in_progress_editions ip
   LEFT JOIN chosen c2 ON c2.set_part=ip.set_part
   WHERE c2.edition_id IS NULL OR (ip.uploaded_at,ip.id)>(c2.uploaded_at,c2.edition_id)
  ),
  EXISTS(SELECT 1 FROM part_summary ps WHERE ps.status='failed'),
  COALESCE((SELECT jsonb_agg(jsonb_build_object(
   'set_part',ps.set_part,'status',ps.status,'edition_id',ps.edition_id,'uploaded_at',ps.uploaded_at
  ) ORDER BY ps.set_part) FROM part_summary ps),'[]'::jsonb),
  COALESCE((SELECT jsonb_agg(jsonb_build_object(
   'set_part',fe.set_part,'edition_id',fe.id,'uploaded_at',fe.uploaded_at,
   'job_id',fe.job_id,'job_error_code',fe.job_error_code,'report_error_code',fe.report_error_code,
   'blocking',c3.edition_id IS NULL
  ) ORDER BY fe.set_part,fe.uploaded_at DESC,fe.id DESC)
   FROM failed_editions fe LEFT JOIN chosen c3 ON c3.set_part=fe.set_part),'[]'::jsonb),
  COALESCE((SELECT jsonb_agg(ps.set_part ORDER BY ps.set_part) FROM part_summary ps WHERE ps.status='withdrawn'),'[]'::jsonb)
 INTO parts_count,parts_list,total_m2,outside_m2,area_unknown,has_pending,has_failed,
  part_status_list,failed_files_list,withdrawn_parts_list;

 IF total_m2>0 THEN share_val:=outside_m2/total_m2; END IF;
 IF total_m2>0 AND outside_m2>total_m2*share_max_val AND outside_m2>min_m2_val THEN
  reasons:=array_append(reasons,'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED');
 END IF;
 IF area_unknown THEN reasons:=array_append(reasons,'SET_AREA_UNKNOWN'); END IF;
 IF has_pending THEN reasons:=array_append(reasons,'SET_PART_PENDING'); END IF;
 IF has_failed THEN reasons:=array_append(reasons,'SET_PART_FAILED'); END IF;
 RETURN jsonb_build_object(
  'parts',parts_count,
  'set_parts',parts_list,
  'total_area_m2',total_m2,
  'outside_area_m2',outside_m2,
  'share',share_val,
  'share_max',policy->'share_max',
  'min_m2',policy->'min_m2',
  'flagged',cardinality(reasons)>0,
  'reasons',to_jsonb(reasons),
  'part_status',part_status_list,
  'failed_files',failed_files_list,
  'withdrawn_parts',withdrawn_parts_list);
END $f$;

CREATE FUNCTION public.gis_ldd_set_status(p_actor uuid,p_dataset uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE d gis.datasets%ROWTYPE;
BEGIN
 PERFORM gis.authorize(p_actor,false);
 SELECT * INTO d FROM gis.datasets WHERE id=p_dataset;
 IF NOT FOUND THEN RAISE EXCEPTION 'GIS_NOT_FOUND'; END IF;
 IF d.kind<>'ldd_shapefile' OR d.purpose<>'landuse' OR d.month<>0 THEN RAISE EXCEPTION 'GIS_LDD_DATASET_REQUIRED'; END IF;
 RETURN gis.ldd_set_outside(d.id);
END $f$;

ALTER FUNCTION gis.publication_validation(uuid) RENAME TO u057_previous_publication_validation;
CREATE FUNCTION gis.publication_validation(p_edition uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE ds uuid;
BEGIN
 PERFORM gis.assert_environment();
 SELECT e.dataset_id INTO ds FROM gis.editions e
  JOIN gis.upload_declarations d ON d.edition_id=e.id
  WHERE e.id=p_edition AND d.set_part IS NOT NULL;
 IF FOUND AND (gis.ldd_set_outside(ds)->>'flagged')::boolean IS TRUE THEN
  RETURN NULL;
 END IF;
 RETURN gis.u057_previous_publication_validation(p_edition);
END $f$;

CREATE TABLE gis.ldd_prepare_set_snapshots(
 job_id uuid NOT NULL REFERENCES gis.jobs(id),
 attempt_no integer NOT NULL,
 fingerprint text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(job_id,attempt_no));
ALTER TABLE gis.ldd_prepare_set_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE gis.ldd_prepare_set_snapshots FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_access ON gis.ldd_prepare_set_snapshots TO gis_owner USING(true) WITH CHECK(true);
REVOKE ALL ON gis.ldd_prepare_set_snapshots FROM PUBLIC,anon,authenticated,service_role,gis_worker,gis_native_worker,gis_gee_mock_worker,gis_gee_live_worker,gis_gee_safety_worker,gis_gee_transport_recorder,gis_gee_https_worker,gis_gee_https_recorder;

CREATE FUNCTION gis.ldd_set_fingerprint(p_dataset uuid) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
 SELECT md5(COALESCE(string_agg(
  concat_ws(':',e.id::text,e.state,e.input_revision::text,e.input_hash),'|' ORDER BY e.id
 ),''))
 FROM gis.editions e
 JOIN gis.upload_declarations d ON d.edition_id=e.id
 WHERE e.dataset_id=p_dataset AND d.set_part IS NOT NULL AND e.state<>'withdrawn'
$f$;

ALTER FUNCTION gis.ldd_prepare_worker(text,jsonb) RENAME TO u057_previous_ldd_prepare_worker;
CREATE FUNCTION gis.ldd_prepare_worker(p_action text,p_payload jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE subject uuid; result jsonb; j gis.jobs%ROWTYPE; e gis.editions%ROWTYPE;
 now_value timestamptz; part_value text; snap_fp text; curr_fp text; packet jsonb; fail_report jsonb;
BEGIN
 subject:=gis.native_subject();
 IF p_payload ? 'worker_id' AND p_payload->>'worker_id' IS DISTINCT FROM subject::text THEN
  RAISE EXCEPTION 'GIS_WORKER_IDENTITY_MISMATCH' USING ERRCODE='42501';
 END IF;
 IF p_action='claim' THEN
  result:=gis.u057_previous_ldd_prepare_worker(p_action,p_payload);
  IF jsonb_typeof(result->'job')='object' THEN
   SELECT * INTO j FROM gis.jobs WHERE id=(result->'job'->>'id')::uuid;
   SELECT * INTO e FROM gis.editions WHERE id=j.edition_id;
   SELECT d.set_part INTO part_value FROM gis.upload_declarations d WHERE d.edition_id=e.id;
   IF part_value IS NOT NULL THEN
    INSERT INTO gis.ldd_prepare_set_snapshots(job_id,attempt_no,fingerprint)
     VALUES(j.id,j.attempt_count,gis.ldd_set_fingerprint(e.dataset_id)) ON CONFLICT DO NOTHING;
   END IF;
  END IF;
  RETURN result;
 ELSIF p_action IN ('heartbeat','complete','fail') THEN
  PERFORM gis.keys(p_payload,CASE p_action WHEN 'heartbeat' THEN ARRAY['job_id','lease_token','progress']
    WHEN 'complete' THEN ARRAY['job_id','lease_token','report'] ELSE ARRAY['job_id','lease_token','report','error_code'] END);
  SELECT * INTO j FROM gis.jobs WHERE id=(p_payload->>'job_id')::uuid;
  IF FOUND THEN
   SELECT * INTO e FROM gis.editions WHERE id=j.edition_id FOR UPDATE;
   SELECT * INTO j FROM gis.jobs WHERE id=j.id FOR UPDATE;
   now_value:=clock_timestamp();
   IF j.kind='prepare_ldd_edition' AND j.state='running' AND j.worker_id IS NOT DISTINCT FROM subject
     AND j.lease_token IS NOT DISTINCT FROM (p_payload->>'lease_token')::uuid AND j.lease_until>now_value
     AND e.state='validated' AND e.input_revision=j.input_revision AND e.input_hash=j.input_hash THEN
    SELECT d.set_part INTO part_value FROM gis.upload_declarations d WHERE d.edition_id=e.id;
    IF part_value IS NOT NULL THEN
     SELECT s.fingerprint INTO snap_fp FROM gis.ldd_prepare_set_snapshots s WHERE s.job_id=j.id AND s.attempt_no=j.attempt_count;
     IF FOUND THEN
      curr_fp:=gis.ldd_set_fingerprint(e.dataset_id);
      IF curr_fp IS DISTINCT FROM snap_fp THEN
       packet:=gis.ldd_prepare_packet(j.id);
       fail_report:=jsonb_build_object(
        'schema_version',1,'method_version',packet->'method_version','valid',false,
        'error_code','GIS_SET_CHANGED_DURING_PREPARE','dataset_id',packet->'dataset_id',
        'edition_id',packet->'edition_id','job_id',packet->'job_id',
        'validation_result_id',packet->'validation_result_id',
        'source_sha256',packet#>'{validation,manifest,sha256}',
        'input_hash',packet#>'{validation,input_hash}',
        'input_revision',packet#>'{validation,input_revision}',
        'artifacts','{}'::jsonb);
       UPDATE gis.attempts SET state='failed',error_code='invalid_data',finished_at=now_value,validation_report=fail_report
        WHERE job_id=j.id AND attempt_no=j.attempt_count;
       UPDATE gis.jobs SET state='failed',progress=0,error_code='transient',worker_id=NULL,lease_token=NULL,lease_until=NULL,
        available_at=now_value+interval '5 seconds',finished_at=now_value WHERE id=j.id;
       INSERT INTO gis.audit(operation,dataset_id,edition_id,job_id,detail)
        VALUES('prepare.set_changed',e.dataset_id,e.id,j.id,
         jsonb_build_object('attempt',j.attempt_count,'snapshot_fingerprint',snap_fp,'current_fingerprint',curr_fp));
       RETURN jsonb_build_object('state','failed','error_code','GIS_SET_CHANGED_DURING_PREPARE');
      END IF;
     END IF;
    END IF;
   END IF;
  END IF;
 END IF;
 RETURN gis.u057_previous_ldd_prepare_worker(p_action,p_payload);
END $f$;

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE (n.nspname='gis' AND p.proname IN ('upload_declare_ldd','ldd_command','queue_protocol_kind',
   'u057_previous_queue_protocol_kind','ldd_outside_policy','ldd_set_outside','ldd_set_fingerprint',
   'publication_validation','u057_previous_publication_validation','ldd_prepare_packet','u057_previous_ldd_prepare_packet',
   'ldd_prepare_worker','u057_previous_ldd_prepare_worker'))
  OR (n.nspname='public' AND p.proname='gis_ldd_set_status') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,anon,authenticated,service_role,gis_worker,gis_native_worker,gis_gee_mock_worker,gis_gee_live_worker,gis_gee_safety_worker,gis_gee_transport_recorder,gis_gee_https_worker,gis_gee_https_recorder',f.sig);
 END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION public.gis_ldd_set_status(uuid,uuid) TO service_role;
RESET ROLE;
REVOKE CREATE ON SCHEMA public FROM gis_owner;
NOTIFY pgrst,'reload schema';

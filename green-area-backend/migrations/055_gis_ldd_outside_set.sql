-- 055 LDD outside-area review threshold computed across a set of uploads for the same dataset.
-- Uploads of one province/year may arrive split by district/tambon with an optional set_part tag.
-- Each part is validated individually without the per-file BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED check,
-- while still recording statistics.total_area_m2 and audit.boundary.outside_area_m2.
-- gis.ldd_set_outside aggregates the latest validated edition per set_part and gates preparation and
-- publication through gis.publication_validation. Single-file uploads without set_part behave as before.
-- The attested operator supplies BEGIN/runtime proof and the INSERT-only ledger entry.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=54 AND sha256='288a38b77419fd363149cbfdbadca42acc9ba9912ef428d772aa017e15723862')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=55)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_054_REQUIRED';END IF;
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

ALTER FUNCTION gis.queue_protocol_kind(text,jsonb,text) RENAME TO u055_previous_queue_protocol_kind;
CREATE FUNCTION gis.queue_protocol_kind(p_action text,p_payload jsonb,p_protocol text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE result jsonb;
BEGIN
 result:=gis.u055_previous_queue_protocol_kind(p_action,p_payload,p_protocol);
 IF p_protocol='ldd' AND p_action='claim' AND jsonb_typeof(result->'job')='object' THEN
  result:=jsonb_set(result,'{job}',(result->'job')||jsonb_build_object('set_part',
   (SELECT set_part FROM gis.upload_declarations WHERE edition_id=(result->'job'->>'edition_id')::uuid)));
 END IF;
 RETURN result;
END $f$;

-- Preparation re-runs the native assessment from this packet, so a set part carries set_part there too;
-- a single-file packet is unchanged.
ALTER FUNCTION gis.ldd_prepare_packet(uuid) RENAME TO u055_previous_ldd_prepare_packet;
CREATE FUNCTION gis.ldd_prepare_packet(p_job uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE packet jsonb; part_value text;
BEGIN
 packet:=gis.u055_previous_ldd_prepare_packet(p_job);
 SELECT d.set_part INTO part_value FROM gis.upload_declarations d WHERE d.edition_id=(packet->>'edition_id')::uuid;
 IF part_value IS NOT NULL THEN
  packet:=jsonb_set(packet,'{validation}',(packet->'validation')||jsonb_build_object('set_part',part_value));
 END IF;
 RETURN packet;
END $f$;

CREATE FUNCTION gis.ldd_set_outside(p_dataset uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE parts_count integer:=0; parts_list jsonb:='[]'::jsonb;
 total_m2 numeric:=0; outside_m2 numeric:=0; share_val numeric:=NULL;
 area_unknown boolean:=false; has_pending boolean:=false;
 reasons text[]:=ARRAY[]::text[];
BEGIN
 PERFORM gis.assert_environment();
 WITH set_editions AS (
  SELECT e.id,e.state,e.validated_result_id,e.created_at,d.set_part
  FROM gis.editions e
  JOIN gis.upload_declarations d ON d.edition_id=e.id
  WHERE e.dataset_id=p_dataset AND d.set_part IS NOT NULL
 ),
 counted AS (
  SELECT DISTINCT ON (s.set_part)
   s.set_part,s.id AS edition_id,s.created_at,
   CASE WHEN jsonb_typeof(r.report->'statistics'->'total_area_m2')='number'
    THEN (r.report->'statistics'->>'total_area_m2')::numeric ELSE 0 END AS part_total_m2,
   CASE WHEN jsonb_typeof(r.report->'audit'->'boundary'->'outside_area_m2')='number'
    THEN (r.report->'audit'->'boundary'->>'outside_area_m2')::numeric ELSE NULL END AS part_outside_m2
  FROM set_editions s
  JOIN gis.results r ON r.id=s.validated_result_id AND r.edition_id=s.id
  WHERE s.state='validated'
  ORDER BY s.set_part,s.created_at DESC,s.id DESC
 )
 SELECT count(*)::integer,
  COALESCE(jsonb_agg(c.set_part ORDER BY c.set_part),'[]'::jsonb),
  COALESCE(sum(c.part_total_m2),0),
  COALESCE(sum(COALESCE(c.part_outside_m2,0)),0),
  COALESCE(bool_or(c.part_outside_m2 IS NULL),false),
  EXISTS(
   SELECT 1 FROM set_editions s
   LEFT JOIN counted c2 ON c2.set_part=s.set_part
   LEFT JOIN LATERAL (
    SELECT a.validation_report->>'error_code' AS error_code
    FROM gis.jobs j JOIN gis.attempts a ON a.job_id=j.id
    WHERE j.edition_id=s.id AND j.kind='validate_ldd_edition'
    ORDER BY j.created_at DESC,j.id DESC,a.attempt_no DESC,a.id DESC LIMIT 1
   ) lat ON true
   WHERE s.state<>'validated'
    AND (c2.edition_id IS NULL OR (s.created_at,s.id)>(c2.created_at,c2.edition_id))
    AND lat.error_code IS DISTINCT FROM 'OUTSIDE_PROVINCE'
  )
 INTO parts_count,parts_list,total_m2,outside_m2,area_unknown,has_pending
 FROM counted c;

 IF total_m2>0 THEN share_val:=outside_m2/total_m2; END IF;
 IF total_m2>0 AND outside_m2>total_m2*0.01 AND outside_m2>10000 THEN
  reasons:=array_append(reasons,'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED');
 END IF;
 IF area_unknown THEN reasons:=array_append(reasons,'SET_AREA_UNKNOWN'); END IF;
 IF has_pending THEN reasons:=array_append(reasons,'SET_PART_PENDING'); END IF;
 RETURN jsonb_build_object(
  'parts',parts_count,
  'set_parts',parts_list,
  'total_area_m2',total_m2,
  'outside_area_m2',outside_m2,
  'share',share_val,
  'share_max',0.01,
  'min_m2',10000,
  'flagged',cardinality(reasons)>0,
  'reasons',to_jsonb(reasons));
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

ALTER FUNCTION gis.publication_validation(uuid) RENAME TO u055_previous_publication_validation;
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
 RETURN gis.u055_previous_publication_validation(p_edition);
END $f$;

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE (n.nspname='gis' AND p.proname IN ('upload_declare_ldd','ldd_command','queue_protocol_kind',
   'u055_previous_queue_protocol_kind','ldd_set_outside','publication_validation','u055_previous_publication_validation',
   'ldd_prepare_packet','u055_previous_ldd_prepare_packet'))
  OR (n.nspname='public' AND p.proname='gis_ldd_set_status') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,anon,authenticated,service_role,gis_worker,gis_native_worker,gis_gee_mock_worker,gis_gee_live_worker,gis_gee_safety_worker,gis_gee_transport_recorder,gis_gee_https_worker,gis_gee_https_recorder',f.sig);
 END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION public.gis_ldd_set_status(uuid,uuid) TO service_role;
RESET ROLE;
REVOKE CREATE ON SCHEMA public FROM gis_owner;
NOTIFY pgrst,'reload schema';

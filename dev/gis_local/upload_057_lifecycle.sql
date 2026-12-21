-- 057 rolled-back lifecycle (caller: BEGIN; migration; ledger; this; ROLLBACK).
-- Settings t.actor (officer), t.worker (another profile), t.province come from the caller.
SET LOCAL ROLE gis_owner;
DO $t$ DECLARE a uuid:=current_setting('t.actor')::uuid; w uuid:=current_setting('t.worker')::uuid; p text:=current_setting('t.province');
 ocha text:='f08e0a55b5e689a781b0917abd13d3613df1cb5a30a759a3fad6ae3bedc047ea';
 ds0 uuid; ds1 uuid; ds2 uuid; ds3 uuid; ds_geo uuid;
 ed0 uuid; ed_a uuid; ed_b1 uuid; ed_b2 uuid; ed_b3 uuid; ed_b4 uuid; ed_c uuid; ed_d uuid; ed_f1 uuid; ed_f2 uuid; ed_m1 uuid;
 sha0 text:=repeat('0',63)||'1'; sha1 text:=repeat('1',63)||'1'; sha2 text:=repeat('1',63)||'2'; sha3 text:=repeat('1',63)||'3';
 sha4 text:=repeat('1',63)||'4'; sha5 text:=repeat('1',63)||'5'; sha6 text:=repeat('1',63)||'6'; sha7 text:=repeat('1',63)||'7';
 sha8 text:=repeat('2',63)||'1'; sha9 text:=repeat('2',63)||'2'; sha10 text:=repeat('3',63)||'1'; sha11 text:=repeat('1',63)||'8';
 up jsonb; job jsonb; rep jsonb; r jsonb; st jsonb; bad jsonb; ok boolean; role_name text; nonoff uuid;
BEGIN
 -- Helper inline logic builds valid 056/050-compliant synthetic LDD reports.
 -- 1. Standalone upload without set_part behaves as before.
 ds0:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2012,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-single'),false)->'body'->>'id')::uuid;
 -- Invalid set_part values are refused with GIS_INVALID_PAYLOAD.
 FOR bad IN SELECT x FROM unnest(ARRAY['""'::jsonb,'"   "','"bad space"','"../x"','"a/b"',to_jsonb(repeat('x',65)),'123','true']) x LOOP
  ok:=false;
  BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds0,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha0,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part',bad),false);
  EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_INVALID_PAYLOAD'; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_BAD_SET_PART_ACCEPTED %',bad; END IF;
 END LOOP;

 up:=gis.ldd_command(a,'dddddddd-0550-4000-8000-000000000001','upload',jsonb_build_object('dataset_id',ds0,'expected_revision',1,'upload_id','dddddddd-0550-4000-8000-0000000000a0','sha256',sha0,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057'),false);
 IF up->'body'->'set_part' IS DISTINCT FROM 'null'::jsonb THEN RAISE EXCEPTION 'T_SINGLE_BODY %',up; END IF;
 ed0:=(up->'body'->>'edition_id')::uuid;
 -- Repeating the same file with a non-null set_part conflicts.
 ok:=false;
 BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds0,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha0,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part1'),false);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_DECLARATION_CONFLICT'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_SINGLE_TO_SET_CONFLICT'; END IF;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed0,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 IF NOT (job ? 'set_part') OR job->'set_part' IS DISTINCT FROM 'null'::jsonb
  OR job->'outside_policy' IS DISTINCT FROM gis.ldd_outside_policy() THEN RAISE EXCEPTION 'T_SINGLE_CLAIM %',job; END IF;
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha0,'observed_sha256',sha0,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2012,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":0},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 r:=gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 IF r->>'state'<>'succeeded' THEN RAISE EXCEPTION 'T_SINGLE_COMPLETE %',r; END IF;
 st:=public.gis_ldd_set_status(a,ds0);
 IF (st->>'parts')::int<>0 OR st->'set_parts'<>'[]'::jsonb OR (st->>'flagged')::boolean IS NOT false OR st->'reasons'<>'[]'::jsonb THEN RAISE EXCEPTION 'T_SINGLE_STATUS %',st; END IF;
 IF gis.publication_validation(ed0) IS NULL THEN RAISE EXCEPTION 'T_SINGLE_PUB_VAL'; END IF;

 -- 2. Set of 3 parts: combined share < 1%, immutability, declaration conflict, (b) re-upload, (c) OUTSIDE_PROVINCE.
 ds1:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2013,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-set-ok'),false)->'body'->>'id')::uuid;
 -- Part A: 1,000,000 total, 12,000 outside (1.2% alone > 1% and > 10,000 m2).
 up:=gis.ldd_command(a,'dddddddd-0550-4000-8000-000000000002','upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id','dddddddd-0550-4000-8000-0000000000a1','sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-a'),false);
 IF up->'body'->>'set_part' IS DISTINCT FROM 'part-a' THEN RAISE EXCEPTION 'T_PART_A_BODY %',up; END IF;
 ed_a:=(up->'body'->>'edition_id')::uuid;
 -- Replay with same set_part works; repeat with different or missing set_part conflicts.
 r:=gis.ldd_command(a,'dddddddd-0550-4000-8000-000000000002','upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id','dddddddd-0550-4000-8000-0000000000a1','sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-a'),false);
 IF r->'body'->>'set_part'<>'part-a' THEN RAISE EXCEPTION 'T_PART_A_REPLAY %',r; END IF;
 ok:=false;
 BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-other'),false);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_DECLARATION_CONFLICT'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_PART_CONFLICT_OTHER'; END IF;
 ok:=false;
 BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057'),false);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_DECLARATION_CONFLICT'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_PART_CONFLICT_NULL'; END IF;
 -- upload_declarations.set_part remains immutable under UPDATE/DELETE.
 ok:=false; BEGIN UPDATE gis.upload_declarations SET set_part='tamper' WHERE edition_id=ed_a;
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_IMMUTABLE'; END; IF NOT ok THEN RAISE EXCEPTION 'T_SET_PART_MUTATED'; END IF;
 ok:=false; BEGIN DELETE FROM gis.upload_declarations WHERE edition_id=ed_a;
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_HARD_DELETE_FORBIDDEN'; END; IF NOT ok THEN RAISE EXCEPTION 'T_SET_PART_DELETED'; END IF;

 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_a,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 IF job->>'set_part' IS DISTINCT FROM 'part-a'
  OR job->'outside_policy' IS DISTINCT FROM gis.ldd_outside_policy() THEN RAISE EXCEPTION 'T_CLAIM_PART_A %',job; END IF;
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha1,'observed_sha256',sha1,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2013,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":12000},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>1 OR (st->>'flagged')::boolean IS NOT true OR NOT (st->'reasons' @> '["BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED"]'::jsonb) THEN RAISE EXCEPTION 'T_PART_A_SOLO_FLAG %',st; END IF;
 IF gis.publication_validation(ed_a) IS NOT NULL THEN RAISE EXCEPTION 'T_PART_A_SOLO_PUB_SHOULD_BE_NULL'; END IF;

 -- Part B (total 1,000,000, outside 3,000) and Part C (total 1,000,000, outside 3,000) bring combined share to 18,000 / 3,000,000 = 0.6%.
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha2,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-b'),false);
 ed_b1:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_b1,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(sha2)),'{observed_sha256}',to_jsonb(sha2)),'{input_hash}',to_jsonb(job->>'input_hash'));
 rep:=jsonb_set(rep,'{audit,boundary,outside_area_m2}','3000');
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha3,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-c'),false);
 ed_c:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_c,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(sha3)),'{observed_sha256}',to_jsonb(sha3)),'{input_hash}',to_jsonb(job->>'input_hash'));
 rep:=jsonb_set(rep,'{audit,boundary,outside_area_m2}','3000');
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR st->'set_parts'<>'["part-a","part-b","part-c"]'::jsonb
  OR (st->>'total_area_m2')::numeric<>3000000 OR (st->>'outside_area_m2')::numeric<>18000
  OR (st->>'flagged')::boolean IS NOT false OR st->'reasons'<>'[]'::jsonb THEN RAISE EXCEPTION 'T_SET3_OK %',st; END IF;
 IF gis.publication_validation(ed_a) IS NULL THEN RAISE EXCEPTION 'T_SET3_PUB_VAL'; END IF;

 -- Re-upload part-b: newer draft edition flags SET_PART_PENDING, but a later failed file does not replace or block good ed_b1.
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha4,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-b'),false);
 ed_b2:=(up->'body'->>'edition_id')::uuid;
 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR (st->>'flagged')::boolean IS NOT true OR NOT (st->'reasons' @> '["SET_PART_PENDING"]'::jsonb) THEN RAISE EXCEPTION 'T_PENDING_DRAFT %',st; END IF;
 IF gis.publication_validation(ed_a) IS NOT NULL THEN RAISE EXCEPTION 'T_PENDING_BLOCKS_PUB'; END IF;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_b2,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha4,'observed_sha256',sha4,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2013,'crs','EPSG:32647','encoding','utf-8','valid',false,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","province_bounds","dataset_association"]'::jsonb,
   'errors','[{"code":"UNKNOWN_CODE_REVIEW_REQUIRED","count":1}]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,
   'error_code','UNKNOWN_CODE_REVIEW_REQUIRED','boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":1,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"review_required","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":2,"accepted_with_warnings":0,"review_required":1,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":0},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR (st->>'flagged')::boolean IS NOT false OR st->'reasons'<>'[]'::jsonb
  OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'failed_files') ff WHERE (ff->>'edition_id')::uuid=ed_b2 AND (ff->>'blocking')::boolean IS false) THEN
  RAISE EXCEPTION 'T_FAILED_AFTER_GOOD_NONBLOCKING %',st; END IF;

 -- Newer validated part-b (outside 0) supersedes ed_b1 (outside 3,000) and clears pending (total outside 15,000).
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha5,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-b'),false);
 ed_b3:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_b3,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha5,'observed_sha256',sha5,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2013,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":0},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR (st->>'outside_area_m2')::numeric<>15000 OR (st->>'flagged')::boolean IS NOT false THEN RAISE EXCEPTION 'T_SUPERSEDED %',st; END IF;

 -- (c) Uploads rejected with OUTSIDE_PROVINCE (both a new part-d and a repeat of part-b) are ignored.
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha6,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-d'),false);
 ed_d:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_d,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha6,'observed_sha256',sha6,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2013,'crs','EPSG:32647','encoding','utf-8','valid',false,
   'checks','["source_hash_match","archive_safety","components","crs","attributes","encoding","ldd_codes","dataset_association"]'::jsonb,
   'errors','[{"code":"OUTSIDE_PROVINCE","count":1}]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,
   'error_code','OUTSIDE_PROVINCE','boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":1,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"rejected","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":2,"accepted_with_warnings":0,"review_required":0,"rejected":1},"boundary":{"minor":0,"review":0,"fatal":1,"outside_area_m2":1000000},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha11,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-b'),false);
 ed_b4:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_b4,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(sha11)),'{observed_sha256}',to_jsonb(sha11)),'{input_hash}',to_jsonb(job->>'input_hash'));
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR st->'set_parts'<>'["part-a","part-b","part-c"]'::jsonb
  OR (st->>'flagged')::boolean IS NOT true OR NOT (st->'reasons' @> '["SET_PART_FAILED"]'::jsonb)
  OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'failed_files') ff WHERE (ff->>'edition_id')::uuid=ed_d AND (ff->>'blocking')::boolean IS true AND ff->>'report_error_code'='OUTSIDE_PROVINCE')
  OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'failed_files') ff WHERE (ff->>'edition_id')::uuid=ed_b4 AND (ff->>'blocking')::boolean IS false) THEN
  RAISE EXCEPTION 'T_OUTSIDE_PROVINCE_BLOCKS_NEW_PART %',st; END IF;
 IF gis.publication_validation(ed_a) IS NOT NULL THEN RAISE EXCEPTION 'T_FAILED_PART_MUST_BLOCK_PUB'; END IF;
 -- Withdraw the failed part-d edition -> part-d becomes withdrawn and unblocks the set.
 UPDATE gis.editions SET state='withdrawn' WHERE id=ed_d;
 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR (st->>'flagged')::boolean IS NOT false OR NOT (st->'withdrawn_parts' @> '["part-d"]'::jsonb) THEN
  RAISE EXCEPTION 'T_WITHDRAW_UNBLOCKS_SET %',st; END IF;
 IF gis.publication_validation(ed_a) IS NULL OR gis.publication_validation(ed_b3) IS NULL THEN RAISE EXCEPTION 'T_WITHDRAW_PUB_FAILED'; END IF;
 -- A counted part of an unflagged set can be prepared, and its prepare packet carries set_part and outside_policy.
 -- The prepare job is rolled back in a subtransaction: the deferred catalog trigger would otherwise see the
 -- edition's earlier validating->validated change from this same transaction.
 BEGIN
  PERFORM gis.ldd_prepare_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_a,'expected_dataset_revision',(SELECT revision FROM gis.datasets WHERE id=ds1),'expected_input_revision',1,'input_hash',(SELECT input_hash FROM gis.editions WHERE id=ed_a),'province',p,'data_year',2013));
  r:=gis.ldd_prepare_packet((SELECT q.job_id FROM gis.ldd_prepare_requests q WHERE q.edition_id=ed_a ORDER BY q.job_id LIMIT 1));
  RAISE EXCEPTION 'T_PREPARE_ROLLBACK';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'T_PREPARE_ROLLBACK' THEN RAISE; END IF;
 END;
 IF r->'validation'->>'set_part' IS DISTINCT FROM 'part-a'
  OR r->'validation'->'outside_policy' IS DISTINCT FROM gis.ldd_outside_policy() THEN RAISE EXCEPTION 'T_PREPARE_PACKET_SET_PART %',r; END IF;

 -- 3. Set whose combined share > 1% is flagged and blocks publication_validation and prepare.
 ds2:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2014,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-set-flag'),false)->'body'->>'id')::uuid;
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds2,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha8,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','p1'),false);
 ed_f1:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_f1,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha8,'observed_sha256',sha8,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2014,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":15000},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds2,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha9,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','p2'),false);
 ed_f2:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_f2,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(sha9)),'{observed_sha256}',to_jsonb(sha9)),'{input_hash}',to_jsonb(job->>'input_hash'));
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 st:=gis.ldd_set_outside(ds2);
 IF (st->>'parts')::int<>2 OR (st->>'outside_area_m2')::numeric<>30000 OR (st->>'flagged')::boolean IS NOT true
  OR st->'reasons'<>'["BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED"]'::jsonb THEN RAISE EXCEPTION 'T_SET_FLAGGED %',st; END IF;
 IF gis.publication_validation(ed_f1) IS NOT NULL THEN RAISE EXCEPTION 'T_SET_FLAGGED_PUB_NOT_NULL'; END IF;
 ok:=false;
 BEGIN PERFORM gis.ldd_prepare_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_f1,'expected_dataset_revision',1,'expected_input_revision',1,'input_hash',(SELECT input_hash FROM gis.editions WHERE id=ed_f1),'province',p,'data_year',2014));
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_PREPARE_VALIDATION_REQUIRED'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_SET_FLAGGED_PREPARE_ACCEPTED'; END IF;

 -- 4. Missing audit on a counted part flags SET_AREA_UNKNOWN and blocks publication_validation.
 ds3:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2015,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-no-audit'),false)->'body'->>'id')::uuid;
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds3,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha10,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','m1'),false);
 ed_m1:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_m1,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',sha10,'observed_sha256',sha10,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2015,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 st:=gis.ldd_set_outside(ds3);
 IF (st->>'flagged')::boolean IS NOT true OR st->'reasons'<>'["SET_AREA_UNKNOWN"]'::jsonb THEN RAISE EXCEPTION 'T_NO_AUDIT %',st; END IF;
 IF gis.publication_validation(ed_m1) IS NOT NULL THEN RAISE EXCEPTION 'T_NO_AUDIT_PUB'; END IF;

 -- 5. public.gis_ldd_set_status authorization, dataset kind check, ACLs, and T1 owner/search_path invariants.
 -- t.worker is only 'not an officer' and may be the synthetic admin, so pick a profile that is neither.
 SELECT id INTO nonoff FROM public.profiles WHERE id NOT IN (SELECT user_id FROM gis.officers) AND role IS DISTINCT FROM 'admin' ORDER BY id LIMIT 1;
 IF nonoff IS NULL THEN RAISE EXCEPTION 'T_NON_OFFICER_PROFILE_REQUIRED'; END IF;
 ok:=false; BEGIN PERFORM public.gis_ldd_set_status(nonoff,ds1); EXCEPTION WHEN insufficient_privilege THEN ok:=true; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_STATUS_NON_OFFICER'; END IF;
 ok:=false; BEGIN PERFORM public.gis_ldd_set_status(a,gen_random_uuid()); EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_NOT_FOUND'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_STATUS_NOT_FOUND'; END IF;
 ds_geo:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2016,'month',0,'kind','geotiff','purpose','ndvi','title','t057-geo'),false)->'body'->>'id')::uuid;
 ok:=false; BEGIN PERFORM public.gis_ldd_set_status(a,ds_geo); EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_LDD_DATASET_REQUIRED'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_STATUS_NON_LDD'; END IF;

 FOR role_name IN SELECT unnest(ARRAY['anon','authenticated','service_role','gis_worker','gis_native_worker']) LOOP
  IF has_function_privilege(role_name,'gis.upload_declare_ldd(uuid,jsonb,text,uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_command(uuid,uuid,text,jsonb,boolean)','EXECUTE')
   OR has_function_privilege(role_name,'gis.queue_protocol_kind(text,jsonb,text)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u057_previous_queue_protocol_kind(text,jsonb,text)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_outside_policy()','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_set_outside(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_set_fingerprint(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.publication_validation(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u057_previous_publication_validation(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_prepare_packet(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u057_previous_ldd_prepare_packet(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_prepare_worker(text,jsonb)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u057_previous_ldd_prepare_worker(text,jsonb)','EXECUTE')
   OR has_table_privilege(role_name,'gis.ldd_prepare_set_snapshots','SELECT,INSERT,UPDATE,DELETE') THEN
   RAISE EXCEPTION 'T_PRIVATE_REACHABLE_BY %',role_name; END IF;
 END LOOP;
 IF NOT has_function_privilege('service_role','public.gis_ldd_set_status(uuid,uuid)','EXECUTE') THEN
  RAISE EXCEPTION 'T_PUBLIC_STATUS_NOT_GRANTED_TO_SERVICE'; END IF;
 IF NOT has_function_privilege('gis_native_worker','public.gis_ldd_prepare_worker(text,jsonb)','EXECUTE') THEN
  RAISE EXCEPTION 'T_PUBLIC_PREPARE_WORKER_NOT_GRANTED'; END IF;
 FOR role_name IN SELECT unnest(ARRAY['anon','authenticated','gis_worker','gis_native_worker']) LOOP
  IF has_function_privilege(role_name,'public.gis_ldd_set_status(uuid,uuid)','EXECUTE') THEN
   RAISE EXCEPTION 'T_PUBLIC_STATUS_REACHABLE_BY %',role_name; END IF;
 END LOOP;
 FOR role_name IN SELECT unnest(ARRAY['anon','authenticated','service_role','gis_worker']) LOOP
  IF has_function_privilege(role_name,'public.gis_ldd_prepare_worker(text,jsonb)','EXECUTE') THEN
   RAISE EXCEPTION 'T_PUBLIC_PREPARE_WORKER_REACHABLE_BY %',role_name; END IF;
 END LOOP;
 IF EXISTS(SELECT 1 FROM pg_proc pr JOIN pg_namespace n ON n.oid=pr.pronamespace JOIN pg_roles rl ON rl.oid=pr.proowner
   WHERE n.nspname='gis' AND (rl.rolname<>'gis_owner' OR pr.proconfig IS NULL OR (NOT pr.prosecdef
    AND (pr.proname NOT IN ('gee_live_method','gee_live_canonical','gee_live_geometry','safety_policy','https_endpoint',
     'u054_v2_cutover','u054_labels','u054_relabel')
     OR pr.provolatile<>'i' OR has_function_privilege('anon',pr.oid,'EXECUTE')
     OR has_function_privilege('authenticated',pr.oid,'EXECUTE')
     OR has_function_privilege('service_role',pr.oid,'EXECUTE')
     OR has_function_privilege('gis_worker',pr.oid,'EXECUTE')
     OR has_function_privilege('gis_native_worker',pr.oid,'EXECUTE'))))) THEN
  RAISE EXCEPTION 'T_PRIVATE_FUNCTION_OWNER_OR_SEARCH_PATH'; END IF;

 -- 6. C25-2 new lifecycle cases (a)-(d) and (f) policy/packet parity.
 -- (f) Single-file prepare packet also carries outside_policy, and ldd_outside_policy equals {"share_max":0.01,"min_m2":10000}.
 IF gis.ldd_outside_policy() IS DISTINCT FROM '{"share_max":0.01,"min_m2":10000}'::jsonb THEN
  RAISE EXCEPTION 'T_OUTSIDE_POLICY_MISMATCH %',gis.ldd_outside_policy(); END IF;
 BEGIN
  PERFORM gis.ldd_prepare_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed0,'expected_dataset_revision',1,'expected_input_revision',1,'input_hash',(SELECT input_hash FROM gis.editions WHERE id=ed0),'province',p,'data_year',2012));
  r:=gis.ldd_prepare_packet((SELECT q.job_id FROM gis.ldd_prepare_requests q WHERE q.edition_id=ed0 ORDER BY q.job_id LIMIT 1));
  RAISE EXCEPTION 'T_SINGLE_PREPARE_ROLLBACK';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'T_SINGLE_PREPARE_ROLLBACK' THEN RAISE; END IF;
 END;
 IF r->'validation' ? 'set_part' OR r->'validation'->'outside_policy' IS DISTINCT FROM gis.ldd_outside_policy() THEN
  RAISE EXCEPTION 'T_SINGLE_PREPARE_POLICY %',r; END IF;

 -- (a) Withdrawn part (both draft-withdrawn and validated-withdrawn) is not pending and not counted.
 DECLARE ds_a uuid; ed_ak uuid; ed_aw1 uuid; ed_aw2 uuid;
  ds_b uuid; ed_bf uuid; ds_c uuid; ed_c1 uuid; ed_c2 uuid; ds_d uuid; ed_d1 uuid; ed_d2 uuid;
  s_k text:=repeat('4',63)||'1'; s_w1 text:=repeat('4',63)||'2'; s_w2 text:=repeat('4',63)||'3';
  s_bf text:=repeat('5',63)||'1'; s_c1 text:=repeat('6',63)||'1'; s_c2 text:=repeat('6',63)||'2';
  s_d1 text:=repeat('7',63)||'1'; s_d2 text:=repeat('7',63)||'2';
 BEGIN
  ds_a:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2017,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-c25-a'),false)->'body'->>'id')::uuid;
  ed_ak:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_a,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_k,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-keep'),false)->'body'->>'edition_id')::uuid;
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_ak,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',s_k,'observed_sha256',s_k,'byte_size',10,
    'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2017,'crs','EPSG:32647','encoding','utf-8','valid',true,
    'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
    'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
    'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
    'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":0},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  ed_aw1:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_a,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_w1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-drop'),false)->'body'->>'edition_id')::uuid;
  UPDATE gis.editions SET state='withdrawn' WHERE id=ed_aw1;
  ed_aw2:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_a,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_w2,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-gone'),false)->'body'->>'edition_id')::uuid;
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_aw2,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(s_w2)),'{observed_sha256}',to_jsonb(s_w2)),'{input_hash}',to_jsonb(job->>'input_hash'));
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  UPDATE gis.editions SET state='withdrawn' WHERE id=ed_aw2;
  st:=gis.ldd_set_outside(ds_a);
  IF (st->>'parts')::int<>1 OR st->'set_parts'<>'["part-keep"]'::jsonb OR (st->>'total_area_m2')::numeric<>1000000
   OR (st->>'flagged')::boolean IS NOT false OR (st->'reasons' @> '["SET_PART_PENDING"]'::jsonb)
   OR st->'withdrawn_parts'<>'["part-drop","part-gone"]'::jsonb THEN RAISE EXCEPTION 'T_CASE_A %',st; END IF;

  -- (b) Part with only a failed file -> status failed, SET_PART_FAILED, flagged, blocking=true until withdrawn.
  ds_b:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2018,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-c25-b'),false)->'body'->>'id')::uuid;
  ed_bf:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_b,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_bf,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-fail'),false)->'body'->>'edition_id')::uuid;
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_bf,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',s_bf,'observed_sha256',s_bf,'byte_size',10,
    'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2018,'crs','EPSG:32647','encoding','utf-8','valid',false,
    'checks','["source_hash_match","archive_safety","components","crs","attributes","encoding","ldd_codes","dataset_association"]'::jsonb,
    'errors','[{"code":"OUTSIDE_PROVINCE","count":1}]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code','OUTSIDE_PROVINCE','boundary_sha256',ocha,
    'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":1,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
    'audit','{"policy_version":"ldd-policy-v2","outcome":"rejected","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":2,"accepted_with_warnings":0,"review_required":0,"rejected":1},"boundary":{"minor":0,"review":0,"fatal":1,"outside_area_m2":1000000},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  st:=gis.ldd_set_outside(ds_b);
  IF (st->>'flagged')::boolean IS NOT true OR NOT (st->'reasons' @> '["SET_PART_FAILED"]'::jsonb)
   OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'part_status') ps WHERE ps->>'set_part'='part-fail' AND ps->>'status'='failed')
   OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'failed_files') ff WHERE (ff->>'edition_id')::uuid=ed_bf AND (ff->>'blocking')::boolean IS true) THEN
   RAISE EXCEPTION 'T_CASE_B_FAILED %',st; END IF;
  UPDATE gis.editions SET state='withdrawn' WHERE id=ed_bf;
  st:=gis.ldd_set_outside(ds_b);
  IF (st->>'flagged')::boolean IS NOT false OR st->'withdrawn_parts'<>'["part-fail"]'::jsonb
   OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'part_status') ps WHERE ps->>'set_part'='part-fail' AND ps->>'status'='withdrawn' AND ps->'edition_id'='null'::jsonb) THEN
   RAISE EXCEPTION 'T_CASE_B_WITHDRAWN %',st; END IF;

  -- (c) Good file followed by later failed file -> good stays counted, failed has blocking=false, set unflagged.
  ds_c:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2019,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-c25-c'),false)->'body'->>'id')::uuid;
  ed_c1:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_c,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_c1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-ok'),false)->'body'->>'edition_id')::uuid;
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_c1,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',s_c1,'observed_sha256',s_c1,'byte_size',10,
    'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2019,'crs','EPSG:32647','encoding','utf-8','valid',true,
    'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
    'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
    'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
    'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":1000},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  ed_c2:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_c,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_c2,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-ok'),false)->'body'->>'edition_id')::uuid;
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_c2,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(s_c2)),'{observed_sha256}',to_jsonb(s_c2)),'{input_hash}',to_jsonb(job->>'input_hash')),'{valid}','false'::jsonb),'{errors}','[{"code":"UNKNOWN_CODE_REVIEW_REQUIRED","count":1}]'::jsonb),'{error_code}','"UNKNOWN_CODE_REVIEW_REQUIRED"'::jsonb);
  rep:=jsonb_set(rep,'{audit,outcome}','"review_required"'::jsonb);
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  st:=gis.ldd_set_outside(ds_c);
  IF (st->>'parts')::int<>1 OR (st->>'flagged')::boolean IS NOT false OR st->'reasons'<>'[]'::jsonb
   OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'part_status') ps WHERE ps->>'set_part'='part-ok' AND ps->>'status'='counted' AND (ps->>'edition_id')::uuid=ed_c1)
   OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'failed_files') ff WHERE (ff->>'edition_id')::uuid=ed_c2 AND (ff->>'blocking')::boolean IS false) THEN
   RAISE EXCEPTION 'T_CASE_C %',st; END IF;

  -- (d) Two good files in one part: the later upload (ldd_uploads.created_at, clock_timestamp) wins even when the
  -- earlier upload is validated last. No timestamps are edited: d1 is uploaded first, validated last.
  ds_d:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2020,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-c25-d'),false)->'body'->>'id')::uuid;
  ed_d1:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_d,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_d1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-ord'),false)->'body'->>'edition_id')::uuid;
  ed_d2:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_d,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_d2,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-ord'),false)->'body'->>'edition_id')::uuid;
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_d2,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',s_d2,'observed_sha256',s_d2,'byte_size',10,
    'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2020,'crs','EPSG:32647','encoding','utf-8','valid',true,
    'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
    'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
    'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
    'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":2000},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_d1,'expected_revision',1),false);
  job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
  rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(s_d1)),'{observed_sha256}',to_jsonb(s_d1)),'{input_hash}',to_jsonb(job->>'input_hash'));
  rep:=jsonb_set(jsonb_set(jsonb_set(rep,'{statistics,total_area_m2}','2000000'),'{statistics,area_by_main_m2,U}','2000000'),'{audit,boundary,outside_area_m2}','4000');
  PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
  st:=gis.ldd_set_outside(ds_d);
  IF (st->>'total_area_m2')::numeric<>1000000 OR (st->>'outside_area_m2')::numeric<>2000
   OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(st->'part_status') ps WHERE ps->>'set_part'='part-ord' AND (ps->>'edition_id')::uuid=ed_d2) THEN
   RAISE EXCEPTION 'T_CASE_D_UPLOAD_TIME %',st; END IF;
 END;
END $t$;
RESET ROLE;

-- (e) Prepare set change detection via public.gis_ldd_prepare_worker.
-- The probe runs as the non-superuser migrator, which cannot become session_user authenticator, so
-- gis.native_subject() (032) cannot pass here. Inside this rolled-back probe only, it is replaced by a
-- stub that returns the synthetic worker id. Case (e) therefore tests the 057 set-change logic, not the
-- native identity gate; that gate is unchanged by 057 and is covered by the 038 checks over REST.
SET LOCAL ROLE gis_owner;
CREATE OR REPLACE FUNCTION gis.native_subject() RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,gis AS $stub$ SELECT current_setting('t.worker')::uuid $stub$;
RESET ROLE;
SET LOCAL ROLE gis_owner;
DO $e_setup$ DECLARE a uuid:=current_setting('t.actor')::uuid; w uuid:=current_setting('t.worker')::uuid; p text:=current_setting('t.province');
 ocha text:='f08e0a55b5e689a781b0917abd13d3613df1cb5a30a759a3fad6ae3bedc047ea';
 ds_e uuid; ed_e1 uuid; pj1 uuid; job jsonb; rep jsonb; s_e1 text:=repeat('8',63)||'1';
BEGIN
 ds_e:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2021,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t057-c25-e'),false)->'body'->>'id')::uuid;
 ed_e1:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_e,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_e1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-a'),false)->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_e1,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',s_e1,'observed_sha256',s_e1,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2021,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":0},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 pj1:=(gis.ldd_prepare_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_e1,'expected_dataset_revision',1,'expected_input_revision',1,'input_hash',(SELECT input_hash FROM gis.editions WHERE id=ed_e1),'province',p,'data_year',2021))->'body'->>'id')::uuid;
 PERFORM set_config('t.e_ds',ds_e::text,true);
 PERFORM set_config('t.e_ed1',ed_e1::text,true);
 PERFORM set_config('t.e_pj1',pj1::text,true);
END $e_setup$;
RESET ROLE;

SET LOCAL ROLE gis_owner;
DO $e_claim1$ DECLARE res jsonb; BEGIN
 res:=public.gis_ldd_prepare_worker('claim','{}'::jsonb);
 IF (res->'job'->>'id') IS DISTINCT FROM current_setting('t.e_pj1') THEN RAISE EXCEPTION 'T_CASE_E_CLAIM1 %',res; END IF;
 IF res#>'{job,prepare_request,validation,outside_policy}' IS DISTINCT FROM '{"share_max":0.01,"min_m2":10000}'::jsonb THEN
  RAISE EXCEPTION 'T_CASE_E_CLAIM_POLICY %',res; END IF;
 PERFORM set_config('t.e_tok1',res->'job'->>'lease_token',true);
END $e_claim1$;

RESET ROLE;
SET LOCAL ROLE gis_owner;
DO $e_mutate$ DECLARE a uuid:=current_setting('t.actor')::uuid; ds_e uuid:=current_setting('t.e_ds')::uuid;
 ed_e2 uuid; s_e2 text:=repeat('8',63)||'2';
BEGIN
 IF NOT EXISTS(SELECT 1 FROM gis.ldd_prepare_set_snapshots WHERE job_id=current_setting('t.e_pj1')::uuid AND attempt_no=1) THEN
  RAISE EXCEPTION 'T_CASE_E_NO_SNAPSHOT'; END IF;
 ed_e2:=(gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds_e,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',s_e2,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t057','set_part','part-b'),false)->'body'->>'edition_id')::uuid;
 PERFORM set_config('t.e_ed2',ed_e2::text,true);
END $e_mutate$;
RESET ROLE;

SET LOCAL ROLE gis_owner;
DO $e_hb1$ DECLARE hb jsonb; BEGIN
 hb:=public.gis_ldd_prepare_worker('heartbeat',jsonb_build_object('job_id',current_setting('t.e_pj1'),'lease_token',current_setting('t.e_tok1'),'progress',50));
 IF hb->>'state' IS DISTINCT FROM 'failed' OR hb->>'error_code' IS DISTINCT FROM 'GIS_SET_CHANGED_DURING_PREPARE' THEN
  RAISE EXCEPTION 'T_CASE_E_HB_RESPONSE %',hb; END IF;
END $e_hb1$;

RESET ROLE;
SET LOCAL ROLE gis_owner;
DO $e_verify1$ DECLARE pj1 uuid:=current_setting('t.e_pj1')::uuid; j gis.jobs%ROWTYPE; a gis.attempts%ROWTYPE; BEGIN
 SELECT * INTO j FROM gis.jobs WHERE id=pj1;
 SELECT * INTO a FROM gis.attempts WHERE job_id=pj1 AND attempt_no=1;
 IF j.state<>'failed' OR j.error_code IS DISTINCT FROM 'transient' OR j.worker_id IS NOT NULL OR j.lease_token IS NOT NULL THEN
  RAISE EXCEPTION 'T_CASE_E_JOB_STATE %',to_jsonb(j); END IF;
 IF a.state<>'failed' OR a.validation_report->>'error_code' IS DISTINCT FROM 'GIS_SET_CHANGED_DURING_PREPARE' THEN
  RAISE EXCEPTION 'T_CASE_E_ATTEMPT_STATE %',to_jsonb(a); END IF;
 IF NOT EXISTS(SELECT 1 FROM gis.audit WHERE job_id=pj1 AND operation='prepare.set_changed') THEN
  RAISE EXCEPTION 'T_CASE_E_NO_AUDIT'; END IF;
END $e_verify1$;
RESET ROLE;

SAVEPOINT sp_e2;
SET LOCAL ROLE gis_owner;
DO $e_setup2$ DECLARE a uuid:=current_setting('t.actor')::uuid; w uuid:=current_setting('t.worker')::uuid; p text:=current_setting('t.province');
 ocha text:='f08e0a55b5e689a781b0917abd13d3613df1cb5a30a759a3fad6ae3bedc047ea';
 ds_e uuid:=current_setting('t.e_ds')::uuid; ed_e2 uuid:=current_setting('t.e_ed2')::uuid;
 job jsonb; rep jsonb; pj2 uuid; s_e2 text:=repeat('8',63)||'2';
BEGIN
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_e2,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_build_object('schema_version',1,'provider_build','ldd-local-v1','upload_id',job->>'upload_id','artifact_sha256',s_e2,'observed_sha256',s_e2,'byte_size',10,
   'input_hash',job->>'input_hash','input_revision',job->'input_revision','province',p,'data_year',2021,'crs','EPSG:32647','encoding','utf-8','valid',true,
   'checks','["source_hash_match","archive_safety","components","crs","geometry","attributes","encoding","ldd_codes","province_bounds","dataset_association"]'::jsonb,
   'errors','[]'::jsonb,'warnings','[{"code":"BOUNDARY_APPROXIMATE","count":1},{"code":"DATA_YEAR_METADATA_DECLARED","count":1}]'::jsonb,'error_code',NULL::text,'boundary_sha256',ocha,
   'statistics','{"feature_count":3,"total_area_m2":1000000,"unknown_area_m2":0,"unknown_code_count":0,"composite_feature_count":0,"geometry_error_count":0,"area_by_main_m2":{"U":1000000,"A":0,"F":0,"W":0,"M":0}}'::jsonb,
   'audit','{"policy_version":"ldd-policy-v2","outcome":"accepted","field_profile":"ldd-lu-text-v1","field_mapping":{"main_code":"LUL1_CODE","lu_code":"LU_CODE","declared_area":"Shape_Area"},"declared_area_units":"m2","feature_outcomes":{"accepted":3,"accepted_with_warnings":0,"review_required":0,"rejected":0},"boundary":{"minor":0,"review":0,"fatal":0,"outside_area_m2":0},"unknown_samples":[],"repairs":[],"repairs_total":0}'::jsonb);
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');
 pj2:=(gis.ldd_prepare_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_e2,'expected_dataset_revision',1,'expected_input_revision',1,'input_hash',(SELECT input_hash FROM gis.editions WHERE id=ed_e2),'province',p,'data_year',2021))->'body'->>'id')::uuid;
 PERFORM set_config('t.e_pj2',pj2::text,true);
END $e_setup2$;
RESET ROLE;

SET LOCAL ROLE gis_owner;
DO $e_claim2$ DECLARE res jsonb; BEGIN
 res:=public.gis_ldd_prepare_worker('claim','{}'::jsonb);
 IF (res->'job'->>'id') IS DISTINCT FROM current_setting('t.e_pj2') THEN RAISE EXCEPTION 'T_CASE_E_CLAIM2 %',res; END IF;
 PERFORM set_config('t.e_tok2',res->'job'->>'lease_token',true);
END $e_claim2$;

RESET ROLE;
SET LOCAL ROLE gis_owner;
-- A validated edition's input is immutable (guard_row); the only change to the prepared file itself is
-- withdrawing it. That also changes the set fingerprint, and GIS_INPUT_CHANGED must still win.
UPDATE gis.editions SET state='withdrawn' WHERE id=current_setting('t.e_ed2')::uuid;
RESET ROLE;

SET LOCAL ROLE gis_owner;
DO $e_hb2$ DECLARE ok boolean:=false; BEGIN
 BEGIN
  PERFORM public.gis_ldd_prepare_worker('heartbeat',jsonb_build_object('job_id',current_setting('t.e_pj2'),'lease_token',current_setting('t.e_tok2'),'progress',50));
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_INPUT_CHANGED'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_CASE_E_EXPECTED_INPUT_CHANGED'; END IF;
END $e_hb2$;
RESET ROLE;
ROLLBACK TO SAVEPOINT sp_e2;
RELEASE SAVEPOINT sp_e2;

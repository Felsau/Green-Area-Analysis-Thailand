-- 055 rolled-back lifecycle (caller: BEGIN; migration; ledger; this; ROLLBACK).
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
 -- Helper inline logic builds valid 054/050-compliant synthetic LDD reports.
 -- 1. Standalone upload without set_part behaves as before.
 ds0:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2012,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t055-single'),false)->'body'->>'id')::uuid;
 -- Invalid set_part values are refused with GIS_INVALID_PAYLOAD.
 FOR bad IN SELECT x FROM unnest(ARRAY['""'::jsonb,'"   "','"bad space"','"../x"','"a/b"',to_jsonb(repeat('x',65)),'123','true']) x LOOP
  ok:=false;
  BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds0,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha0,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part',bad),false);
  EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_INVALID_PAYLOAD'; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_BAD_SET_PART_ACCEPTED %',bad; END IF;
 END LOOP;

 up:=gis.ldd_command(a,'dddddddd-0550-4000-8000-000000000001','upload',jsonb_build_object('dataset_id',ds0,'expected_revision',1,'upload_id','dddddddd-0550-4000-8000-0000000000a0','sha256',sha0,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055'),false);
 IF up->'body'->'set_part' IS DISTINCT FROM 'null'::jsonb THEN RAISE EXCEPTION 'T_SINGLE_BODY %',up; END IF;
 ed0:=(up->'body'->>'edition_id')::uuid;
 -- Repeating the same file with a non-null set_part conflicts.
 ok:=false;
 BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds0,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha0,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part1'),false);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_DECLARATION_CONFLICT'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_SINGLE_TO_SET_CONFLICT'; END IF;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed0,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 IF NOT (job ? 'set_part') OR job->'set_part' IS DISTINCT FROM 'null'::jsonb THEN RAISE EXCEPTION 'T_SINGLE_CLAIM %',job; END IF;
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
 ds1:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2013,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t055-set-ok'),false)->'body'->>'id')::uuid;
 -- Part A: 1,000,000 total, 12,000 outside (1.2% alone > 1% and > 10,000 m2).
 up:=gis.ldd_command(a,'dddddddd-0550-4000-8000-000000000002','upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id','dddddddd-0550-4000-8000-0000000000a1','sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-a'),false);
 IF up->'body'->>'set_part' IS DISTINCT FROM 'part-a' THEN RAISE EXCEPTION 'T_PART_A_BODY %',up; END IF;
 ed_a:=(up->'body'->>'edition_id')::uuid;
 -- Replay with same set_part works; repeat with different or missing set_part conflicts.
 r:=gis.ldd_command(a,'dddddddd-0550-4000-8000-000000000002','upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id','dddddddd-0550-4000-8000-0000000000a1','sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-a'),false);
 IF r->'body'->>'set_part'<>'part-a' THEN RAISE EXCEPTION 'T_PART_A_REPLAY %',r; END IF;
 ok:=false;
 BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-other'),false);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_DECLARATION_CONFLICT'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_PART_CONFLICT_OTHER'; END IF;
 ok:=false;
 BEGIN PERFORM gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha1,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055'),false);
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_DECLARATION_CONFLICT'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_PART_CONFLICT_NULL'; END IF;
 -- upload_declarations.set_part remains immutable under UPDATE/DELETE.
 ok:=false; BEGIN UPDATE gis.upload_declarations SET set_part='tamper' WHERE edition_id=ed_a;
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UPLOAD_IMMUTABLE'; END; IF NOT ok THEN RAISE EXCEPTION 'T_SET_PART_MUTATED'; END IF;
 ok:=false; BEGIN DELETE FROM gis.upload_declarations WHERE edition_id=ed_a;
 EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_HARD_DELETE_FORBIDDEN'; END; IF NOT ok THEN RAISE EXCEPTION 'T_SET_PART_DELETED'; END IF;

 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_a,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 IF job->>'set_part' IS DISTINCT FROM 'part-a' THEN RAISE EXCEPTION 'T_CLAIM_PART_A %',job; END IF;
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
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha2,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-b'),false);
 ed_b1:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_b1,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(sha2)),'{observed_sha256}',to_jsonb(sha2)),'{input_hash}',to_jsonb(job->>'input_hash'));
 rep:=jsonb_set(rep,'{audit,boundary,outside_area_m2}','3000');
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha3,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-c'),false);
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

 -- (b) Re-upload part-b: newer draft/failed-review edition flags SET_PART_PENDING and blocks publication_validation.
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha4,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-b'),false);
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
 IF (st->>'flagged')::boolean IS NOT true OR NOT (st->'reasons' @> '["SET_PART_PENDING"]'::jsonb) THEN RAISE EXCEPTION 'T_PENDING_FAILED_REVIEW %',st; END IF;

 -- Newer validated part-b (outside 0) supersedes ed_b1 (outside 3,000) and clears pending (total outside 15,000).
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha5,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-b'),false);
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
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha6,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-d'),false);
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

 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds1,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha11,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','part-b'),false);
 ed_b4:=(up->'body'->>'edition_id')::uuid;
 PERFORM gis.ldd_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_b4,'expected_revision',1),false);
 job:=gis.queue_protocol_kind('claim',jsonb_build_object('worker_id',w),'ldd')->'job';
 rep:=jsonb_set(jsonb_set(jsonb_set(jsonb_set(rep,'{upload_id}',to_jsonb(job->>'upload_id')),'{artifact_sha256}',to_jsonb(sha11)),'{observed_sha256}',to_jsonb(sha11)),'{input_hash}',to_jsonb(job->>'input_hash'));
 PERFORM gis.queue_protocol_kind('complete',jsonb_build_object('job_id',job->>'id','worker_id',w,'lease_token',job->>'lease_token','report',rep),'ldd');

 st:=gis.ldd_set_outside(ds1);
 IF (st->>'parts')::int<>3 OR st->'set_parts'<>'["part-a","part-b","part-c"]'::jsonb OR (st->>'flagged')::boolean IS NOT false THEN RAISE EXCEPTION 'T_OUTSIDE_PROVINCE_IGNORED %',st; END IF;
 IF gis.publication_validation(ed_a) IS NULL OR gis.publication_validation(ed_b3) IS NULL THEN RAISE EXCEPTION 'T_OUTSIDE_PROVINCE_BLOCKED_PUB'; END IF;
 -- A counted part of an unflagged set can be prepared, and its prepare packet carries set_part so the
 -- native re-assessment also defers the per-file outside-area share.
 -- The prepare job is rolled back in a subtransaction: the deferred catalog trigger would otherwise see the
 -- edition's earlier validating->validated change from this same transaction.
 BEGIN
  PERFORM gis.ldd_prepare_command(a,gen_random_uuid(),'enqueue',jsonb_build_object('edition_id',ed_a,'expected_dataset_revision',(SELECT revision FROM gis.datasets WHERE id=ds1),'expected_input_revision',1,'input_hash',(SELECT input_hash FROM gis.editions WHERE id=ed_a),'province',p,'data_year',2013));
  r:=gis.ldd_prepare_packet((SELECT q.job_id FROM gis.ldd_prepare_requests q WHERE q.edition_id=ed_a ORDER BY q.job_id LIMIT 1));
  RAISE EXCEPTION 'T_PREPARE_ROLLBACK';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'T_PREPARE_ROLLBACK' THEN RAISE; END IF;
 END;
 IF r->'validation'->>'set_part' IS DISTINCT FROM 'part-a' THEN RAISE EXCEPTION 'T_PREPARE_PACKET_SET_PART %',r; END IF;

 -- 3. Set whose combined share > 1% is flagged and blocks publication_validation and prepare.
 ds2:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2014,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t055-set-flag'),false)->'body'->>'id')::uuid;
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds2,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha8,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','p1'),false);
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

 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds2,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha9,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','p2'),false);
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
 ds3:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2015,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t055-no-audit'),false)->'body'->>'id')::uuid;
 up:=gis.ldd_command(a,gen_random_uuid(),'upload',jsonb_build_object('dataset_id',ds3,'expected_revision',1,'upload_id',gen_random_uuid(),'sha256',sha10,'byte_size',10,'crs','EPSG:32647','encoding','utf-8','source_label','t055','set_part','m1'),false);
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
 ds_geo:=(gis.command(a,gen_random_uuid(),'create_dataset',jsonb_build_object('province',p,'data_year',2016,'month',0,'kind','geotiff','purpose','ndvi','title','t055-geo'),false)->'body'->>'id')::uuid;
 ok:=false; BEGIN PERFORM public.gis_ldd_set_status(a,ds_geo); EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_LDD_DATASET_REQUIRED'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_STATUS_NON_LDD'; END IF;

 FOR role_name IN SELECT unnest(ARRAY['anon','authenticated','service_role','gis_worker','gis_native_worker']) LOOP
  IF has_function_privilege(role_name,'gis.upload_declare_ldd(uuid,jsonb,text,uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_command(uuid,uuid,text,jsonb,boolean)','EXECUTE')
   OR has_function_privilege(role_name,'gis.queue_protocol_kind(text,jsonb,text)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u055_previous_queue_protocol_kind(text,jsonb,text)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_set_outside(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.publication_validation(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u055_previous_publication_validation(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.ldd_prepare_packet(uuid)','EXECUTE')
   OR has_function_privilege(role_name,'gis.u055_previous_ldd_prepare_packet(uuid)','EXECUTE') THEN
   RAISE EXCEPTION 'T_PRIVATE_REACHABLE_BY %',role_name; END IF;
 END LOOP;
 IF NOT has_function_privilege('service_role','public.gis_ldd_set_status(uuid,uuid)','EXECUTE') THEN
  RAISE EXCEPTION 'T_PUBLIC_STATUS_NOT_GRANTED_TO_SERVICE'; END IF;
 FOR role_name IN SELECT unnest(ARRAY['anon','authenticated','gis_worker','gis_native_worker']) LOOP
  IF has_function_privilege(role_name,'public.gis_ldd_set_status(uuid,uuid)','EXECUTE') THEN
   RAISE EXCEPTION 'T_PUBLIC_STATUS_REACHABLE_BY %',role_name; END IF;
 END LOOP;
 IF EXISTS(SELECT 1 FROM pg_proc pr JOIN pg_namespace n ON n.oid=pr.pronamespace JOIN pg_roles rl ON rl.oid=pr.proowner
   WHERE n.nspname='gis' AND (rl.rolname<>'gis_owner' OR pr.proconfig IS NULL OR (NOT pr.prosecdef
    AND (pr.proname NOT IN ('gee_live_method','gee_live_canonical','gee_live_geometry','safety_policy','https_endpoint')
     OR pr.provolatile<>'i' OR has_function_privilege('anon',pr.oid,'EXECUTE')
     OR has_function_privilege('authenticated',pr.oid,'EXECUTE')
     OR has_function_privilege('service_role',pr.oid,'EXECUTE')
     OR has_function_privilege('gis_worker',pr.oid,'EXECUTE'))))) THEN
  RAISE EXCEPTION 'T_PRIVATE_FUNCTION_OWNER_OR_SEARCH_PATH'; END IF;
END $t$;
RESET ROLE;

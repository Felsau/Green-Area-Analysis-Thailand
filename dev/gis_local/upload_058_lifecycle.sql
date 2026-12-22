-- 058 rolled-back lifecycle (upload_058_local.py runs it inside a transaction that always ends in ROLLBACK).
-- Settings: t.officer (had an officers row before 058), t.plain (never had one), t.admin, t.before (officers before 058).
DO $t$ DECLARE o uuid:=current_setting('t.officer')::uuid; u uuid:=current_setting('t.plain')::uuid; a uuid:=current_setting('t.admin')::uuid;
 v jsonb; ok boolean; op text; who uuid; n integer;
BEGIN
 -- 1. migration_058_moves_existing_officers
 SELECT count(*) INTO n FROM public.profiles WHERE role='gis_officer';
 IF n<>current_setting('t.before')::integer THEN RAISE EXCEPTION 'T_MOVED % OF %',n,current_setting('t.before'); END IF;
 IF (SELECT role FROM public.profiles WHERE id=o)<>'gis_officer' OR (SELECT role FROM public.profiles WHERE id=u)<>'user'
  OR (SELECT role FROM public.profiles WHERE id=a)<>'admin' THEN RAISE EXCEPTION 'T_ROLES_AFTER_MOVE'; END IF;
 v:=public.gis_read(o,'me','{}');
 IF NOT(v->>'officer')::boolean OR (v->>'admin')::boolean OR NOT v->'capabilities' ? 'enqueue_validation' OR v->'capabilities' ?| ARRAY['grant_officer','sandbox_activate']
  THEN RAISE EXCEPTION 'T_MOVED_OFFICER_ME %',v; END IF;
 v:=public.gis_read(a,'me','{}');
 IF NOT(v->>'admin')::boolean OR NOT v->'capabilities' ? 'sandbox_activate' OR v->'capabilities' ?| ARRAY['grant_officer','revoke_officer']
  THEN RAISE EXCEPTION 'T_ADMIN_ME %',v; END IF;

 -- 2. role_change_grants_and_removes_gis_rights
 FOR n IN 1..3 LOOP
  IF n=2 THEN UPDATE public.profiles SET role='gis_officer' WHERE id=u; ELSIF n=3 THEN UPDATE public.profiles SET role='user' WHERE id=u; END IF;
  v:=public.gis_read(u,'me','{}');
  IF (n=2)<>(v->'capabilities' ? 'read_catalog') OR (n<>2 AND v->'capabilities'<>'[]'::jsonb) THEN RAISE EXCEPTION 'T_ROLE_ME % %',n,v; END IF;
  ok:=n=2;
  BEGIN PERFORM public.gis_read(u,'datasets','{}'); EXCEPTION WHEN insufficient_privilege THEN ok:=n<>2 AND SQLERRM='GIS_FORBIDDEN'; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_ROLE_READ %',n; END IF;
  ok:=n=2;
  BEGIN PERFORM public.gis_command(u,gen_random_uuid(),'create_dataset',jsonb_build_object('province',(SELECT min(name_en) FROM public.provinces),
    'data_year',1981,'month',0,'kind','ldd_shapefile','purpose','landuse','title','t058'),false);
  EXCEPTION WHEN insufficient_privilege THEN ok:=n<>2 AND SQLERRM='GIS_FORBIDDEN'; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_ROLE_COMMAND %',n; END IF;
 END LOOP;
 -- An unknown role is still refused by the table.
 ok:=false; BEGIN UPDATE public.profiles SET role='officer' WHERE id=u; EXCEPTION WHEN check_violation THEN ok:=true; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_UNKNOWN_ROLE_ACCEPTED'; END IF;

 -- 3. stale_officer_row_grants_nothing: the officers row stays, the role says user.
 UPDATE public.profiles SET role='user' WHERE id=o;
 IF public.gis_read(o,'me','{}')->'capabilities'<>'[]'::jsonb THEN RAISE EXCEPTION 'T_STALE_ROW_CAPS'; END IF;
 ok:=false; BEGIN PERFORM public.gis_read(o,'datasets','{}'); EXCEPTION WHEN insufficient_privilege THEN ok:=true; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_STALE_ROW_GRANTS'; END IF;
 UPDATE public.profiles SET role='gis_officer' WHERE id=o;

 -- 4. Granting by UUID is gone for admins and officers; a plain user is refused before that.
 FOREACH op IN ARRAY ARRAY['grant_officer','revoke_officer'] LOOP
  FOREACH who IN ARRAY ARRAY[a,o,u] LOOP
   ok:=false;
   BEGIN PERFORM public.gis_command(who,gen_random_uuid(),op,jsonb_build_object('user_id',u,'reason','t058'),false);
   EXCEPTION WHEN insufficient_privilege THEN ok:=who=u; WHEN raise_exception THEN ok:=who<>u AND SQLERRM='GIS_UNKNOWN_OPERATION'; END;
   IF NOT ok THEN RAISE EXCEPTION 'T_UUID_COMMAND % %',op,who=a; END IF;
  END LOOP;
 END LOOP;
 ok:=false; BEGIN PERFORM public.gis_read(a,'officers','{}'); EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_UNKNOWN_READ'; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_OFFICERS_READ'; END IF;
END $t$;

-- 5. Admin-only rights stay admin-only; gis.officers is read-only even for its owner; role changes are in gis.audit.
SET LOCAL ROLE gis_owner;
DO $t$ DECLARE o uuid:=current_setting('t.officer')::uuid; u uuid:=current_setting('t.plain')::uuid; a uuid:=current_setting('t.admin')::uuid; stmt text; ok boolean;
BEGIN
 ok:=false; BEGIN PERFORM gis.authorize(o,true); EXCEPTION WHEN insufficient_privilege THEN ok:=true; END;
 IF NOT ok OR NOT gis.authorize(a,true) OR gis.authorize(o,false) THEN RAISE EXCEPTION 'T_AUTHORIZE_ADMIN'; END IF;
 FOREACH stmt IN ARRAY ARRAY[format('INSERT INTO gis.officers(user_id) VALUES(%L)',u),format('UPDATE gis.officers SET created_at=now() WHERE user_id=%L',o),
   format('DELETE FROM gis.officers WHERE user_id=%L',o),'TRUNCATE gis.officers'] LOOP
  ok:=false; BEGIN EXECUTE stmt; EXCEPTION WHEN raise_exception THEN ok:=SQLERRM='GIS_OFFICERS_READ_ONLY'; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_OFFICERS_WRITABLE %',split_part(stmt,' ',1); END IF;
 END LOOP;
 IF (SELECT count(*) FROM gis.audit WHERE operation='officer.migrated_to_role' AND created_at>=now())<>current_setting('t.before')::integer
  OR (SELECT count(*) FROM gis.audit WHERE operation='profile.role_changed' AND subject_id=u AND created_at>=now())<>2
  OR (SELECT count(*) FROM gis.audit WHERE operation='profile.role_changed' AND subject_id=o AND created_at>=now())<>2 THEN RAISE EXCEPTION 'T_AUDIT'; END IF;
END $t$;
RESET ROLE;

-- 6. The same change made the way the backend makes it: service_role updates the row and calls the public functions.
-- T0 gives service_role no write on profiles (a hosted project does by default), so the grant is made here and is
-- rolled back with everything else.
GRANT SELECT,UPDATE ON public.profiles TO service_role;
SET LOCAL ROLE service_role;
UPDATE public.profiles SET role='gis_officer' WHERE id=current_setting('t.plain')::uuid;
DO $t$ BEGIN
 IF NOT public.gis_read(current_setting('t.plain')::uuid,'me','{}')->'capabilities' ? 'read_catalog' THEN RAISE EXCEPTION 'T_SERVICE_ROLE_CHANGE'; END IF;
END $t$;
RESET ROLE;
SET LOCAL ROLE gis_owner;
DO $t$ BEGIN
 IF (SELECT count(*) FROM gis.audit WHERE operation='profile.role_changed' AND subject_id=current_setting('t.plain')::uuid AND created_at>=now())<>3 THEN RAISE EXCEPTION 'T_SERVICE_ROLE_AUDIT'; END IF;
END $t$;
RESET ROLE;

-- 7. Deleting an account that still has an officers row works, and the row goes with it.
DELETE FROM auth.users WHERE id=current_setting('t.officer')::uuid;
SET LOCAL ROLE gis_owner;
DO $t$ BEGIN
 IF EXISTS(SELECT 1 FROM gis.officers WHERE user_id=current_setting('t.officer')::uuid) THEN RAISE EXCEPTION 'T_CASCADE_ROW_LEFT'; END IF;
END $t$;
RESET ROLE;

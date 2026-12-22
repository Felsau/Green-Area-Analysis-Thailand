-- 058 GIS officer rights come from public.profiles.role instead of a row in gis.officers (plan C34, option B).
-- profiles.role gains 'gis_officer'. Everyone who has a gis.officers row and role 'user' becomes 'gis_officer' here;
-- admins keep 'admin', which already includes every officer right. gis.authorize and gis.read('me') look at the
-- role only, so a leftover gis.officers row grants nothing. gis.officers is kept read-only as the source for going
-- back; a later migration drops it. The commands grant_officer/revoke_officer and the read 'officers' are gone.
-- Read-only is a trigger, not REVOKE: the foreign keys of gis.officers cascade from public.profiles with the rights
-- of the table owner, so revoking UPDATE/DELETE from gis_owner would make deleting a user account fail.
-- Needs 027-057. The way back is kept outside this folder on purpose, so that nothing runs it by accident.
-- The attested operator supplies BEGIN/runtime proof and the INSERT-only ledger entry.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=57 AND sha256='c0e34d2480b238ae3fee18287a69f7b28e63238b3a51d794d875b4594979474e')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=58)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_057_REQUIRED';END IF;
 IF (SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='public.profiles'::regclass AND conname='profiles_role_check')
   IS DISTINCT FROM 'CHECK ((role = ANY (ARRAY[''user''::text, ''admin''::text])))'
 THEN RAISE EXCEPTION 'PROFILES_ROLE_CHECK_UNEXPECTED';END IF;
END $guard$;

-- ALTER TABLE keeps other sessions away from profiles until the end of the transaction, so no role can change
-- between copying the officers and replacing gis.authorize.
ALTER TABLE public.profiles DROP CONSTRAINT profiles_role_check;
ALTER TABLE public.profiles ADD CONSTRAINT profiles_role_check CHECK (role IN ('user','gis_officer','admin'));

CREATE TEMP TABLE u058_officers(user_id uuid PRIMARY KEY) ON COMMIT DROP;
GRANT SELECT,INSERT ON u058_officers TO gis_owner;
SET LOCAL ROLE gis_owner;
SELECT gis.assert_environment();
LOCK TABLE gis.officers IN SHARE ROW EXCLUSIVE MODE;
INSERT INTO pg_temp.u058_officers SELECT o.user_id FROM gis.officers o JOIN public.profiles p ON p.id=o.user_id WHERE p.role='user';
RESET ROLE;
UPDATE public.profiles p SET role='gis_officer' FROM pg_temp.u058_officers o WHERE p.id=o.user_id AND p.role='user';
SET LOCAL ROLE gis_owner;
INSERT INTO gis.audit(subject_id,operation,reason,detail)
 SELECT user_id,'officer.migrated_to_role','migration 058',jsonb_build_object('from','user','to','gis_officer') FROM pg_temp.u058_officers;
DO $count$ BEGIN
 IF (SELECT count(*) FROM public.profiles WHERE role='gis_officer')<>(SELECT count(*) FROM pg_temp.u058_officers)
 OR EXISTS(SELECT 1 FROM gis.officers o JOIN public.profiles p ON p.id=o.user_id WHERE p.role NOT IN ('gis_officer','admin'))
 THEN RAISE EXCEPTION 'GIS_OFFICER_MOVE_INCOMPLETE';END IF;
END $count$;

CREATE OR REPLACE FUNCTION gis.authorize(p_actor uuid,p_admin boolean DEFAULT false) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE r text;
BEGIN
 PERFORM gis.assert_environment();
 PERFORM pg_advisory_xact_lock(hashtextextended('gis-auth:'||COALESCE(p_actor::text,''),0));
 SELECT role INTO r FROM public.profiles WHERE id=p_actor;
 IF r IS NULL OR r NOT IN ('gis_officer','admin') OR (p_admin AND r<>'admin') THEN
   RAISE EXCEPTION 'GIS_FORBIDDEN' USING ERRCODE='42501'; END IF;
 RETURN r='admin';
END $f$;

ALTER FUNCTION gis.read(uuid,text,jsonb) RENAME TO u058_previous_read;
CREATE FUNCTION gis.read(p_actor uuid,p_kind text,p_payload jsonb DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE r text; caps jsonb:='[]'::jsonb;
BEGIN
 IF p_kind='me' THEN
  PERFORM gis.assert_environment();
  PERFORM gis.keys(p_payload,ARRAY[]::text[]);
  SELECT role INTO r FROM public.profiles WHERE id=p_actor;
  IF r IS NULL THEN RAISE EXCEPTION 'GIS_FORBIDDEN' USING ERRCODE='42501'; END IF;
  IF r IN ('gis_officer','admin') THEN
   caps:=jsonb_build_array('read_catalog','create_dataset','edit_draft','clone_edition','enqueue_validation','eligible_retry'); END IF;
  IF r='admin' THEN caps:=caps||jsonb_build_array('sandbox_activate','sandbox_withdraw','sandbox_rollback'); END IF;
  RETURN jsonb_build_object('admin',r='admin','officer',r IN ('gis_officer','admin'),'capabilities',caps,
   'synthetic_only',true,'activation_enabled',(SELECT activation_enabled FROM gis.environment WHERE singleton));
 END IF;
 IF p_kind='officers' THEN PERFORM gis.authorize(p_actor,false); RAISE EXCEPTION 'GIS_UNKNOWN_READ'; END IF;
 RETURN gis.u058_previous_read(p_actor,p_kind,p_payload);
END $f$;

ALTER FUNCTION gis.command(uuid,uuid,text,jsonb,boolean) RENAME TO u058_previous_command;
CREATE FUNCTION gis.command(p_actor uuid,p_request_id uuid,p_operation text,p_payload jsonb,p_backend_sandbox boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
BEGIN
 -- Checked before the idempotency receipt, so an old grant request cannot be replayed either.
 IF p_operation IN ('grant_officer','revoke_officer') THEN
  PERFORM gis.authorize(p_actor,false); RAISE EXCEPTION 'GIS_UNKNOWN_OPERATION'; END IF;
 RETURN gis.u058_previous_command(p_actor,p_request_id,p_operation,p_payload,p_backend_sandbox);
END $f$;

-- Direct writes are refused for every role. pg_trigger_depth()>1 is the foreign key cascade of a deleted account.
CREATE FUNCTION gis.officers_read_only() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
BEGIN
 IF TG_LEVEL='ROW' AND TG_OP IN ('UPDATE','DELETE') AND pg_trigger_depth()>1 THEN
  RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END; END IF;
 RAISE EXCEPTION 'GIS_OFFICERS_READ_ONLY';
END $f$;
CREATE TRIGGER officers_read_only BEFORE INSERT OR UPDATE OR DELETE ON gis.officers FOR EACH ROW EXECUTE FUNCTION gis.officers_read_only();
CREATE TRIGGER officers_no_truncate BEFORE TRUNCATE ON gis.officers FOR EACH STATEMENT EXECUTE FUNCTION gis.officers_read_only();

-- grant_officer wrote gis.audit; a role change is an UPDATE through the admin page, so it is recorded here instead.
-- The backend writes with the service key, so the acting admin is not known in SQL (the backend log has it).
CREATE FUNCTION gis.audit_role_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
BEGIN
 INSERT INTO gis.audit(subject_id,operation,detail) VALUES(NEW.id,'profile.role_changed',jsonb_build_object('from',OLD.role,'to',NEW.role));
 RETURN NULL;
END $f$;

-- The public entrypoints are recreated to invalidate prior cached SQL plans, like 034 does.
RESET ROLE;
GRANT CREATE ON SCHEMA public TO gis_owner;
SET LOCAL ROLE gis_owner;
CREATE OR REPLACE FUNCTION public.gis_command(p_actor uuid,p_request_id uuid,p_operation text,p_payload jsonb DEFAULT '{}',p_backend_sandbox boolean DEFAULT false)
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,gis
AS $f$ SELECT gis.command(p_actor,p_request_id,p_operation,p_payload,p_backend_sandbox) $f$;
CREATE OR REPLACE FUNCTION public.gis_read(p_actor uuid,p_kind text,p_payload jsonb DEFAULT '{}')
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,gis
AS $f$ SELECT gis.read(p_actor,p_kind,p_payload) $f$;

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='gis' AND p.proname IN ('authorize','read','u058_previous_read','command','u058_previous_command','officers_read_only','audit_role_change') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,anon,authenticated,service_role,gis_worker,gis_native_worker,gis_gee_mock_worker,gis_gee_live_worker,gis_gee_safety_worker,gis_gee_transport_recorder,gis_gee_https_worker,gis_gee_https_recorder',f.sig);
 END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION gis.audit_role_change() TO postgres;
RESET ROLE;
REVOKE CREATE ON SCHEMA public FROM gis_owner;
CREATE TRIGGER gis_audit_role_change AFTER UPDATE OF role ON public.profiles FOR EACH ROW
 WHEN (OLD.role IS DISTINCT FROM NEW.role) EXECUTE FUNCTION gis.audit_role_change();
NOTIFY pgrst,'reload schema';

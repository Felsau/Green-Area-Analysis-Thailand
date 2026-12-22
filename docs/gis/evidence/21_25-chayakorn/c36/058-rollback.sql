-- Way back from migration 058 (C36). NOT a migration: kept with the evidence so that nothing runs it by accident.
-- Run only on a database whose newest migration is 058, in one transaction, by the attested operator:
--   python -I -B dev/gis_local/upload_058_local.py rollback --runtime-dir <T0 runtime> --rollback-sql <this file> --approval <file>
-- Rights go back by the role each person has NOW, not by who was an officer before 058:
--   role gis_officer                        -> role user + a row in gis.officers (an existing row is kept as it is)
--   role user with a leftover officers row  -> the row is deleted, because an admin took the right away after 058
--   role admin                              -> unchanged, with or without a row
-- The backend and frontend from before C36 must be deployed together with this, because they expect grant_officer.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=58 AND sha256='412370a7bfad2d098a929d55d3b12c8e60d65caddb251810bcbe1f86ea420611')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>58)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_058_REQUIRED';END IF;
END $guard$;

DROP TRIGGER gis_audit_role_change ON public.profiles;
ALTER TABLE public.profiles DROP CONSTRAINT profiles_role_check;
CREATE TEMP TABLE r058_officers ON COMMIT DROP AS SELECT id AS user_id FROM public.profiles WHERE role='gis_officer';
GRANT SELECT ON r058_officers TO gis_owner;
UPDATE public.profiles SET role='user' WHERE role='gis_officer';
ALTER TABLE public.profiles ADD CONSTRAINT profiles_role_check CHECK (role IN ('user', 'admin'));

SET LOCAL ROLE gis_owner;
SELECT gis.assert_environment();
DROP TRIGGER officers_read_only ON gis.officers;
DROP TRIGGER officers_no_truncate ON gis.officers;
DROP FUNCTION gis.officers_read_only();
DROP FUNCTION gis.audit_role_change();
DELETE FROM gis.officers o USING public.profiles p
 WHERE p.id=o.user_id AND p.role='user' AND NOT EXISTS(SELECT 1 FROM pg_temp.r058_officers r WHERE r.user_id=o.user_id);
INSERT INTO gis.officers(user_id) SELECT user_id FROM pg_temp.r058_officers ON CONFLICT(user_id) DO NOTHING;
INSERT INTO gis.audit(subject_id,operation,reason,detail)
 SELECT user_id,'officer.restored_from_role','058 rollback',jsonb_build_object('from','gis_officer','to','user') FROM pg_temp.r058_officers;

DROP FUNCTION gis.read(uuid,text,jsonb);
ALTER FUNCTION gis.u058_previous_read(uuid,text,jsonb) RENAME TO read;
DROP FUNCTION gis.command(uuid,uuid,text,jsonb,boolean);
ALTER FUNCTION gis.u058_previous_command(uuid,uuid,text,jsonb,boolean) RENAME TO command;
-- Same text as 027.
CREATE OR REPLACE FUNCTION gis.authorize(p_actor uuid,p_admin boolean DEFAULT false) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
DECLARE a boolean;
BEGIN
 PERFORM gis.assert_environment();
 PERFORM pg_advisory_xact_lock(hashtextextended('gis-auth:'||COALESCE(p_actor::text,''),0));
 SELECT role='admin' INTO a FROM public.profiles WHERE id=p_actor;
 IF a IS NULL OR (NOT a AND (p_admin OR NOT EXISTS(SELECT 1 FROM gis.officers WHERE user_id=p_actor))) THEN
   RAISE EXCEPTION 'GIS_FORBIDDEN' USING ERRCODE='42501'; END IF;
 RETURN a;
END $f$;

RESET ROLE;
GRANT CREATE ON SCHEMA public TO gis_owner;
SET LOCAL ROLE gis_owner;
CREATE OR REPLACE FUNCTION public.gis_command(p_actor uuid,p_request_id uuid,p_operation text,p_payload jsonb DEFAULT '{}',p_backend_sandbox boolean DEFAULT false)
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,gis
AS $f$ SELECT gis.command(p_actor,p_request_id,p_operation,p_payload,p_backend_sandbox) $f$;
CREATE OR REPLACE FUNCTION public.gis_read(p_actor uuid,p_kind text,p_payload jsonb DEFAULT '{}')
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,gis
AS $f$ SELECT gis.read(p_actor,p_kind,p_payload) $f$;
DELETE FROM gis.schema_migrations WHERE version=58;
RESET ROLE;
REVOKE CREATE ON SCHEMA public FROM gis_owner;
NOTIFY pgrst,'reload schema';

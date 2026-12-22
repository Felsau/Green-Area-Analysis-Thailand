-- State that 058 may change, as one row per object, into pg_temp.snap058 under the label t.label.
-- Used by the probe to prove that the way back restores exactly what was there before 058.
CREATE TEMP TABLE IF NOT EXISTS snap058(label text,kind text,name text,value text) ON COMMIT DROP;
GRANT SELECT,INSERT ON snap058 TO gis_owner;
INSERT INTO snap058
 SELECT current_setting('t.label'),'function',p.oid::regprocedure::text,md5(pg_get_functiondef(p.oid))||' '||r.rolname||' '||COALESCE((SELECT string_agg(x::text,',' ORDER BY x::text) FROM unnest(p.proacl) x),'default')
 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_roles r ON r.oid=p.proowner WHERE n.nspname IN ('gis','public') AND p.prokind='f'
 UNION ALL SELECT current_setting('t.label'),'constraint',conrelid::regclass||' '||conname,pg_get_constraintdef(oid) FROM pg_constraint
  WHERE conrelid IN ('public.profiles'::regclass,'gis.officers'::regclass)
 UNION ALL SELECT current_setting('t.label'),'trigger',tgrelid::regclass||' '||tgname,pg_get_triggerdef(oid) FROM pg_trigger
  WHERE tgrelid IN ('public.profiles'::regclass,'gis.officers'::regclass) AND NOT tgisinternal
 UNION ALL SELECT current_setting('t.label'),'acl',c.oid::regclass::text,COALESCE((SELECT string_agg(x::text,',' ORDER BY x::text) FROM unnest(c.relacl) x),'default') FROM pg_class c
  WHERE c.oid IN ('public.profiles'::regclass,'gis.officers'::regclass)
 UNION ALL SELECT current_setting('t.label'),'schema_acl',nspname,COALESCE((SELECT string_agg(x::text,',' ORDER BY x::text) FROM unnest(nspacl) x),'default') FROM pg_namespace WHERE nspname IN ('public','gis')
 UNION ALL SELECT current_setting('t.label'),'role',id::text,role FROM public.profiles;
SET LOCAL ROLE gis_owner;
INSERT INTO pg_temp.snap058 SELECT current_setting('t.label'),'officer',user_id::text,granted_by::text||' '||created_at::text FROM gis.officers
 UNION ALL SELECT current_setting('t.label'),'ledger',version::text,sha256 FROM gis.schema_migrations;
RESET ROLE;

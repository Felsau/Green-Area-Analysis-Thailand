"""Read-only questions to the local T0 through the attested operator. Prints counts, never ids or e-mails.

Usage: python -B t0_read.py <clone> <T0 runtime>
"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('gee_dashboard_local', Path(sys.argv[1]) / 'dev/gis_local/gee_dashboard_local.py')
d = importlib.util.module_from_spec(spec); sys.modules[spec.name] = d; spec.loader.exec_module(d)
local = d.DashboardLocal(Path(sys.argv[2])); local.proof(allow=(57, 58))
for db in d.DATABASES:
    print(db, json.dumps(local.sql("""SELECT jsonb_build_object(
 'ledger_top',(SELECT max(version) FROM gis.schema_migrations),
 'profiles',(SELECT jsonb_object_agg(role,n) FROM (SELECT role,count(*) n FROM public.profiles GROUP BY 1) x),
 'officers',(SELECT count(*) FROM gis.officers),
 'officers_by_role',(SELECT jsonb_object_agg(role,n) FROM (SELECT p.role,count(*) n FROM gis.officers o JOIN public.profiles p ON p.id=o.user_id GROUP BY 1) x),
 'busy_jobs',(SELECT count(*) FROM gis.jobs WHERE state IN ('queued','running')))""", db, read_only=True)))
    con = "SELECT jsonb_agg(conname||' '||pg_get_constraintdef(oid)) FROM pg_constraint WHERE conrelid='public.profiles'::regclass AND contype='c'"
    print('  checks', json.dumps(local.sql(con, db, read_only=True)), 'owner', local.sql("SELECT to_jsonb(tableowner) FROM pg_tables WHERE schemaname='public' AND tablename='profiles'", db, read_only=True))

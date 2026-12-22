"""Operator for migration 058 (GIS officer rights from profiles.role) on the local T0.

  probe     058 + lifecycle + the way back on both local databases, always rolled back; the ledger stays at 57.
  migrate   058 for real, only after a matching probe and an approval file you write.
  rollback  the way back for real, only with its own approval file; the ledger returns to 57.
  proof     read-only ledger and gate check.

The way back is not a migration, so its SQL is given with --rollback-sql (kept with the C36 evidence).
Uses the attested local operator from gee_dashboard_local for runtime proof and SQL transport.
Nothing here reaches Google or Cloud. Output (counts only, no accounts): <runtime root>/upload-058/.
"""
import argparse
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('upload_058_dashboard', HERE / 'gee_dashboard_local.py')
d = importlib.util.module_from_spec(spec); sys.modules[spec.name] = d; spec.loader.exec_module(d)
MIGRATION = d.REPO / 'green-area-backend/migrations/058_gis_officer_role.sql'
LIFECYCLE = HERE / 'upload_058_lifecycle.sql'
SNAPSHOT = HERE / 'upload_058_snapshot.sql'
WAY_BACK_CHECKS = HERE / 'upload_058_way_back.sql'
APPROVAL = 'local_apply_058_after_rollback_probe'
ROLLBACK_APPROVAL = 'local_rollback_058'
COUNTS = """SELECT jsonb_build_object('ledger_top',(SELECT max(version) FROM gis.schema_migrations),
 'officers_rows',(SELECT count(*) FROM gis.officers),
 'officers_rows_with_role_user',(SELECT count(*) FROM gis.officers o JOIN public.profiles p ON p.id=o.user_id WHERE p.role='user'),
 'role_user',(SELECT count(*) FROM public.profiles WHERE role='user'),
 'role_gis_officer',(SELECT count(*) FROM public.profiles WHERE role='gis_officer'),
 'role_admin',(SELECT count(*) FROM public.profiles WHERE role='admin'))"""
COMPARE = """DO $t$ DECLARE diff text; BEGIN
 SELECT string_agg(DISTINCT kind||' '||CASE WHEN kind IN ('role','officer') THEN '(account)' ELSE name END,', ') INTO diff FROM (
  (SELECT kind,name,value FROM pg_temp.snap058 WHERE label='before' EXCEPT SELECT kind,name,value FROM pg_temp.snap058 WHERE label='after')
  UNION ALL
  (SELECT kind,name,value FROM pg_temp.snap058 WHERE label='after' EXCEPT SELECT kind,name,value FROM pg_temp.snap058 WHERE label='before')) x;
 IF diff IS NOT NULL OR (SELECT count(*) FROM pg_temp.snap058 WHERE label='before')<200 THEN RAISE EXCEPTION 'T_BACK_NOT_IDENTICAL %',diff; END IF;
END $t$;"""


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text(path):
    return Path(path).read_text(encoding='utf-8')


class OfficerRoleLocal(d.DashboardLocal):
    def __init__(self, root):
        super().__init__(root)
        self.output = self.db.runtime.root / 'upload-058'
        self.output.mkdir(exist_ok=True)

    def _begin(self):
        q = d._t1().literal
        return ("BEGIN;SET LOCAL lock_timeout='5s';SET LOCAL statement_timeout='60s';"
            "SELECT set_config('gis.runtime_instance'," + q(self.db.instance) + ",true);"
            "SELECT set_config('gis.baseline_fingerprint'," + q(d._t1().legacy_fingerprint()) + ",true);")

    def _apply(self):
        return (text(MIGRATION) + "\nSET LOCAL ROLE gis_owner;INSERT INTO gis.schema_migrations(version,sha256) VALUES(58,"
            + d._t1().literal(digest(MIGRATION)) + ");RESET ROLE;\n")

    def _people(self, db):
        """One account of each kind for the probe. The ids go to psql over stdin only."""
        people = self.sql("SELECT jsonb_build_object('officer',(SELECT o.user_id FROM gis.officers o JOIN public.profiles p ON p.id=o.user_id"
            " WHERE p.role='user' ORDER BY o.user_id LIMIT 1),"
            "'plain',(SELECT id FROM public.profiles WHERE role='user' AND id NOT IN (SELECT user_id FROM gis.officers) ORDER BY id LIMIT 1),"
            "'admin',(SELECT id FROM public.profiles WHERE role='admin' ORDER BY id LIMIT 1),"
            "'before',(SELECT count(*) FROM gis.officers o JOIN public.profiles p ON p.id=o.user_id WHERE p.role='user'),"
            "'busy',(SELECT count(*) FROM gis.jobs WHERE state IN ('queued','running')))", db, read_only=True)
        if not people['officer'] or not people['plain'] or not people['admin']:
            raise RuntimeError('LOCAL_SYNTHETIC_USERS_REQUIRED')
        if people['busy']:
            raise RuntimeError('UPLOAD_058_PROBE_REQUIRES_IDLE_QUEUE')
        q = d._t1().literal
        return ''.join(f"SELECT set_config('t.{key}',{q(str(people[key]))},true);" for key in ('officer', 'plain', 'admin', 'before'))

    def probe(self, rollback_sql):
        self.proof(allow=(57,))
        back, checks = text(rollback_sql), text(WAY_BACK_CHECKS)
        expect = "SELECT set_config('t.officer_expected','{}',true),set_config('t.plain_expected','{}',true);"
        results = {}
        for db in d.DATABASES:
            before = self.sql(COUNTS, db, read_only=True)
            self.db.transport(db, self._begin() + self._people(db)
                + "SELECT set_config('t.label','before',true);" + text(SNAPSHOT)
                + self._apply()
                + "SAVEPOINT lifecycle;" + text(LIFECYCLE) + "\nSET CONSTRAINTS ALL IMMEDIATE;ROLLBACK TO lifecycle;"
                # An admin moved one person each way after 058: the way back follows the roles as they are now.
                + "SAVEPOINT changed;UPDATE public.profiles SET role='user' WHERE id=current_setting('t.officer')::uuid;"
                + "UPDATE public.profiles SET role='gis_officer' WHERE id=current_setting('t.plain')::uuid;"
                + back + expect.format('false', 'true') + checks + "ROLLBACK TO changed;"
                + back + "SELECT set_config('t.label','after',true);" + text(SNAPSHOT) + COMPARE
                + expect.format('true', 'false') + checks + "SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;")
            after = self.sql(COUNTS, db, read_only=True)
            if after != before:
                raise RuntimeError('PROBE_LEFT_A_CHANGE')
            results[db] = {'result': 'rolled_back_lifecycle', 'before': before, 'after': after}
        self.proof(allow=(57,))
        return self._record('probe.json', results, rollback_sha256=digest(rollback_sql))

    def _record(self, name, results, **extra):
        record = {'sha256': digest(MIGRATION), 'lifecycle_sha256': digest(LIFECYCLE), 'runtime_instance': self.db.instance,
            **extra, 'databases': results}
        (self.output / name).write_text(json.dumps(record, indent=2), encoding='utf-8')
        return {k: v for k, v in record.items() if k != 'runtime_instance'}

    def migrate(self, approval):
        sha = digest(MIGRATION)
        if json.loads(text(approval)) != {'approval': APPROVAL, 'migration_sha256': sha}:
            raise RuntimeError('MIGRATION_058_APPROVAL_REQUIRED')
        probe = json.loads(text(self.output / 'probe.json'))
        if (probe.get('sha256') != sha or probe.get('lifecycle_sha256') != digest(LIFECYCLE)
                or probe.get('runtime_instance') != self.db.instance
                or {db: v.get('result') for db, v in probe.get('databases', {}).items()} != {db: 'rolled_back_lifecycle' for db in d.DATABASES}):
            raise RuntimeError('MIGRATION_058_PROBE_REQUIRED')
        self.proof(allow=(57, 58))
        results = {}
        for db in d.DATABASES:
            before = self.sql(COUNTS, db, read_only=True)
            if before['ledger_top'] == 58:
                results[db] = {'result': 'already_applied', 'after': before}
                continue
            self.db.transport(db, self._begin() + self._apply() + "COMMIT;")
            results[db] = {'result': 'applied', 'before': before, 'after': self.sql(COUNTS, db, read_only=True)}
        self.proof(allow=(58,))
        return self._record('migration-058.json', results)

    def rollback(self, approval, rollback_sql):
        sha = digest(rollback_sql)
        if json.loads(text(approval)) != {'approval': ROLLBACK_APPROVAL, 'rollback_sha256': sha}:
            raise RuntimeError('ROLLBACK_058_APPROVAL_REQUIRED')
        self.proof(allow=(57, 58))
        results = {}
        for db in d.DATABASES:
            before = self.sql(COUNTS, db, read_only=True)
            if before['ledger_top'] == 57:
                results[db] = {'result': 'not_applied', 'after': before}
                continue
            self.db.transport(db, self._begin() + text(rollback_sql) + "COMMIT;")
            results[db] = {'result': 'rolled_back', 'before': before, 'after': self.sql(COUNTS, db, read_only=True)}
        self.proof(allow=(57,))
        return self._record('rollback-058.json', results, rollback_sha256=sha)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('proof', 'probe', 'migrate', 'rollback'))
    parser.add_argument('--runtime-dir', type=Path, required=True)
    parser.add_argument('--approval', type=Path)
    parser.add_argument('--rollback-sql', type=Path)
    args = parser.parse_args()
    if args.action in ('probe', 'rollback') and args.rollback_sql is None:
        parser.error('--rollback-sql is required')
    if args.action in ('migrate', 'rollback') and args.approval is None:
        parser.error('--approval is required')
    for name in ('httpx', 'httpcore', 'postgrest', 'supabase_auth', 'gotrue'):
        logging.getLogger(name).setLevel(logging.CRITICAL)
    local = OfficerRoleLocal(args.runtime_dir)
    if args.action == 'proof':
        value = local.proof(allow=(57, 58))
    elif args.action == 'probe':
        value = local.probe(args.rollback_sql)
    elif args.action == 'migrate':
        value = local.migrate(args.approval)
    else:
        value = local.rollback(args.approval, args.rollback_sql)
    print(json.dumps(value))

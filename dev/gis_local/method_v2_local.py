"""Operator for migrations 053 (method legacy-v2) and 054 (processing manifests legacy-v2) on the local T0.

  probe    --version 53|54: the migration + a rolled-back lifecycle on both local databases; the ledger
           does not move.
  migrate  --version 53|54 --approval FILE: the migration for real, only after a matching probe and an
           approval file you write that names the exact migration SHA256.
  proof    read-only ledger and gate check (ledger 027..052, ..053 or ..054).

053 lifecycle: gis.gee_live_method equals gis_worker.gee_contracts.method_for(product, month) under
method_registry.LEGACY_V2 for every product and month, and a new mock case is accepted for legacy-v2 and
refused for legacy-v1. 054 lifecycle: one offline-synthetic and one gee_dashboard job are recorded with v1
labels BEFORE 054 runs in the same transaction; after it, new manifests carry the v2 labels and identity of
processing_provider.source_spec(..., LEGACY_V2), a new v1-labelled manifest is refused with
GIS_PROCESSING_METHOD_V1_REJECT_ONLY, and the recorded jobs are still claimed and completed under the
deferred catalog check. Every expected value comes from the Python registry, not from the SQL under test.

Uses the attested local operator from gee_dashboard_local for runtime proof and SQL transport. Nothing here
reaches Google or Cloud. Output: <runtime root>/method-053/ or <runtime root>/manifest-054/.
"""
import argparse
from copy import deepcopy
from datetime import date
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import sys
from uuid import uuid4

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('method_v2_dashboard', HERE / 'gee_dashboard_local.py')
d = importlib.util.module_from_spec(spec); sys.modules[spec.name] = d; spec.loader.exec_module(d)
sys.path.insert(0, str(d.REPO / 'green-area-backend'))
from gis_worker import method_registry as methods  # noqa: E402
from gis_worker import processing_provider as provider  # noqa: E402
from gis_worker.gee_adapter import LegacyBindings, LegacyReturn, SafeComputeAdapter  # noqa: E402
from gis_worker.gee_contracts import LiveRequest, Observation, Statistics, geometry_digest, method_for  # noqa: E402
from gis_worker.gee_mock_queue import mock_case  # noqa: E402

MIGRATIONS = d.REPO / 'green-area-backend/migrations'
STEPS = {
    53: {'migration': MIGRATIONS / '053_gis_method_legacy_v2.sql', 'before': None,
         'lifecycle': HERE / 'method_053_lifecycle.sql', 'approval': 'local_apply_053_after_rollback_probe',
         'output': 'method-053', 'error': 'MIGRATION_053'},
    54: {'migration': MIGRATIONS / '054_gis_processing_manifest_legacy_v2.sql', 'before': HERE / 'manifest_054_before.sql',
         'lifecycle': HERE / 'manifest_054_lifecycle.sql', 'approval': 'local_apply_054_after_rollback_probe',
         'output': 'manifest-054', 'error': 'MIGRATION_054'},
}
GEOMETRY = {'type': 'Polygon', 'coordinates': [[[100, 13], [101, 13], [101, 14], [100, 13]]]}
MOCK_PROVINCE = 'Bangkok Metropolis'  # the province the 043 mock checks use; seeded by migration 006


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def lifecycle_digest(step):
    """One digest over the SQL the probe runs around the migration (before-part, if any, then lifecycle)."""
    return hashlib.sha256(b''.join(Path(p).read_bytes() for p in (step['before'], step['lifecycle']) if p)).hexdigest()


def approval_problem(value, version, sha):
    """None only for exactly {"approval": "local_apply_0NN_after_rollback_probe", "migration_sha256": sha}."""
    step = STEPS[version]
    return None if value == {'approval': step['approval'], 'migration_sha256': sha} else step['error'] + '_APPROVAL_REQUIRED'


def probe_problem(probe, version, sha, instance):
    step = STEPS[version]
    if (not isinstance(probe, dict) or probe.get('version') != version or probe.get('sha256') != sha
            or probe.get('lifecycle_sha256') != lifecycle_digest(step) or probe.get('runtime_instance') != instance
            or probe.get('databases') != {db: 'rolled_back_lifecycle' for db in d.DATABASES}):
        return step['error'] + '_PROBE_REQUIRED'
    return None


def python_methods():
    """Every product/month Method document new work uses (CURRENT = legacy-v2), keyed 'product:month'."""
    if methods.CURRENT is not methods.LEGACY_V2:
        raise RuntimeError('METHOD_V2_NOT_CURRENT')
    docs = {f'{product}:{month}': method_for(product, month).model_dump(mode='json')
            for product in ('ndvi', 'lst') for month in range(13)}
    if any(not doc['version'].endswith('-legacy-v2') for doc in docs.values()):
        raise RuntimeError('METHOD_V2_NOT_CURRENT')
    return docs


def python_labels():
    """Manifest labels and identity of each approved method, from processing_provider.source_spec."""
    result = {}
    for defn in (methods.LEGACY_V1, methods.LEGACY_V2):
        specs = {metric: provider.source_spec(metric, 'standard', defn) for metric in ('ndvi', 'lst')}
        if specs['ndvi']['legacy_pipeline_sha256'] != specs['lst']['legacy_pipeline_sha256']:
            raise RuntimeError('METHOD_IDENTITY_SPLIT')
        result[defn.method_id] = {'ndvi': specs['ndvi']['cloud_mask'], 'lst': specs['lst']['cloud_mask'],
                                  'identity': specs['ndvi']['legacy_pipeline_sha256']}
    return result


def mock_cases(product='ndvi', month=0):
    """A legacy-v2 mock case validated by gee_mock_queue.mock_case, and the same case naming legacy-v1."""
    run = uuid4().hex[:12]
    method = method_for(product, month)
    request = LiveRequest(request_id=uuid4(), input_revision=1, product=product,
        boundary={'province': MOCK_PROVINCE, 'boundary_version': 't053-mock-' + run, 'geometry_sha256': geometry_digest(GEOMETRY)},
        period={'year': 2025, 'month': month, 'start': date(2025, month or 1, 1),
                'end_exclusive': date(2026, 1, 1) if month in (0, 12) else date(2025, month + 1, 1)},
        method_version=method.version)
    stats = Statistics(mean=0.25, min=0.2, max=0.3) if product == 'ndvi' else Statistics(mean=30.0, min=20.0, max=40.0)
    obs = Observation(request_hash=request.request_hash(), geometry_sha256=request.boundary.geometry_sha256,
        product=product, method_version=method.version, period=request.period, collections=method.collections,
        scenes=({'collection': method.collections[0], 'image_id': method.collections[0] + '/T053_MOCK', 'acquired': request.period.start},),
        observations_complete=True, valid_pixels=2, raw_statistics=stats)
    if month:
        payload = [{'month_num': n, 'image_count': 1 if n == month else 0, product: stats.mean if n == month else None} for n in range(1, 13)]
    elif product == 'ndvi':
        payload = {'ndvi_mean': stats.mean, 'ndvi_min': stats.min, 'ndvi_max': stats.max}
    else:
        payload = (stats.mean, stats.min, stats.max)
    fn = lambda *_: LegacyReturn(payload, obs)  # noqa: E731
    output = SafeComputeAdapter(LegacyBindings(fn, fn, fn, fn), as_of=date(2026, 1, 1)).compute(
        request, GEOMETRY, expected_request_hash=request.request_hash())
    v2 = mock_case(request, GEOMETRY, output)
    v1 = deepcopy(v2)
    old = method_for(product, month, 'legacy-v1').model_dump(mode='json')
    v1['request']['method_version'] = old['version']
    v1['output']['content']['method'] = old
    return v2, v1


def settings(version):
    """Caller-side settings for the lifecycle SQL (all values are synthetic or come from the repository)."""
    q = d._t1().literal
    if version == 53:
        v2, v1 = mock_cases()
        values = {'t.methods': python_methods(), 't.case_v2': v2, 't.case_v1': v1}
    else:
        values = {'t.labels': python_labels()}
    return ''.join("SELECT set_config(" + q(name) + "," + q(json.dumps(value, separators=(',', ':'))) + ",true);"
                   for name, value in values.items())


def body(version, *, probe, instance, fingerprint, prelude=''):
    """The single transaction sent to one database: BEGIN .. migration + ledger row .. COMMIT or ROLLBACK."""
    step, q = STEPS[version], d._t1().literal
    sha = digest(step['migration'])
    text = "BEGIN;SET LOCAL lock_timeout='5s';SET LOCAL statement_timeout='60s';"
    text += "SELECT set_config('gis.runtime_instance'," + q(instance) + ",true);"
    text += "SELECT set_config('gis.baseline_fingerprint'," + q(fingerprint) + ",true);"
    if probe:
        text += prelude + settings(version)
        if step['before']:
            text += Path(step['before']).read_text(encoding='utf-8') + "\nRESET ROLE;"
    text += Path(step['migration']).read_text(encoding='utf-8')
    text += ("\nSET LOCAL ROLE gis_owner;INSERT INTO gis.schema_migrations(version,sha256) VALUES("
             + str(version) + "," + q(sha) + ");RESET ROLE;")
    if probe:
        text += Path(step['lifecycle']).read_text(encoding='utf-8') + "\nSET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;"
    else:
        text += "COMMIT;"
    return text


class MethodV2Local(d.DashboardLocal):
    def __init__(self, root, version):
        if version not in STEPS:
            raise RuntimeError('MIGRATION_VERSION_UNSUPPORTED')
        super().__init__(root)
        self.version = version
        self.step = STEPS[version]
        self.output = self.db.runtime.root / self.step['output']
        self.output.mkdir(exist_ok=True)

    def run(self, *, probe):
        v = self.version
        self.proof(allow=(v - 1,) if probe else (v - 1, v))
        sha = digest(self.step['migration'])
        prior = {db: self.sql('SELECT to_jsonb(sha256) FROM gis.schema_migrations WHERE version=' + str(v), db, read_only=True)
            for db in d.DATABASES}
        if any(old is not None and old != sha for old in prior.values()):
            raise RuntimeError('APPLIED_CHECKSUM_DRIFT_FORWARD_MIGRATION_REQUIRED')
        results = {}
        for db, old in prior.items():
            if old is not None:
                results[db] = 'already_applied'
                continue
            self.db.proof(db, stage='gis')
            prelude = self._prelude(db) if probe and v == 54 else ''
            self.db.transport(db, body(v, probe=probe, instance=self.db.instance,
                fingerprint=d._t1().legacy_fingerprint(), prelude=prelude))
            results[db] = 'rolled_back_lifecycle' if probe else 'applied'
        record = {'version': v, 'sha256': sha, 'lifecycle_sha256': lifecycle_digest(self.step),
            'runtime_instance': self.db.instance, 'databases': results}
        name = 'probe.json' if probe else 'migration-%03d.json' % v
        (self.output / name).write_text(json.dumps(record, indent=2), encoding='utf-8')
        return record

    def migrate_version(self, approval):
        sha = digest(self.step['migration'])
        problem = approval_problem(json.loads(Path(approval).read_text(encoding='utf-8')), self.version, sha)
        if problem:
            raise RuntimeError(problem)
        path = self.output / 'probe.json'
        problem = probe_problem(json.loads(path.read_text(encoding='utf-8')) if path.exists() else None,
                                self.version, sha, self.db.instance)
        if problem:
            raise RuntimeError(problem)
        return self.run(probe=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('proof', 'probe', 'migrate'))
    parser.add_argument('--version', type=int, choices=sorted(STEPS), required=True)
    parser.add_argument('--runtime-dir', type=Path, required=True)
    parser.add_argument('--approval', type=Path)
    args = parser.parse_args()
    for name in ('httpx', 'httpcore', 'postgrest', 'supabase_auth', 'gotrue'):
        logging.getLogger(name).setLevel(logging.CRITICAL)
    local = MethodV2Local(args.runtime_dir, args.version)
    if args.action == 'proof':
        value = local.proof(allow=(args.version - 1, args.version))
    elif args.action == 'probe':
        value = local.run(probe=True)
    else:
        if args.approval is None:
            parser.error('--approval is required for migrate')
        value = local.migrate_version(args.approval)
    print(json.dumps(value))

"""No Docker/DB calls: the 053/054 operator, its lifecycle SQL and its approval files."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

import pytest

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('test_method_v2_operator', HERE / 'method_v2_local.py')
m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; spec.loader.exec_module(m)
SQL = {53: m.STEPS[53]['migration'], 54: m.STEPS[54]['migration']}


def sha(version):
    return hashlib.sha256(SQL[version].read_bytes()).hexdigest()


def test_steps_name_the_two_forward_migrations_and_their_lifecycles():
    assert sorted(m.STEPS) == [53, 54]
    assert SQL[53].name == '053_gis_method_legacy_v2.sql' and SQL[54].name == '054_gis_processing_manifest_legacy_v2.sql'
    for step in m.STEPS.values():
        assert step['lifecycle'].is_file() and (step['before'] is None or step['before'].is_file())
    assert len({s['approval'] for s in m.STEPS.values()}) == len({s['output'] for s in m.STEPS.values()}) == 2


@pytest.mark.parametrize('version', [53, 54])
def test_approval_must_name_exactly_this_migration_and_its_sha(version):
    good = {'approval': f'local_apply_0{version}_after_rollback_probe', 'migration_sha256': sha(version)}
    assert m.approval_problem(good, version, sha(version)) is None
    other = 54 if version == 53 else 53
    for bad in (good | {'migration_sha256': '0' * 64}, good | {'approval': f'local_apply_0{other}_after_rollback_probe'},
                good | {'extra': 1}, {'approval': good['approval']}, [good], None, json.dumps(good)):
        assert m.approval_problem(bad, version, sha(version)) == f'MIGRATION_0{version}_APPROVAL_REQUIRED'
    assert m.approval_problem(good, other, sha(version)) is not None


@pytest.mark.parametrize('version', [53, 54])
def test_committed_approval_files_match_the_current_migration_files(version):
    name = {53: 'method-053-approval.json', 54: 'manifest-054-approval.json'}[version]
    value = json.loads((HERE / 't0-rebuild' / name).read_text(encoding='utf-8'))
    assert m.approval_problem(value, version, sha(version)) is None


@pytest.mark.parametrize('version', [53, 54])
def test_migrate_needs_a_matching_rolled_back_probe_on_both_databases(version):
    good = {'version': version, 'sha256': sha(version), 'lifecycle_sha256': m.lifecycle_digest(m.STEPS[version]),
            'runtime_instance': 'inst', 'databases': {db: 'rolled_back_lifecycle' for db in m.d.DATABASES}}
    assert m.probe_problem(good, version, sha(version), 'inst') is None
    one_db = dict(good['databases']); one_db.pop(next(iter(one_db)))
    for bad in (None, good | {'version': 107 - version}, good | {'sha256': '0' * 64}, good | {'lifecycle_sha256': '0' * 64},
                good | {'databases': one_db}, good | {'databases': {db: 'applied' for db in m.d.DATABASES}}):
        assert m.probe_problem(bad, version, sha(version), 'inst') == f'MIGRATION_0{version}_PROBE_REQUIRED'
    assert m.probe_problem(good, version, sha(version), 'other-instance') is not None


def test_python_methods_are_the_v2_documents_bound_by_053():
    docs = m.python_methods()
    assert len(docs) == 26 and all(doc['version'].endswith('-legacy-v2') for doc in docs.values())
    text = SQL[53].read_text(encoding='utf-8')
    sql = {doc['version']: doc for doc in map(json.loads, re.findall(r"'(\{\"version\".*?\})'::jsonb", text))}
    assert set(sql) == {doc['version'] for doc in docs.values()}
    for key, doc in docs.items():
        assert sql[doc['version']] == doc, key


def test_python_labels_are_the_054_labels_and_differ_per_method():
    labels = m.python_labels()
    text = SQL[54].read_text(encoding='utf-8')
    for method, values in labels.items():
        assert f"WHEN '{method}' THEN jsonb_build_object('cloud_mask',CASE WHEN p_metric='ndvi' THEN '{values['ndvi']}' ELSE '{values['lst']}' END" in text
        assert json.dumps(values['identity'], separators=(',', ':')) in text
    assert labels['legacy-v1']['lst'] == 'landsat-qa-bits3-4-scene40' and labels['legacy-v2']['lst'] == 'landsat-qa-bits1-2-3-4-scene40'


def test_mock_cases_differ_only_in_the_method():
    v2, v1 = m.mock_cases()
    assert v2['request']['method_version'] == 'ndvi-annual-legacy-v2' and v1['request']['method_version'] == 'ndvi-annual-legacy-v1'
    assert v2['output']['content']['method']['version'] == 'ndvi-annual-legacy-v2'
    assert v1['output']['content']['method']['version'] == 'ndvi-annual-legacy-v1'
    assert v2['request']['boundary']['province'] == m.MOCK_PROVINCE
    strip = lambda case: {**case, 'request': {k: v for k, v in case['request'].items() if k != 'method_version'},  # noqa: E731
                          'output': {**case['output'], 'content': {k: v for k, v in case['output']['content'].items() if k != 'method'}}}
    assert strip(v1) == strip(v2)
    assert v2['request_sha256'] == hashlib.sha256(v2['request_canonical'].encode()).hexdigest()


@pytest.mark.parametrize('version', [53, 54])
def test_probe_body_runs_migration_ledger_and_lifecycle_then_rolls_back(version):
    step = m.STEPS[version]
    text = m.body(version, probe=True, instance='inst', fingerprint='fp', prelude='SELECT 1;')
    migration = SQL[version].read_text(encoding='utf-8')
    ledger = f"INSERT INTO gis.schema_migrations(version,sha256) VALUES({version},'{sha(version)}')"
    lifecycle = step['lifecycle'].read_text(encoding='utf-8')
    assert text.startswith('BEGIN;') and text.endswith('ROLLBACK;') and 'COMMIT' not in text
    assert text.count(ledger) == 1 and text.index(migration) < text.index(ledger) < text.index(lifecycle)
    assert "set_config('gis.runtime_instance','inst',true)" in text and "set_config('gis.baseline_fingerprint','fp',true)" in text
    if step['before']:
        before = step['before'].read_text(encoding='utf-8')
        assert text.index('SELECT 1;') < text.index(before) < text.index(migration)
    else:
        assert "set_config('t.methods'" in text and "set_config('t.case_v1'" in text


@pytest.mark.parametrize('version', [53, 54])
def test_migrate_body_is_migration_plus_ledger_in_one_committed_transaction(version):
    step = m.STEPS[version]
    text = m.body(version, probe=False, instance='inst', fingerprint='fp', prelude='SELECT 1;')
    assert text.startswith('BEGIN;') and text.endswith('COMMIT;') and 'ROLLBACK' not in text
    assert "set_config('t." not in text and 'SELECT 1;' not in text
    assert step['lifecycle'].read_text(encoding='utf-8') not in text
    assert step['before'] is None or step['before'].read_text(encoding='utf-8') not in text
    assert text.count('INSERT INTO gis.schema_migrations') == 1


def test_lifecycle_sql_leaves_the_transaction_to_the_runner_and_the_before_part_predates_054():
    files = [m.STEPS[53]['lifecycle'], m.STEPS[54]['before'], m.STEPS[54]['lifecycle']]
    for path in files:
        raw = path.read_bytes()
        assert b'\r' not in raw
        code = ' '.join(line for line in raw.decode('utf-8').splitlines() if not line.lstrip().startswith('--'))
        assert not re.search(r'\b(BEGIN|COMMIT|ROLLBACK)\s*;', code.replace('BEGIN PERFORM', '').replace('BEGIN INSERT', ''))
        assert not any(line.lstrip().startswith('\\') for line in raw.decode('utf-8').splitlines())
    before = m.STEPS[54]['before'].read_text(encoding='utf-8')
    assert 'u054_' not in before and 'gis.processing_command' in before
    life = m.STEPS[54]['lifecycle'].read_text(encoding='utf-8')
    assert 'GIS_PROCESSING_METHOD_V1_REJECT_ONLY' in life and 'LIFECYCLE_054_PASS' in life
    assert 'LIFECYCLE_053_PASS' in m.STEPS[53]['lifecycle'].read_text(encoding='utf-8')


def test_dashboard_worker_accepts_the_ledger_after_053_and_054():
    text = (HERE / 'gee_dashboard_local.py').read_text(encoding='utf-8')
    assert 'self.proof(allow=(48, 49, 50, 51, 52, 53, 54))' in text

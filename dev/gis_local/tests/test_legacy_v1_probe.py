"""No Docker/DB calls: the historical 044-047 probes build Live inputs the 044 SQL validator accepts."""
from datetime import date
import importlib.util
import json
from pathlib import Path
import re
import sys

import pytest

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('test_legacy_v1_probe_wrapper', HERE / 'legacy_v1_probe.py')
w = importlib.util.module_from_spec(spec); sys.modules[spec.name] = w; spec.loader.exec_module(w)
sys.path.insert(0, str(w.REPO / 'green-area-backend'))
sys.path.insert(0, str(HERE))
from gis_worker import gee_contracts, method_registry  # noqa: E402
from gis_worker.gee_live_bridge import InjectedBridge  # noqa: E402
from gis_worker.gee_live_contracts import queue_report, registered_input  # noqa: E402
from gis_worker.gee_live_injected import InjectedSDK, InjectedTransport, fixture  # noqa: E402


def sql_methods(name):
    text = (w.REPO / 'green-area-backend/migrations' / name).read_text(encoding='utf-8')
    return {doc['version']: doc for doc in map(json.loads, re.findall(r"'(\{\"version\".*?\})'::jsonb", text))}


def live_input(product, month):
    request, geometry, raw = fixture('t' + product + str(month), product=product, month=month)
    value = registered_input(request, geometry)
    output = InjectedBridge(sdk=InjectedSDK(), transport=InjectedTransport(raw), authorization=lambda: request.project,
                            as_of=date(2026, 1, 1)).compute(request, geometry)
    report = queue_report({'input_hash': '0' * 64, 'input_revision': 1, 'semantic_request_sha256': request.request_hash()}, output)
    return value, report


def test_root_cause_default_inputs_carry_the_v2_method_that_044_refuses():
    value, _ = live_input('ndvi', 0)
    assert value['method'] == sql_methods('053_gis_method_legacy_v2.sql')['ndvi-annual-legacy-v2']
    assert value['method'] not in sql_methods('044_gis_live_foundation.sql').values()


@pytest.mark.parametrize('product,month', [('ndvi', 0), ('ndvi', 2), ('lst', 0), ('lst', 2)])
def test_inside_the_wrapper_inputs_and_reports_use_exactly_the_044_method(product, month):
    v1 = sql_methods('044_gis_live_foundation.sql')
    with w.legacy_v1() as defn:
        assert defn is method_registry.LEGACY_V1
        value, report = live_input(product, month)
    version = f'{product}-{"annual" if month == 0 else "monthly"}-legacy-v1'
    assert value['method'] == v1[version] and value['request']['method_version'] == version
    assert json.loads(value['request_canonical'])['method'] == v1[version]
    assert report['valid'] is True and report['output']['content']['request']['method_version'] == version
    assert 'legacy-v2' not in json.dumps(report) and 'legacy-v2' not in json.dumps(value)


def test_the_binding_is_restored_after_the_block_even_on_error():
    with pytest.raises(ValueError):
        with w.legacy_v1():
            raise ValueError('boom')
    assert gee_contracts.CURRENT is method_registry.CURRENT is method_registry.LEGACY_V2
    assert gee_contracts.method_for('lst', 3).version == 'lst-monthly-legacy-v2'


def test_genuine_probe_sample_is_v1_inside_the_wrapper():
    checks = pytest.importorskip('gee_genuine_checks')
    with w.legacy_v1():
        value, _, out = checks.sample()
        output = out.model_dump_json()  # serialized inside the block, as the operator does
    assert value['method'] == sql_methods('044_gis_live_foundation.sql')['ndvi-monthly-legacy-v1']
    assert 'ndvi-monthly-legacy-v1' in output and 'legacy-v2' not in output


def test_transport_probe_sample_is_v1_inside_the_wrapper():
    checks = pytest.importorskip('gee_transport_checks')
    with w.legacy_v1():
        req, geom, _, out = checks.sample()
        value = registered_input(req, geom)
        output = out.model_dump_json()  # serialized inside the block, as rollback_lifecycle does
    assert value['method'] == sql_methods('044_gis_live_foundation.sql')['ndvi-annual-legacy-v1']
    assert 'ndvi-annual-legacy-v1' in output and 'legacy-v2' not in output


@pytest.mark.parametrize('name,top', sorted(w.RUNNERS.items()))
def test_each_allowed_operator_accepts_only_ledgers_below_053(name, top):
    text = (HERE / name).read_text(encoding='utf-8')
    found = [int(n) - 1 for n in re.findall(r'range\(27, ?(\d+)\)', text)]
    assert found and max(found) == top < 53


@pytest.mark.parametrize('argv', [[], ['gee_dashboard_local.py', 'probe'], ['../x.py'], ['method_v2_local.py', 'probe']])
def test_only_the_historical_operators_can_be_wrapped(argv):
    with pytest.raises(SystemExit, match='LEGACY_V1_RUNNER_NOT_ALLOWED'):
        w.main(argv)

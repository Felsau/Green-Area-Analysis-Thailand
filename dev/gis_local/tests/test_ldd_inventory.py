"""The inventory tool must start where the Windows wrapper mounts it: /app/ldd_inventory.py."""
import importlib.util
from pathlib import Path, PurePosixPath
import sys

path = Path(__file__).resolve().parents[1] / 'ldd_inventory.py'
spec = importlib.util.spec_from_file_location('test_ldd_inventory_module', path)
m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; spec.loader.exec_module(m)


def test_a_file_mounted_directly_under_app_has_no_grandparent_to_look_in():
    assert m.source_roots(PurePosixPath('/app')) == [PurePosixPath('/app'), PurePosixPath('/')]


def test_the_repository_layout_still_finds_the_backend_folder():
    roots = m.source_roots(PurePosixPath('/repo/dev/gis_local'))
    assert roots[0] == PurePosixPath('/repo/dev/gis_local') and PurePosixPath('/repo/green-area-backend') in roots


def test_inventory_reads_the_outside_policy_from_057_not_a_constant():
    repo = Path(__file__).resolve().parents[3]
    sql = (repo / 'green-area-backend' / m.POLICY_SQL).read_text(encoding='utf-8')
    assert m.outside_policy([repo / 'green-area-backend']) == {'share_max': 0.01, 'min_m2': 10000.0}
    assert "jsonb_build_object('share_max',0.01,'min_m2',10000)" in sql
    source = path.read_text(encoding='utf-8')
    assert "'share_max': 0.01" not in source and "'min_m2': 10000" not in source


def test_the_wrapper_mounts_057_where_the_tool_looks():
    wrapper = (path.parent / 'run_ldd_inventory.ps1').read_text(encoding='utf-8')
    assert 'dst=/app/' + m.POLICY_SQL + ',readonly' in wrapper


def test_a_missing_057_stops_the_tool(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        m.outside_policy([tmp_path])

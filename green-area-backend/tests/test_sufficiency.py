"""GET /analysis/sufficiency — เกณฑ์ 3-30-300 รายจังหวัด อ่าน cache อย่างเดียว
รัน: cd green-area-backend && pytest tests/test_sufficiency.py -v
"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient


class _Query:
    """จำลอง query builder ของ supabase-py: จำชื่อตาราง คืนข้อมูลตามตารางตอน execute()"""
    def __init__(self, tables, name):
        self._tables, self._name = tables, name

    def __getattr__(self, _attr):  # select / eq / is_ ... → chain ต่อ
        return lambda *a, **k: self

    def execute(self):
        value = self._tables[self._name]
        if isinstance(value, Exception):
            raise value
        return SimpleNamespace(data=value)


def _fake_supa(tables):
    client = SimpleNamespace(table=lambda name: _Query(tables, name))
    return lambda fn, **kw: fn(client)


@pytest.fixture
def client(monkeypatch):
    import main
    from dependencies import require_user
    main.app.dependency_overrides[require_user] = lambda: {"id": "u", "email": "u@example.com"}
    yield TestClient(main.app), monkeypatch
    main.app.dependency_overrides.pop(require_user, None)


def _patch(monkeypatch, tables):
    import routers.maps.analysis.sufficiency as mod
    monkeypatch.setattr(mod, "supa_call", _fake_supa(tables))
    monkeypatch.setattr(mod, "CURRENT_CACHE_VERSION", 3)


def test_joins_canopy_with_latest_current_access_row(client):
    c, mp = client
    _patch(mp, {
        "ndvi_annual": [
            {"province": "B", "canopy": {"canopy_pct": 22.2}},
            {"province": "A", "canopy": {"canopy_pct": 41.0}},
            {"province": "C", "canopy": None},
        ],
        "access_300m": [
            {"province": "A", "district": None, "year": 2025, "pct_within": 90.0, "cache_version": 3},
            {"province": "A", "district": None, "year": 2026, "pct_within": 91.5, "cache_version": 3},
            # stale version ต้องไม่ถูกใช้
            {"province": "B", "district": None, "year": 2026, "pct_within": 99.0, "cache_version": 2},
        ],
    })
    r = c.get("/analysis/sufficiency?year=2025")
    assert r.status_code == 200
    d = r.json()
    assert d["year"] == 2025
    assert d["canopy_target_pct"] == 30.0
    assert d["access_distance_m"] == 300.0
    assert [x["province"] for x in d["data"]] == ["A", "B", "C"]
    by = {x["province"]: x for x in d["data"]}
    assert by["A"] == {"province": "A", "canopy_pct": 41.0, "access_pct": 91.5}
    assert by["B"]["access_pct"] is None
    assert by["C"]["canopy_pct"] is None
    assert d["provinces_with_canopy"] == 2
    assert d["provinces_with_access"] == 1


def test_missing_access_table_still_returns_canopy(client):
    c, mp = client
    _patch(mp, {
        "ndvi_annual": [{"province": "A", "canopy": {"canopy_pct": 12.5}}],
        "access_300m": RuntimeError("relation access_300m does not exist"),
    })
    r = c.get("/analysis/sufficiency?year=2025")
    assert r.status_code == 200
    d = r.json()
    assert d["data"] == [{"province": "A", "canopy_pct": 12.5, "access_pct": None}]
    assert d["provinces_with_access"] == 0


def test_rejects_anonymous():
    import main
    r = TestClient(main.app).get("/analysis/sufficiency?year=2025")
    assert r.status_code == 401

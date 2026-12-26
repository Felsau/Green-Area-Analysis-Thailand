"""Cache readiness check — cache_status.py + GET /admin/cache-status

The check must use the same freshness rule as the endpoint that serves each row,
otherwise the admin page says "ready" while testers still wait for Earth Engine.
Mock Supabase only; no network.
run: cd green-area-backend && pytest tests/test_cache_status.py -v
"""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from cache_status import DATASETS, cache_status
from dependencies import (CURRENT_CACHE_VERSION, NDVI_ANNUAL_CACHE_VERSION,
                          RECOMMEND_CACHE_VERSION)
from routers import admin

P, D, Y = "Bangkok Metropolis", "NongChok", 2025

FRESH_NDVI = {"cache_version": NDVI_ANNUAL_CACHE_VERSION, "green_area_pct": 40.0,
              "total_area_km2": 1569.0, "data_quality": {}, "canopy": {},
              "validation": {}, "ndvi_min": 0.01, "created_at": "2026-12-01T00:00:00Z"}


def _reader(rows):
    """rows: {(table, district_or_None): row}"""
    return lambda table, prov, dist, yr, style: rows.get((table, dist))


def _by(out, level, key):
    return next(r for r in out if r["level"] == level and r["key"] == key)


def test_missing_rows_are_reported_as_missing():
    out = cache_status(_reader({}), P, Y)
    assert {r["status"] for r in out} == {"missing"}
    assert len(out) == len(DATASETS)          # province level only


def test_ndvi_annual_uses_the_endpoint_staleness_rule():
    old = {**FRESH_NDVI, "cache_version": NDVI_ANNUAL_CACHE_VERSION - 1}
    no_validation = {**FRESH_NDVI, "validation": None}
    assert _by(cache_status(_reader({("ndvi_annual", None): FRESH_NDVI}), P, Y),
               "province", "ndvi_annual")["status"] == "ready"
    assert _by(cache_status(_reader({("ndvi_annual", None): old}), P, Y),
               "province", "ndvi_annual")["status"] == "stale"
    # the province endpoint also requires the NFR-08 validation field ...
    assert _by(cache_status(_reader({("ndvi_annual", None): no_validation}), P, Y),
               "province", "ndvi_annual")["status"] == "stale"
    # ... the district endpoint does not
    out = cache_status(_reader({("district_ndvi_annual", D): no_validation}), P, Y, D)
    assert _by(out, "district", "ndvi_annual")["status"] == "ready"


def test_versioned_tables_compare_against_their_own_constant():
    rows = {
        ("province_lst_annual", None): {"cache_version": CURRENT_CACHE_VERSION - 1},
        ("planting_recommendations", None): {"cache_version": RECOMMEND_CACHE_VERSION},
        ("planting_recommendations", D): {"cache_version": RECOMMEND_CACHE_VERSION - 2},
    }
    out = cache_status(_reader(rows), P, Y, D)
    assert _by(out, "province", "lst_annual")["status"] == "stale"
    assert _by(out, "province", "recommend")["status"] == "ready"
    assert _by(out, "district", "recommend")["status"] == "stale"
    assert _by(out, "district", "recommend")["cache_version"] == RECOMMEND_CACHE_VERSION - 2


def test_warm_paths_call_the_user_endpoints_with_year_and_encoding():
    out = cache_status(_reader({}), P, Y, D)
    assert _by(out, "province", "ndvi_annual")["warm_path"] == "/ndvi/Bangkok%20Metropolis?year=2025"
    assert _by(out, "district", "lst_monthly")["warm_path"] == \
        "/lst/Bangkok%20Metropolis/districts/NongChok/monthly?year=2025"
    assert _by(out, "district", "urban")["warm_path"] == \
        "/analysis/urban-subset/Bangkok%20Metropolis?year=2025&district_name=NongChok"
    assert _by(out, "province", "access_300m")["warm_path"] == \
        "/analysis/access-300m/Bangkok%20Metropolis?year=2025"


class _FakeSupa:
    """Answers the endpoint's queries: cache tables empty, districts table names."""

    def __init__(self):
        self.queries = []

    def __call__(self, fn, **kw):
        return fn(self)

    def table(self, name):
        self._t, self._f = name, {}
        return self

    def select(self, *_a, **_k):
        return self

    def eq(self, k, v):
        self._f[k] = v
        return self

    def is_(self, k, v):
        self._f[k] = None
        return self

    def limit(self, _n):
        return self

    def execute(self):
        self.queries.append((self._t, dict(self._f)))
        data = ([{"name_en": "NongChok", "name_th": "หนองจอก"}] if self._t == "districts" else [])
        return type("R", (), {"data": data})()


def test_endpoint_reads_both_levels_and_lists_districts(monkeypatch):
    fake = _FakeSupa()
    monkeypatch.setattr(admin, "supa_call", fake)
    res = admin.get_cache_status(P, Y, D)
    assert res["year"] == Y and len(res["rows"]) == 2 * len(DATASETS)
    assert {"name": "NongChok", "name_th": "หนองจอก"} in res["districts"]
    assert len(res["districts"]) == 50
    # province row of a shared table must filter district IS NULL, not skip the filter
    assert ("urban_ndvi_annual", {"province": P, "year": Y, "district": None}) in fake.queries
    assert ("urban_ndvi_annual", {"province": P, "year": Y, "district": D}) in fake.queries


def test_endpoint_rejects_unknown_places(monkeypatch):
    monkeypatch.setattr(admin, "supa_call", _FakeSupa())
    with pytest.raises(HTTPException) as e:
        admin.get_cache_status("Atlantis", Y)
    assert e.value.status_code == 404
    with pytest.raises(HTTPException) as e:
        admin.get_cache_status(P, Y, "NotADistrict")
    assert e.value.status_code == 404


def test_route_is_admin_only():
    route = next(r for r in admin.router.routes if r.path.endswith("/cache-status"))
    assert any(d.dependency is admin.require_admin for d in route.dependencies)


def test_recommend_points_saved_before_ldd_are_stale_like_in_the_endpoint(monkeypatch):
    import cache_status as module
    row = {"cache_version": RECOMMEND_CACHE_VERSION, "top_locations": [{"lng": 1, "lat": 2}]}
    labelled = {**row, "top_locations": [{"lng": 1, "lat": 2, "ldd": {"code": None}}]}

    def status(saved):
        return _by(cache_status(_reader({("planting_recommendations", None): saved}), P, Y),
                   "province", "recommend")["status"]

    monkeypatch.setattr(module, "ldd_source_for", lambda province: {"asset": "a"} if province == P else None)
    assert [status(row), status(labelled)] == ["stale", "ready"]
    just_now = datetime.now(timezone.utc).isoformat()
    assert status({**row, "created_at": just_now}) == "ready"   # การตรวจล้ม ใช้ตอบได้ชั่วคราว
    monkeypatch.setattr(module, "ldd_source_for", lambda province: None)
    assert status(row) == "ready"

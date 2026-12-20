"""A cached row of year Y computed while Y was still running is stale once Y ends.

Such a row holds a composite of the images taken up to the day it was computed. After
the default year moved to the latest full year (5-7 Jan 2027 user test opens on 2026),
2026 rows computed during 2026 would otherwise stay on screen as if they were the whole
year. Endpoints delete and re-insert, so a recomputed row gets a new created_at and is
not recomputed again.
run: cd green-area-backend && pytest tests/test_year_end_stale.py -v
"""
from datetime import datetime as real_datetime

import pytest

import cache_status
import dependencies
import main
from routers.ndvi.compute import _is_stale


class _Jan5_2027(real_datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2027, 1, 5, 9, 0, 0, tzinfo=tz)


@pytest.fixture
def jan_2027(monkeypatch):
    monkeypatch.setattr(dependencies, "datetime", _Jan5_2027)


@pytest.mark.parametrize("row,stale", [
    ({"year": 2026, "created_at": "2026-12-20T03:00:00.123456+00:00"}, True),   # during 2026
    ({"year": 2026, "created_at": "2026-12-31T23:59:59Z"}, True),
    ({"year": 2026, "created_at": "2027-01-01T00:00:00+00:00"}, False),         # after it ended
    ({"year": 2026, "created_at": "2027-01-03T08:00:00"}, False),                # naive = UTC
    ({"year": 2027, "created_at": "2027-01-03T08:00:00+00:00"}, False),         # year not over
    ({"year": 2025, "created_at": "2025-08-04T10:12:33.12345+00:00"}, True),
    ({"year": 2026}, False),                                                     # no timestamp
    ({"created_at": "2026-05-01T00:00:00Z"}, False),                            # no year
    ({"year": 2026, "created_at": "not a date"}, False),
])
def test_rule(jan_2027, row, stale):
    assert dependencies.computed_before_year_end(row) is stale


def test_drop_unfinished_can_strip_created_at(jan_2027):
    rows = [{"year": 2026, "created_at": "2026-07-01T00:00:00Z", "v": 1},
            {"year": 2026, "created_at": "2027-01-02T00:00:00Z", "v": 2}]
    assert dependencies.drop_unfinished(rows) == [rows[1]]
    assert dependencies.drop_unfinished(rows, strip=True) == [{"year": 2026, "v": 2}]


def test_ndvi_annual_rule_includes_it(jan_2027):
    full = {"cache_version": 99, "green_area_pct": 1, "total_area_km2": 1,
            "data_quality": {}, "canopy": {}, "year": 2026}
    assert _is_stale({**full, "created_at": "2026-09-01T00:00:00Z"})
    assert not _is_stale({**full, "created_at": "2027-01-02T00:00:00Z"})


def test_admin_cache_status_calls_it_stale(jan_2027):
    def read_row(*_args):
        return {"year": 2026, "cache_version": 99, "created_at": "2026-10-01T00:00:00Z"}
    rows = cache_status.cache_status(read_row, "Bangkok Metropolis", 2026)
    status = {r["key"]: r["status"] for r in rows}
    assert status.pop("access_300m") == "ready"   # fixed epochs, year imagery not used
    status.pop("ndvi_annual")                      # needs more fields, covered above
    assert set(status.values()) == {"stale"}


def test_ranking_leaves_out_unfinished_rows(jan_2027, monkeypatch):
    rows = [
        {"province": "Nan", "m2_per_person_urban": 40.0, "year": 2026,
         "created_at": "2026-06-01T00:00:00Z"},
        {"province": "Tak", "m2_per_person_urban": 30.0, "year": 2026,
         "created_at": "2027-01-02T00:00:00Z"},
    ]

    class Q:
        def __getattr__(self, _name):
            return lambda *a, **k: self

        def execute(self):
            return type("R", (), {"data": [dict(r) for r in rows]})()

    monkeypatch.setattr(main, "supa_call", lambda fn, **kw: fn(Q()))
    out = main.get_ranking(2026)
    assert out["total_cached"] == 1
    assert [r["province"] for r in out["data"]] == ["Tak"]
    assert "created_at" not in out["data"][0]


def _fake_tables(tables):
    """supa_call stand-in: every query returns the rows of the table it names."""
    class Q:
        def __init__(self):
            self.name = None

        def table(self, name):
            self.name = name
            return self

        def __getattr__(self, _name):
            return lambda *a, **k: self

        def execute(self):
            return type("R", (), {"data": [dict(r) for r in tables.get(self.name, [])]})()

    return lambda fn, **kw: fn(Q())


def test_pdf_district_table_leaves_out_rows_computed_before_the_year_ended(jan_2027, monkeypatch):
    from routers.maps.analysis import districts
    ndvi_ok = {"cache_version": 99, "green_area_pct": 1, "total_area_km2": 1,
               "data_quality": {}, "canopy": {}, "year": 2026}
    tables = {
        "district_ndvi_annual": [
            {**ndvi_ok, "district": "Old", "ndvi_mean": 0.5, "created_at": "2026-11-01T00:00:00Z"},
            {**ndvi_ok, "district": "New", "ndvi_mean": 0.4, "created_at": "2027-01-02T00:00:00Z"},
        ],
        "district_lst_annual": [
            {"district": "Old", "lst_mean": 35, "year": 2026, "cache_version": 99,
             "created_at": "2026-11-01T00:00:00Z"},
            {"district": "New", "lst_mean": 34, "year": 2026, "cache_version": 99,
             "created_at": "2027-01-02T00:00:00Z"},
        ],
    }
    monkeypatch.setattr(districts, "supa_call", _fake_tables(tables))
    out = districts.get_district_summary("Bangkok Metropolis", 2026)
    assert [r["district"] for r in out["data"]] == ["New"]
    assert out["data"][0]["lst_mean"] == 34


def test_pdf_rank_uses_the_same_rows_as_the_ranking(jan_2027, monkeypatch):
    from routers.maps.analysis import context
    partial = "2026-12-01T00:00:00Z"
    tables = {
        "ndvi_annual": [{"province": "Bangkok Metropolis", "ndvi_mean": 0.3, "year": 2026,
                         "created_at": partial}],
        "urban_ndvi_annual": [{"province": "Bangkok Metropolis", "m2_per_person_urban": 30.0,
                               "year": 2026, "created_at": partial}],
    }
    monkeypatch.setattr(context, "supa_call", _fake_tables(tables))
    out = context.get_context("Bangkok Metropolis", 2026)
    assert out["provinces_in_cache"] == 0
    assert out["ranked_top"] == []


def test_timelapse_frames_leave_out_unfinished_rows(jan_2027, monkeypatch):
    tables = {"ndvi_annual": [
        {"province": "Nan", "year": 2025, "ndvi_mean": 0.6, "created_at": "2026-03-01T00:00:00Z"},
        {"province": "Nan", "year": 2026, "ndvi_mean": 0.5, "created_at": "2026-12-01T00:00:00Z"},
    ]}
    monkeypatch.setattr(main, "supa_call", _fake_tables(tables))
    out = main._timelapse_provinces("ndvi_annual", "ndvi_mean", 2025, 2026)
    assert out["years"] == [2025]
    assert out["data"] == {"Nan": {"2025": 0.6}}

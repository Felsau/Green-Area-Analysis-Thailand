"""Trend tab (use case 9): /analysis/timeseries with chosen years or one month, and the
images behind one point. No database and no Earth Engine: the tables and the collection
are fakes.
run: cd green-area-backend && pytest tests/test_trend_timeseries.py -v
"""
from datetime import datetime as real_datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, call

import pytest
from fastapi.testclient import TestClient

import dependencies
import gee_utils
import main
from routers.maps.analysis import timeseries as ts

P = "Chiang Mai"
D = next(d for p, d in dependencies.DISTRICT_GEOMETRIES if p == P)
URL = f"/analysis/timeseries/{P}"


class _Dec26_2026(real_datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 26, 9, 0, 0, tzinfo=tz)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(dependencies, "datetime", _Dec26_2026)
    main.app.dependency_overrides[dependencies.require_user] = lambda: {"id": "u", "email": "e@x.com"}
    yield TestClient(main.app)
    main.app.dependency_overrides.pop(dependencies.require_user, None)


class _Query:
    """Honours eq/in_ and the selected columns, so a wrong table or filter shows up."""
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        self.rows = list(self.tables.get(name, []))
        return self

    def select(self, fields):
        self.fields = fields.split(",")
        return self

    def eq(self, col, value):
        self.rows = [r for r in self.rows if r.get(col) == value]
        return self

    def in_(self, col, values):
        self.rows = [r for r in self.rows if r.get(col) in values]
        return self

    def execute(self):
        return SimpleNamespace(data=[{k: r[k] for k in self.fields if k in r} for r in self.rows])


def _use(monkeypatch, tables):
    monkeypatch.setattr(ts, "supa_call", lambda fn, **kw: fn(_Query(tables)))


def _annual(table, rows, **extra):
    keys = ("ndvi_mean", "green_area_pct") if "ndvi" in table else ("lst_mean",)
    return [{"province": P, "year": y, "created_at": "2027-01-01T00:00:00Z",
             **dict(zip(keys, values)), **extra} for y, *values in rows]


NDVI = [(2021, .41, 40.0), (2022, .43, 41.5), (2023, .42, 41.0),
        (2024, .46, 44.0), (2025, .47, 45.5), (2026, .50, 47.0)]
LST = [(2021, 31.0), (2022, 31.4), (2023, 32.1), (2024, 32.0), (2025, 32.6), (2026, 33.0)]
ANNUAL = {"ndvi_annual": _annual("ndvi_annual", NDVI),
          "province_lst_annual": _annual("province_lst_annual", LST)}


def test_numbers_without_the_new_parameters_are_unchanged(client, monkeypatch):
    # literals were printed by the endpoint as it was before the new parameters
    _use(monkeypatch, ANNUAL)
    d = client.get(f"{URL}?start_year=2021&end_year=2026").json()
    assert d["data"][0] == {
        "year": 2021, "ndvi_mean": 0.41, "ndvi_min": None, "ndvi_max": None,
        "green_area_pct": 40.0, "green_area_km2": None, "green_area_m2_per_person": None,
        "lst_mean": 31.0, "lst_min": None, "lst_max": None}
    assert [s["year"] for s in d["data"]] == [2021, 2022, 2023, 2024, 2025, 2026]
    s = d["summary"]
    assert (s["ndvi_delta"], s["lst_delta"], s["ndvi_last_year"]) == (0.09, 2.0, 2026)
    mk = {"s": 13, "tau": 0.8667, "z": 2.2544, "p_value": 0.0242, "trend": "increasing", "n": 6}
    assert s["ndvi_trend"] == mk and s["lst_trend"] == mk
    # the running year still counts here, exactly as before
    fc = d["forecast"]
    assert fc["ndvi_mean"]["n"] == 6
    assert fc["ndvi_mean"]["points"][0] == {"x": 2027, "value": 0.5093, "lo": 0.4642, "hi": 0.5545}
    assert fc["green_area_pct"]["points"][0] == {"x": 2027, "value": 48.1667, "lo": 45.0977, "hi": 51.2357}
    assert fc["lst_mean"]["points"][0] == {"x": 2027, "value": 33.3667, "lo": 32.6968, "hi": 34.0365}


def test_new_fields_are_there_without_the_new_parameters(client, monkeypatch):
    _use(monkeypatch, ANNUAL)
    d = client.get(URL).json()
    assert d["month"] is None and d["excluded_years"] == []
    assert d["years"] == [2021, 2022, 2023, 2024, 2025]
    assert d["missing"] == {"ndvi_mean": [], "green_area_pct": [], "lst_mean": []}
    assert d["summary"]["green_trend"]["n"] == 5


def test_chosen_years_only_and_the_running_year_is_shown_but_not_used(client, monkeypatch):
    _use(monkeypatch, ANNUAL)
    d = client.get(f"{URL}?years=2026,2025,2021,2022,2022&start_year=2015").json()
    assert d["years"] == [2021, 2022, 2025, 2026]
    assert [s["year"] for s in d["data"]] == [2021, 2022, 2025, 2026]
    assert (d["start_year"], d["end_year"], d["years_in_range"]) == (2021, 2026, 4)
    assert d["excluded_years"] == [2026]
    for key in ("ndvi_trend", "green_trend", "lst_trend"):
        assert d["summary"][key]["n"] == 3
    for key in ("ndvi_mean", "green_area_pct", "lst_mean"):
        assert d["forecast"][key]["n"] == 3
        assert d["forecast"][key]["points"][0]["x"] == 2026


def test_a_year_without_a_value_is_listed_and_the_rest_are_still_tested(client, monkeypatch):
    _use(monkeypatch, ANNUAL)
    d = client.get(f"{URL}?years=2019,2021,2022,2023").json()
    assert d["missing"] == {"ndvi_mean": [2019], "green_area_pct": [2019], "lst_mean": [2019]}
    assert d["summary"]["ndvi_trend"]["n"] == 3 and d["forecast"]["lst_mean"]["n"] == 3


def test_fewer_than_three_points_give_no_test_and_no_forecast(client, monkeypatch):
    _use(monkeypatch, ANNUAL)
    d = client.get(f"{URL}?years=2024,2025,2026").json()
    assert d["forecast"] == {} and d["summary"]["green_trend"] is None
    assert "ndvi_trend" not in d["summary"] and "lst_trend" not in d["summary"]


@pytest.mark.parametrize("years", [
    "", "abc", "2021,,2022", "2021.5", "-2021", "1979,2021", "2021,2099",
    ",".join(str(y) for y in range(2000, 2021)), "2021," * 100 + "2022",
])
def test_bad_years_are_refused_in_thai(client, monkeypatch, years):
    _use(monkeypatch, ANNUAL)
    r = client.get(URL, params={"years": years})
    assert r.status_code == 422
    assert r.json()["detail"].startswith("ปีที่เลือกใช้ไม่ได้")


def test_twenty_years_are_accepted(client, monkeypatch):
    _use(monkeypatch, ANNUAL)
    years = ",".join(str(y) for y in range(2001, 2021))
    assert client.get(URL, params={"years": years}).status_code == 200


def _monthly(key, year, month, value, created_at, count=4, **extra):
    other = {"month_num": month % 12 + 1, key: 99.0, "image_count": 99}
    entry = {"month_num": month, key: value, "image_count": count}
    return {"province": P, "year": year, "monthly_data": [other, entry],
            "created_at": created_at, **extra}


SEPT = {
    "ndvi_monthly": [_monthly("ndvi", y, 9, v, f"{y}-10-01T00:00:00+00:00", count=n)
                     for y, v, n in ((2023, .40, 3), (2024, .44, 5), (2025, .45, 7), (2026, .49, 2))],
    "province_lst_monthly": [_monthly("lst", y, 9, v, f"{y}-12-20T00:00:00+00:00", count=6)
                             for y, v in ((2023, 30.0), (2024, 30.5), (2025, 31.5), (2026, 32.0))],
}


def test_same_month_across_years(client, monkeypatch):
    _use(monkeypatch, SEPT)
    d = client.get(f"{URL}?years=2023,2024,2025,2026&month=9").json()
    assert d["month"] == 9 and d["excluded_years"] == []
    assert d["data"][0] == {
        "year": 2023, "ndvi_mean": 0.40, "ndvi_min": None, "ndvi_max": None,
        "green_area_pct": None, "green_area_km2": None, "green_area_m2_per_person": None,
        "lst_mean": 30.0, "lst_min": None, "lst_max": None,
        "ndvi_image_count": 3, "lst_image_count": 6}
    # September of the running year is over, so it counts in test and forecast
    assert d["summary"]["ndvi_trend"]["n"] == 4 and d["forecast"]["lst_mean"]["n"] == 4
    assert d["summary"]["green_trend"] is None and "green_area_pct" not in d["forecast"]
    assert d["missing"] == {"ndvi_mean": [], "green_area_pct": [2023, 2024, 2025, 2026],
                            "lst_mean": []}


@pytest.mark.parametrize("month,created_at,counts", [
    (9, "2025-09-30T23:59:59+00:00", False),
    (9, "2025-10-01T00:00:00+00:00", True),
    (9, "2025-10-01T06:00:00+07:00", False),   # still September in UTC
    (12, "2025-12-31T23:59:59Z", False),
    (12, "2026-01-01T00:00:00Z", True),
    (9, None, False),
])
def test_a_month_counts_only_when_computed_after_it_ended(client, monkeypatch, month, created_at, counts):
    _use(monkeypatch, {"ndvi_monthly": [_monthly("ndvi", 2025, month, .4, created_at)]})
    d = client.get(f"{URL}?years=2025&month={month}").json()
    assert d["missing"]["ndvi_mean"] == ([] if counts else [2025])
    assert d["years_with_data"] == (1 if counts else 0)


def test_one_missing_month_stops_test_and_forecast_of_that_indicator_only(client, monkeypatch):
    lst = SEPT["province_lst_monthly"]
    clouded = _monthly("lst", 2024, 9, None, "2025-01-01T00:00:00Z", count=0)
    _use(monkeypatch, {**SEPT, "province_lst_monthly": [lst[0], clouded, *lst[2:]]})
    d = client.get(f"{URL}?years=2023,2024,2025,2026&month=9").json()
    assert d["missing"]["lst_mean"] == [2024]
    assert "lst_trend" not in d["summary"] and "lst_mean" not in d["forecast"]
    assert d["summary"]["ndvi_trend"]["n"] == 4 and "ndvi_mean" in d["forecast"]
    point = d["data"][1]
    assert (point["year"], point["lst_mean"], point["lst_image_count"]) == (2024, None, 0)


def test_month_without_chosen_years_uses_the_default_range(client, monkeypatch):
    _use(monkeypatch, SEPT)
    d = client.get(f"{URL}?month=9").json()
    assert d["years"] == [2021, 2022, 2023, 2024, 2025]
    assert d["missing"]["ndvi_mean"] == [2021, 2022]
    assert d["forecast"] == {} and "ndvi_trend" not in d["summary"]


@pytest.mark.parametrize("month", [0, 13])
def test_month_outside_the_calendar_is_refused(client, month):
    assert client.get(f"{URL}?month={month}").status_code == 422


@pytest.mark.parametrize("month", [None, 9])
def test_a_district_reads_its_own_tables(client, monkeypatch, month):
    if month:
        tables = {f"district_{k}_monthly": [
            _monthly(k, 2025, 9, v, "2025-10-02T00:00:00Z", district=D),
            _monthly(k, 2025, 9, 9.9, "2025-10-02T00:00:00Z", district="other")]
            for k, v in (("ndvi", .33), ("lst", 29.0))}
    else:
        tables = {t: _annual(t, [(2025, v)], district=D) + _annual(t, [(2025, 9.9)], district="other")
                  for t, v in (("district_ndvi_annual", .33), ("district_lst_annual", 29.0))}
    _use(monkeypatch, tables)
    params = {"district_name": D, "years": "2025", **({"month": month} if month else {})}
    d = client.get(URL, params=params).json()
    assert d["district"] == D
    assert [(s["ndvi_mean"], s["lst_mean"]) for s in d["data"]] == [(0.33, 29.0)]


# images behind one point

class _Col:
    """aggregate_array returns one list per property, in the order of the scenes."""
    def __init__(self, scenes, cloud_key):
        self.scenes, self.cloud_key = scenes, cloud_key

    def aggregate_array(self, name):
        column = {"system:time_start": 0, "system:index": 1, self.cloud_key: 2}[name]
        return [s[column] for s in self.scenes]

    def size(self):
        return len(self.scenes)


class _Dictionary:
    def __init__(self, values):
        self.values = values

    def getInfo(self):
        return dict(self.values)


def _ms(*args):
    return int(real_datetime.fromisoformat("%04d-%02d-%02dT%02d:%02d:%02d+00:00" % args).timestamp() * 1000)


S2_SCENES = [(_ms(2024, 9, 28, 3, 41, 5), "20240928T034105_T47QMA", 12.3456),
             (_ms(2024, 9, 3, 3, 42, 11), "20240903T034211_T47QMA", 0),
             (_ms(2024, 9, 13, 3, 40, 0), "20240913T034000_T47QMA", 19.96)]
LST_SCENES = [(_ms(2024, 2, 9, 3, 40, 0), "2_LC09_130047_20240209", 3.1),
              (_ms(2024, 1, 7, 3, 41, 0), "1_LC08_130047_20240107", 39.99)]


@pytest.fixture
def images(client, monkeypatch):
    """Fake collections; `asked` records which one the endpoint built, and for what."""
    state = SimpleNamespace(scenes=None, s2_limit=20, total=9, asked=[], client=client)

    def s2(geom, year, month=None):
        state.asked.append(("s2", geom, year, month))
        return "masked images carry no names", state.s2_limit

    def s2_scenes(geom, year, limit, month=None):
        state.asked.append(("scenes", geom, year, limit, month))
        if limit == 101:
            return _Col([None] * state.total, None)
        return _Col(S2_SCENES if state.scenes is None else state.scenes, "CLOUDY_PIXEL_PERCENTAGE")

    def lst(geom, year, month=None):
        state.asked.append(("lst", geom, year, month))
        return _Col(LST_SCENES if state.scenes is None else state.scenes, "CLOUD_COVER")

    def lst_total(geom, year, month):
        state.asked.append(("lst total", geom, year, month))
        return state.total

    monkeypatch.setattr(ts, "datetime", _Dec26_2026)
    monkeypatch.setattr(ts, "s2_clean_collection", s2)
    monkeypatch.setattr(ts, "_s2_scenes", s2_scenes)
    monkeypatch.setattr(ts, "get_lst_col", lst)
    monkeypatch.setattr(ts, "_landsat_total", lst_total)
    monkeypatch.setattr(ts, "ee", SimpleNamespace(Geometry=lambda g: g, Dictionary=_Dictionary))
    return state


def test_ndvi_images_of_one_month(images):
    images.s2_limit = 80
    r = images.client.get(f"{URL}/images?metric=ndvi&year=2024&month=9")
    assert r.status_code == 200
    assert r.json() == {
        "metric": "ndvi", "year": 2024, "month": 9, "source": "Sentinel-2", "sensor": "MSI",
        "total_count": 9, "image_count": 3,
        "first_image": "2024-09-03T03:42:11+00:00", "last_image": "2024-09-28T03:41:05+00:00",
        "cloud_limit_pct": 80, "missing_months": None,
        "images": [
            {"time": "2024-09-03T03:42:11+00:00", "id": "20240903T034211_T47QMA", "cloud_pct": 0},
            {"time": "2024-09-13T03:40:00+00:00", "id": "20240913T034000_T47QMA", "cloud_pct": 20.0},
            {"time": "2024-09-28T03:41:05+00:00", "id": "20240928T034105_T47QMA", "cloud_pct": 12.3}]}
    geom = dependencies.PROVINCE_GEOMETRIES[P]
    # the names come from the set chosen by the limit that was really used, not the standard one
    assert images.asked == [("s2", geom, 2024, 9), ("scenes", geom, 2024, 80, 9),
                            ("scenes", geom, 2024, 101, 9)]


def test_lst_images_of_a_whole_year_in_a_district(images):
    r = images.client.get(f"{URL}/images", params={"metric": "lst", "year": 2024, "district_name": D})
    d = r.json()
    assert (d["source"], d["sensor"], d["cloud_limit_pct"], d["month"]) == ("Landsat 8/9", "TIRS", 40, None)
    assert (d["total_count"], d["image_count"]) == (9, 2)
    # the merge adds 1_ and 2_, which are not part of the scene name
    assert [i["id"] for i in d["images"]] == ["LC08_130047_20240107", "LC09_130047_20240209"]
    assert d["missing_months"] == [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
    geom = dependencies.DISTRICT_GEOMETRIES[(P, D)]
    assert images.asked == [("lst", geom, 2024, None), ("lst total", geom, 2024, None)]


def test_missing_months_of_the_running_year_stop_at_the_last_finished_month(images):
    images.scenes = [(_ms(2026, m, 5, 3, 40, 0), f"m{m}", 1) for m in (1, 2, 3, 4, 5, 9, 10)]
    d = images.client.get(f"{URL}/images?metric=ndvi&year=2026").json()
    assert d["missing_months"] == [6, 7, 8, 11]   # 26 December: December is not over


def test_scenes_that_cannot_be_matched_are_an_error_not_a_wrong_list(images, monkeypatch):
    monkeypatch.setattr(_Col, "aggregate_array", lambda self, name: [1, 2] if name == "system:index" else [1, 2, 3])
    assert images.client.get(f"{URL}/images?metric=lst&year=2024").status_code == 500


def test_the_landsat_total_counts_the_same_archives_without_the_cloud_limit(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(gee_utils, "ee", fake)
    gee_utils.get_lst_col("area", 2024, 9)
    used = [c.args[0] for c in fake.ImageCollection.call_args_list]
    periods = {c.args for c in fake.Filter.calendarRange.call_args_list}

    class Col:
        def __init__(self, cid):
            self.cid = cid

        def filterBounds(self, geom):
            assert geom == "area"
            return self

        def filter(self, period):
            asked.setdefault(self.cid, set()).add(period)
            return self

        def size(self):
            return SimpleNamespace(add=lambda other: ("sum", other))

    asked = {}
    monkeypatch.setattr(ts, "ee", SimpleNamespace(
        ImageCollection=Col, Filter=SimpleNamespace(calendarRange=lambda *a: a)))
    ts._landsat_total("area", 2024, 9)
    assert list(asked) == used and all(p == periods for p in asked.values())
    asked.clear()
    ts._landsat_total("area", 2024, None)
    assert all(p == {(2024, 2024, "year")} for p in asked.values())


@pytest.mark.parametrize("metric", ["ndvi", "lst"])
def test_no_images_is_an_answer_not_an_error(images, metric):
    images.scenes, images.total = [], 0
    r = images.client.get(f"{URL}/images?metric={metric}&year=2014")
    d = r.json()
    assert r.status_code == 200
    assert (d["total_count"], d["image_count"], d["first_image"], d["last_image"]) == (0, 0, None, None)
    assert d["images"] == [] and d["missing_months"] == list(range(1, 13))


def test_earth_engine_failure_says_to_try_again(images, monkeypatch):
    def broken(*_a, **_k):
        raise RuntimeError("quota exceeded: secret-project")

    monkeypatch.setattr(ts, "get_lst_col", broken)
    r = images.client.get(f"{URL}/images?metric=lst&year=2024")
    assert r.status_code == 500
    assert r.json()["detail"] == "โหลดรายการภาพดาวเทียมไม่สำเร็จ กรุณาลองอีกครั้ง"


@pytest.mark.parametrize("query,status", [
    ("metric=urban&year=2024", 422), ("metric=ndvi", 422), ("year=2024", 422),
    ("metric=ndvi&year=1500", 422), ("metric=ndvi&year=2024&month=13", 422),
    ("metric=ndvi&year=2024&district_name=Nowhere", 404),
])
def test_bad_image_requests_never_reach_earth_engine(images, query, status):
    assert images.client.get(f"{URL}/images?{query}").status_code == status
    assert images.asked == []


def test_images_need_a_signed_in_user():
    assert TestClient(main.app).get(f"{URL}/images?metric=ndvi&year=2024").status_code == 401


def test_the_reported_lst_cloud_limit_is_the_one_the_collection_uses(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(gee_utils, "ee", fake)
    gee_utils.get_lst_col(None, 2024, 9)
    assert fake.Filter.lt.call_args_list == [call("CLOUD_COVER", ts.LST_CLOUD_LIMIT_PCT)]


@pytest.mark.parametrize("month", [None, 9])
def test_the_listed_s2_cloud_is_the_one_the_scenes_are_filtered_on(monkeypatch, month):
    fake = MagicMock()
    monkeypatch.setattr(gee_utils, "ee", fake)
    gee_utils._s2_scenes(None, 2024, 20, month)
    assert fake.Filter.lt.call_args_list == [call(gee_utils.S2_CLOUD_PROPERTY, 20)]

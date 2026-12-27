"""บันทึกการปลูก (use case 10) — routers/planting.py + ระยะจุดถึงเส้นขอบใน polygon_utils

ใช้ฐานข้อมูลปลอมในหน่วยความจำที่รับ query chain จริงของ router (ตัวกรอง/เรียงลำดับมีผล)
ส่วนขอบเขตจังหวัด/อำเภอใช้ของจริงจาก data/
"""
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from dependencies import DISTRICT_GEOMETRIES, PROVINCE_GEOMETRIES
from dependencies import supa_call as REAL_SUPA_CALL
from polygon_utils import km_outside_geometry, point_in_geometry

ME, OTHER = "test-user-id", "other-user-id"
NOW = datetime(2026, 12, 26, 10, 0, tzinfo=timezone(timedelta(hours=7)))

# จุดกลางอำเภอปัวและเมืองน่าน
PUA = {"lat": 19.144, "lng": 100.976}
MUANG = {"lat": 18.88, "lng": 100.688}
# จุดตะวันออกสุดของจังหวัดน่าน · เลยออกไปทางตะวันออก d กม. จะห่างเส้นขอบ d กม. พอดี
_EAST_LNG, _EAST_LAT = max(
    (p for poly in PROVINCE_GEOMETRIES["Nan"]["coordinates"] for p in poly[0]),
    key=lambda p: p[0])
KM_PER_DEG = math.radians(1) * 6378.137


def east_of_nan(km):
    return {"lat": _EAST_LAT,
            "lng": _EAST_LNG + km / (KM_PER_DEG * math.cos(math.radians(_EAST_LAT)))}


class FakeQuery:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.filters = db, table, "select", []
        self.row, self.sort, self.cap, self.count_wanted = None, None, None, False

    def select(self, columns, count=None):
        self.columns, self.count_wanted = columns, count == "exact"
        return self

    def insert(self, row):
        self.op, self.row = "insert", row
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, column, value):
        self.filters.append(lambda r: r.get(column) == value)
        return self

    def neq(self, column, value):
        self.filters.append(lambda r: r.get(column) != value)
        return self

    def is_(self, column, value):
        assert value == "null"
        self.filters.append(lambda r: r.get(column) is None)
        return self

    def order(self, column, desc=False):
        self.sort = (column, desc)
        return self

    def limit(self, n):
        self.cap = n
        return self

    def execute(self):
        if self.table in self.db.broken:
            raise RuntimeError("database down")
        self.db.log.append((self.op, self.table))
        rows = self.db.tables.setdefault(self.table, [])
        if self.op == "insert":
            saved = {"id": 100 + len(rows), "created_at": "2026-12-26T03:00:00+00:00", **self.row}
            rows.append(saved)
            return SimpleNamespace(data=[dict(saved)], count=None)
        found = [r for r in rows if all(f(r) for f in self.filters)]
        if self.op == "delete":
            self.db.tables[self.table] = [r for r in rows if r not in found]
            return SimpleNamespace(data=found, count=None)
        total = len(found)
        if self.sort:
            found = sorted(found, key=lambda r: r[self.sort[0]], reverse=self.sort[1])
        found = found[:self.cap]
        if self.columns != "*":
            found = [{c: r.get(c) for c in self.columns.split(",")} for r in found]
        return SimpleNamespace(data=[dict(r) for r in found],
                               count=total if self.count_wanted else None)


class FakeDB:
    def __init__(self):
        self.tables, self.log, self.broken = {}, [], set()

    def table(self, name):
        return FakeQuery(self, name)

    def call(self, builder_fn, **kw):
        return builder_fn(self)

    @property
    def records(self):
        return self.tables.get("planting_records", [])


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture(autouse=True)
def no_rate_limit(monkeypatch):
    # เทสต์ในไฟล์นี้ยิง endpoint เดียวเกิน 60 ครั้ง/นาที · ปิดไว้จะได้ไม่เหลือยอดค้างให้ไฟล์อื่นด้วย
    import main
    monkeypatch.setattr(main.limiter, "enabled", False)


@pytest.fixture
def client(monkeypatch, db):
    import main
    from dependencies import require_user
    monkeypatch.setattr("dependencies.ADMIN_TOKEN", "test-token")
    for module in ("routers.planting", "dependencies", "main"):
        monkeypatch.setattr(f"{module}.supa_call", db.call)
    monkeypatch.setattr("routers.planting._thai_now", lambda: NOW)
    main.app.dependency_overrides[require_user] = lambda: {"id": ME, "email": "me@example.com"}
    yield TestClient(main.app)
    main.app.dependency_overrides.pop(require_user, None)


def body(**changes):
    return {"province": "Nan", "district": "Pua", "recommendation_year": 2025, "spot": PUA,
            "location": PUA, "species": "พะยูง", "quantity": 50,
            "planting_date": "2026-08-12", "tree_age": None, **changes}


def post(client, payload):
    # ส่ง JSON เอง เพื่อให้ส่ง NaN/Infinity ได้แบบที่ server รับจริง
    return client.post("/planting-records", content=json.dumps(payload),
                       headers={"Content-Type": "application/json"})


def rejected(client, db, **changes):
    """ส่งแล้วต้องได้ 422 ข้อความเดียว และไม่มีอะไรถูกบันทึก"""
    r = post(client, body(**changes))
    assert r.status_code == 422, r.text
    assert isinstance(r.json()["detail"], str)
    assert db.records == []
    return r.json()["detail"]


def record(rid, user_id=ME, province="Nan", created_at="2026-01-01T00:00:00+00:00", **extra):
    return {"id": rid, "user_id": user_id, "province": province, "district": "Pua",
            "recommendation_id": 9, "year": 2026, "location": dict(PUA), "species": "สัก",
            "quantity": 1, "planting_date": None, "tree_age": 1.0, "created_at": created_at,
            **extra}


class TestCreate:
    def test_saves_the_form_and_hides_the_user(self, client, db):
        r = post(client, body(species="  พะยูง  "))
        assert r.status_code == 200, r.text
        out = r.json()
        assert "user_id" not in out
        assert out["mine"] is True
        saved = db.records[0]
        assert saved["user_id"] == ME
        assert (saved["province"], saved["district"], saved["year"]) == ("Nan", "Pua", 2026)
        assert (saved["species"], saved["quantity"]) == ("พะยูง", 50)
        assert (saved["planting_date"], saved["tree_age"]) == ("2026-08-12", None)
        assert saved["location"] == {**PUA, "recommended": PUA}

    def test_connection_lost_after_the_row_is_stored_does_not_store_it_twice(
            self, client, db, monkeypatch):
        # ใช้ supa_call ตัวจริง: ฐานข้อมูลเก็บแถวแล้ว แต่คำตอบหายระหว่างทาง
        import dependencies
        real_execute = FakeQuery.execute

        def execute(query):
            result = real_execute(query)
            if query.op == "insert":
                raise httpx.ReadTimeout("lost")
            return result

        monkeypatch.setattr(FakeQuery, "execute", execute)
        fake_client = lambda: db  # noqa: E731
        fake_client.cache_clear = lambda: None
        monkeypatch.setattr(dependencies, "get_supabase", fake_client)
        monkeypatch.setattr("routers.planting.supa_call", REAL_SUPA_CALL)
        assert post(client, body()).status_code == 500
        assert len(db.records) == 1

    def test_age_instead_of_date(self, client, db):
        assert post(client, body(planting_date=None, tree_age=2.5)).status_code == 200
        assert (db.records[0]["planting_date"], db.records[0]["tree_age"]) == (None, 2.5)

    def test_without_a_spot_only_the_position_is_stored(self, client, db):
        r = post(client, body(spot=None, recommendation_year=None))
        assert r.status_code == 200
        assert db.records[0]["location"] == PUA
        assert db.records[0]["recommendation_id"] is None

    def test_empty_body_lists_every_problem_in_one_string(self, client, db):
        r = client.post("/planting-records", json={})
        assert r.status_code == 422
        detail = r.json()["detail"]
        for part in ("เลือกจังหวัด", "พันธุ์ไม้", "จำนวนต้น", "วันที่ปลูก หรืออายุต้นไม้",
                     "ละติจูด"):
            assert part in detail
        assert db.records == []

    @pytest.mark.parametrize("changes, expected", [
        ({"species": "   "}, "กรอกพันธุ์ไม้"),
        ({"species": 5}, "กรอกพันธุ์ไม้"),
        ({"species": "ก" * 101}, "100 ตัวอักษร"),
        ({"quantity": None}, "จำนวนต้น"),
        ({"quantity": 0}, "จำนวนต้น"),
        ({"quantity": 1.5}, "จำนวนต้น"),
        ({"quantity": 1_000_001}, "จำนวนต้น"),
        ({"quantity": "50"}, "จำนวนต้น"),
        ({"quantity": True}, "จำนวนต้น"),
        ({"quantity": 10 ** 400}, "จำนวนต้น"),
        ({"planting_date": None}, "อย่างน้อยหนึ่งช่อง"),
        ({"planting_date": ""}, "อย่างน้อยหนึ่งช่อง"),
        ({"planting_date": "2026-12-27"}, "ไม่เกินวันนี้"),
        ({"planting_date": "1899-12-31"}, "พ.ศ. 2443"),
        ({"planting_date": "2026-02-30"}, "ไม่ถูกต้อง"),
        ({"planting_date": 20260812}, "ไม่ถูกต้อง"),
        ({"tree_age": -1}, "อายุต้นไม้"),
        ({"tree_age": 201}, "อายุต้นไม้"),
        ({"tree_age": "3"}, "อายุต้นไม้"),
        ({"tree_age": float("nan")}, "อายุต้นไม้"),
        ({"location": None}, "ละติจูด"),
        ({"location": {"lat": "19.1", "lng": 100.9}}, "ละติจูด"),
        ({"location": {"lat": float("nan"), "lng": 100.9}}, "ละติจูด"),
        ({"location": {"lat": 19.1, "lng": float("inf")}}, "ละติจูด"),
    ])
    def test_bad_value_is_rejected(self, client, db, changes, expected):
        assert expected in rejected(client, db, **changes)

    @pytest.mark.parametrize("changes", [
        {"planting_date": "2026-12-26"}, {"planting_date": "1900-01-01"},
        {"quantity": 1}, {"quantity": 1_000_000}, {"quantity": 50.0},
        {"planting_date": None, "tree_age": 0}, {"tree_age": 200},
        {"species": "ก" * 100},
    ])
    def test_limits_are_accepted(self, client, changes):
        assert post(client, body(**changes)).status_code == 200

    def test_today_is_the_date_in_thailand(self):
        from routers.planting import _thai_now
        assert _thai_now().utcoffset() == timedelta(hours=7)

    @pytest.mark.parametrize("changes", [{"province": "Atlantis"}, {"district": "Atlantis"}])
    def test_unknown_place_is_404(self, client, db, changes):
        assert post(client, body(**changes)).status_code == 404
        assert db.records == []

    def test_cap_per_user(self, client, db):
        db.tables["planting_records"] = [record(i) for i in range(1000)]
        r = post(client, body())
        assert r.status_code == 409
        assert "1,000" in r.json()["detail"]
        assert len(db.records) == 1000

    def test_cap_counts_only_my_records(self, client, db):
        db.tables["planting_records"] = [record(i) for i in range(999)] + [record(999, OTHER)]
        assert post(client, body()).status_code == 200

    def test_database_failure_gives_a_readable_message(self, client, db):
        db.broken.add("planting_records")
        r = post(client, body())
        assert r.status_code == 500
        assert r.json()["detail"] == "บันทึกการปลูกไม่สำเร็จ กรุณาลองอีกครั้ง"


class TestPosition:
    @pytest.mark.parametrize("location", [PUA, MUANG, east_of_nan(1), east_of_nan(1.9)])
    def test_inside_or_within_the_margin(self, client, location):
        assert post(client, body(location=location)).status_code == 200

    @pytest.mark.parametrize("location", [east_of_nan(2.1), east_of_nan(30)])
    def test_outside_the_province(self, client, db, location):
        detail = rejected(client, db, location=location)
        assert "จังหวัดที่เลือก" in detail and "ละติจูดและลองจิจูด" in detail

    def test_swapped_latitude_and_longitude(self, client, db):
        swapped = {"lat": PUA["lng"], "lng": PUA["lat"]}
        assert "สลับ" in rejected(client, db, location=swapped)

    def test_position_is_reported_together_with_form_errors(self, client, db):
        detail = rejected(client, db, species="", location=east_of_nan(30))
        assert "พันธุ์ไม้" in detail and "จังหวัดที่เลือก" in detail

    @pytest.mark.parametrize("sent", ["MuangNan", "Pua", None])
    def test_district_is_the_one_containing_the_position(self, client, db, sent):
        assert point_in_geometry(DISTRICT_GEOMETRIES[("Nan", "Pua")], **PUA)
        assert post(client, body(district=sent, location=PUA)).status_code == 200
        assert db.records[0]["district"] == "Pua"

    @pytest.mark.parametrize("sent", ["MuangNan", None])
    def test_outside_every_district_takes_the_nearest_one_not_the_sent_one(self, client, db, sent):
        spot = east_of_nan(0.5)
        nearest = min((d for p, d in DISTRICT_GEOMETRIES if p == "Nan"),
                      key=lambda d: km_outside_geometry(DISTRICT_GEOMETRIES[("Nan", d)], **spot))
        assert nearest != "MuangNan"
        assert not any(point_in_geometry(g, **spot) for (p, _), g in DISTRICT_GEOMETRIES.items() if p == "Nan")
        assert post(client, body(district=sent, location=spot)).status_code == 200
        assert db.records[0]["district"] == nearest

    def test_mangrove_shore_of_bangkok_is_not_stored_under_a_district_40_km_away(self, client, db):
        r = post(client, body(province="Bangkok Metropolis", district="BangKhen",
                              location={"lat": 13.50, "lng": 100.45}))
        assert r.status_code == 200, r.text
        assert db.records[0]["district"] == "Bangkhuntien"


class TestNeighbouringProvince:
    BANG_KRACHAO = {"lat": 13.69, "lng": 100.565}   # สมุทรปราการ เลยขอบกรุงเทพฯ 1.26 กม.

    def test_a_place_inside_another_province_is_refused_and_named(self, client, db):
        db.tables["provinces"] = [{"name_en": "Samut Prakan", "name_th": "สมุทรปราการ"}]
        detail = rejected(client, db, province="Bangkok Metropolis", district=None,
                          location=self.BANG_KRACHAO)
        assert "อยู่ในจังหวัดสมุทรปราการ ไม่ใช่จังหวัดที่เลือก" in detail

    def test_still_refused_when_the_name_cannot_be_read(self, client, db):
        db.broken.add("provinces")
        detail = rejected(client, db, province="Bangkok Metropolis", district=None,
                          location=self.BANG_KRACHAO)
        assert "อยู่ในจังหวัดอื่น" in detail

    def test_right_on_the_border_the_chosen_province_wins(self, client, db):
        # จุดหักของเส้นขอบห่างกันราว 650 ม. ระยะนี้บอกไม่ได้ว่าอยู่ฝั่งไหนแน่
        bangkok = PROVINCE_GEOMETRIES["Bangkok Metropolis"]
        spot = {"lat": 13.70, "lng": 100.565}
        assert point_in_geometry(PROVINCE_GEOMETRIES["Samut Prakan"], **spot)
        assert 0 < km_outside_geometry(bangkok, **spot) <= 0.7
        assert post(client, body(province="Bangkok Metropolis", district=None, location=spot)).status_code == 200

    def test_open_sea_keeps_the_wider_margin(self, client, db):
        # ปากแม่น้ำเจ้าพระยาฝั่งทะเล ไม่มีจังหวัดไหนครอบ
        shore = {"lat": 13.49, "lng": 100.45}
        assert not any(point_in_geometry(g, **shore) for g in PROVINCE_GEOMETRIES.values())
        assert 0.7 < km_outside_geometry(PROVINCE_GEOMETRIES["Bangkok Metropolis"], **shore) <= 2
        assert post(client, body(province="Bangkok Metropolis", district=None, location=shore)).status_code == 200


class TestRecommendationLink:
    def seed(self, db, **changes):
        db.tables["planting_recommendations"] = [{
            "id": 7, "province": "Nan", "district": "Pua", "year": 2025,
            "top_locations": [{"lat": 18.0, "lng": 100.0}, {**PUA, "score": 0.8}], **changes}]

    def linked(self, client, db, **changes):
        assert post(client, body(**changes)).status_code == 200
        return db.records[-1]["recommendation_id"]

    def test_links_the_row_that_contains_the_spot(self, client, db):
        self.seed(db)
        assert self.linked(client, db) == 7

    def test_tolerance(self, client, db):
        self.seed(db)
        near = {"lat": PUA["lat"] + 0.00009, "lng": PUA["lng"] - 0.00009}
        far = {"lat": PUA["lat"] + 0.0002, "lng": PUA["lng"]}
        assert self.linked(client, db, spot=near) == 7
        assert self.linked(client, db, spot=far) is None

    def test_whole_province_recommendation_uses_null_district(self, client, db):
        self.seed(db, district=None)
        assert self.linked(client, db, district=None) == 7
        # คำแนะนำระดับจังหวัดต้องไม่ถูกผูกกับการเลือกจากระดับอำเภอ
        assert self.linked(client, db, district="Pua") is None

    @pytest.mark.parametrize("changes", [
        {"province": "Tak"}, {"district": "MuangNan"}, {"year": 2024}, {"top_locations": None}])
    def test_other_rows_are_not_linked(self, client, db, changes):
        self.seed(db, **changes)
        assert self.linked(client, db) is None

    def test_moved_planting_position_keeps_the_link(self, client, db):
        self.seed(db)
        assert self.linked(client, db, location=MUANG) == 7
        assert db.records[0]["location"] == {**MUANG, "recommended": PUA}

    def test_failed_lookup_still_saves(self, client, db):
        db.broken.add("planting_recommendations")
        assert self.linked(client, db) is None

    @pytest.mark.parametrize("changes", [
        {"recommendation_year": "2025"}, {"recommendation_year": 10 ** 30},
        {"spot": {"lat": "x"}}, {"spot": [1, 2]}])
    def test_junk_reference_is_ignored(self, client, db, changes):
        self.seed(db)
        assert self.linked(client, db, **changes) is None


class TestList:
    def test_everyone_in_the_province_newest_first_without_identity(self, client, db):
        db.tables["planting_records"] = [
            record(1, ME, created_at="2026-01-01T00:00:00+00:00"),
            record(2, OTHER, created_at="2026-03-01T00:00:00+00:00"),
            record(3, OTHER, province="Tak"),
        ]
        r = client.get("/planting-records?province=Nan")
        assert r.status_code == 200
        out = r.json()
        assert out["total"] == 2
        assert [(d["id"], d["mine"]) for d in out["data"]] == [(2, False), (1, True)]
        assert set(out["data"][0]) == {
            "id", "province", "district", "year", "location", "species", "quantity",
            "planting_date", "tree_age", "created_at", "mine"}
        assert OTHER not in r.text and ME not in r.text

    def test_newest_200_with_the_full_total(self, client, db):
        db.tables["planting_records"] = [
            record(i, OTHER, created_at=f"2026-01-01T00:00:00.{i:06d}+00:00") for i in range(201)]
        out = client.get("/planting-records?province=Nan").json()
        assert len(out["data"]) == 200 and out["total"] == 201
        assert out["data"][0]["id"] == 200

    def test_own_records_older_than_the_newest_200_are_listed_too(self, client, db):
        # ไม่งั้นรายการเก่าของตัวเองจะลบไม่ได้เลย
        db.tables["planting_records"] = [
            record(i, user_id=ME if i in (1, 2, 203) else OTHER, created_at=f"2026-01-01T00:{i // 60:02d}:{i % 60:02d}+00:00")
            for i in range(1, 204)]
        d = client.get("/planting-records?province=Nan").json()
        assert d["total"] == 203
        ids = [r["id"] for r in d["data"]]
        assert ids == [*range(203, 3, -1), 2, 1] and len(set(ids)) == len(ids)
        assert [r["id"] for r in d["data"] if r["mine"]] == [203, 2, 1]

    def test_province_is_required_and_checked(self, client):
        assert client.get("/planting-records").status_code == 422
        assert client.get("/planting-records?province=Atlantis").status_code == 404

    def test_database_failure_is_not_an_empty_list(self, client, db):
        db.broken.add("planting_records")
        r = client.get("/planting-records?province=Nan")
        assert r.status_code == 500
        assert "โหลดประวัติการปลูกไม่สำเร็จ" in r.json()["detail"]


class TestDelete:
    def seed(self, db, owner=OTHER, role="user"):
        db.tables["planting_records"] = [record(1, owner), record(2, OTHER)]
        db.tables["profiles"] = [{"id": ME, "role": role}]

    def ids(self, db):
        return [r["id"] for r in db.records]

    def test_owner(self, client, db):
        self.seed(db, owner=ME)
        assert client.delete("/planting-records/1").status_code == 200
        assert self.ids(db) == [2]

    def test_someone_elses_record(self, client, db):
        self.seed(db)
        r = client.delete("/planting-records/1")
        assert r.status_code == 403
        assert r.json()["detail"] == "ลบได้เฉพาะรายการที่คุณบันทึกเอง"
        assert self.ids(db) == [1, 2]

    def test_admin_role(self, client, db):
        self.seed(db, role="admin")
        assert client.delete("/planting-records/1").status_code == 200
        assert self.ids(db) == [2]

    def test_admin_token(self, client, db):
        self.seed(db)
        r = client.delete("/planting-records/1", headers={"X-Admin-Token": "test-token"})
        assert r.status_code == 200
        assert self.ids(db) == [2]

    def test_wrong_admin_token(self, client, db):
        self.seed(db)
        r = client.delete("/planting-records/1", headers={"X-Admin-Token": "nope"})
        assert r.status_code == 403

    def test_missing_record(self, client, db):
        r = client.delete("/planting-records/99")
        assert r.status_code == 404
        assert "ไม่พบรายการปลูก" in r.json()["detail"]


class TestKeptSafe:
    def test_login_is_required(self):
        import main
        anonymous = TestClient(main.app)
        assert anonymous.get("/planting-records?province=Nan").status_code == 401
        assert anonymous.post("/planting-records", json={}).status_code == 401
        assert anonymous.delete("/planting-records/1").status_code == 401

    @pytest.mark.parametrize("path", ["/cache", "/cache/Nan"])
    def test_clearing_the_cache_never_touches_records(self, client, db, path):
        import main
        assert "planting_records" not in main.CACHE_TABLES
        db.tables["planting_records"] = [record(1)]
        r = client.delete(path, headers={"X-Admin-Token": "test-token"})
        assert r.status_code == 200
        assert ("delete", "planting_recommendations") in db.log
        assert ("delete", "planting_records") not in db.log

    def test_migration_keeps_the_owner_decisions(self):
        # ไม่มี Postgres ให้รันในเทสต์ จึงตรึงข้อตัดสินใจไว้กับตัวไฟล์
        sql = " ".join((Path(__file__).resolve().parents[1]
                        / "migrations/060_planting_records.sql").read_text(encoding="utf-8").split())
        assert "REFERENCES planting_recommendations(id) ON DELETE SET NULL" in sql
        assert "REFERENCES auth.users(id) ON DELETE CASCADE" in sql
        assert "ALTER TABLE planting_records ENABLE ROW LEVEL SECURITY" in sql
        assert "CREATE POLICY" not in sql


class TestKmOutsideGeometry:
    # สี่เหลี่ยม 1x1 องศาที่เส้นศูนย์สูตร มีรูตรงกลาง
    OUTER = [[0, -0.5], [1, -0.5], [1, 0.5], [0, 0.5], [0, -0.5]]
    HOLE = [[0.4, -0.1], [0.6, -0.1], [0.6, 0.1], [0.4, 0.1], [0.4, -0.1]]
    SQUARE = {"type": "Polygon", "coordinates": [OUTER, HOLE]}

    def test_inside_is_zero(self):
        assert km_outside_geometry(self.SQUARE, 0.3, 0.2) == 0.0

    def test_distance_to_the_nearest_edge(self):
        assert km_outside_geometry(self.SQUARE, 0.0, 1.1) == pytest.approx(0.1 * KM_PER_DEG, rel=1e-3)

    def test_distance_to_a_corner(self):
        assert km_outside_geometry(self.SQUARE, 0.6, 1.1) == pytest.approx(
            math.hypot(0.1, 0.1) * KM_PER_DEG, rel=1e-3)

    def test_hole_is_outside(self):
        assert not point_in_geometry(self.SQUARE, 0.0, 0.45)
        assert km_outside_geometry(self.SQUARE, 0.0, 0.45) == pytest.approx(
            0.05 * KM_PER_DEG, rel=1e-3)

    def test_multipolygon_uses_the_nearest_part(self):
        far = [[[[x + 5, y] for x, y in self.OUTER]]]
        multi = {"type": "MultiPolygon", "coordinates": [[self.OUTER]] + far}
        assert point_in_geometry(multi, 0.0, 5.5)
        assert km_outside_geometry(multi, 0.0, 4.9) == pytest.approx(0.1 * KM_PER_DEG, rel=1e-3)

    def test_real_outline_distance(self):
        for km in (1, 30):
            p = east_of_nan(km)
            assert km_outside_geometry(PROVINCE_GEOMETRIES["Nan"], **p) == pytest.approx(km, rel=1e-2)

"""เทสต์ของสคริปต์อุ่นแคช prefetch_cache.py

ทุกเทสต์ใช้ client ปลอม — ไม่เรียก endpoint จริง Supabase หรือ GEE เพราะสคริปต์นี้รันหนึ่งครั้ง
คือการเขียนลงฐานข้อมูลจริง
run: cd green-area-backend && pytest tests/test_prefetch_cache.py -v
"""
import importlib
import shlex
import sys
from types import SimpleNamespace

import pytest

import main
import prefetch_cache
from dependencies import require_user

BKK = "Bangkok Metropolis"


class FakeClient:
    """จดทุกคำขอที่สคริปต์ส่ง แล้วตอบตามที่กำหนด

    from_cache=True คือมีในแคชอยู่แล้ว · saves=False คือ endpoint คำนวณได้แต่เขียนแคชไม่สำเร็จ
    """

    def __init__(self, status_code=200, from_cache=False, saves=True):
        self.status_code, self.from_cache, self.saves, self.calls = status_code, from_cache, saves, []

    def get(self, path, params=None):
        hit = self.from_cache or (self.saves and (path, params) in self.calls)
        self.calls.append((path, params))
        return SimpleNamespace(status_code=self.status_code, text="ไม่พบข้อมูล",
                               json=lambda: {"from_cache": hit})

    @property
    def asked(self):
        """คำขอที่ไม่ซ้ำ ตามลำดับ — แถวที่คำนวณใหม่ถูกเรียกสองครั้งเพื่อยืนยันว่าเก็บจริง"""
        return [c for i, c in enumerate(self.calls) if c not in self.calls[:i]]


@pytest.fixture(autouse=True)
def clean_app(monkeypatch):
    """คืน RATE_LIMIT และผู้ใช้ปลอมให้เหมือนเดิมเสมอ แม้เทสต์จะล้ม"""
    monkeypatch.setenv("RATE_LIMIT", "60/minute")
    monkeypatch.setattr(prefetch_cache, "ldd_source_for", lambda province: None)  # ไม่ขึ้นกับ .env ของเครื่อง
    yield
    main.app.dependency_overrides.pop(require_user, None)


@pytest.fixture
def run_cli(monkeypatch):
    """รัน main_cli ด้วย client ปลอม → คืน client ที่จดคำขอไว้"""
    monkeypatch.setenv("GEE_PROJECT", "test-project")
    client = FakeClient()
    client.connected = 0

    def fake_connect():
        client.connected += 1
        return client

    def _run(*argv):
        monkeypatch.setattr(prefetch_cache, "connect", fake_connect)
        monkeypatch.setattr("sys.argv", ["prefetch_cache.py", *argv])
        prefetch_cache.main_cli()
        return client
    _run.client = client
    return _run


def test_import_does_not_log_anyone_in(monkeypatch):
    # เดิมแค่ import ก็ตั้งผู้ใช้ปลอมกับ RATE_LIMIT ให้ทั้งโพรเซส เทสต์ที่ต้องได้ 401 จะพังตาม
    monkeypatch.delenv("RATE_LIMIT")
    importlib.reload(prefetch_cache)
    assert require_user not in main.app.dependency_overrides
    assert "RATE_LIMIT" not in prefetch_cache.os.environ


def test_connect_skips_login():
    client = prefetch_cache.connect()
    # จังหวัดที่ไม่มีจริงหยุดที่ 404 ก่อนแตะ Supabase/GEE · ถ้ายังไม่ได้ข้ามล็อกอินจะเป็น 401
    assert client.get("/recommend/NoSuchProvince").status_code == 404


def test_connect_lifts_rate_limit_before_main_is_imported(monkeypatch, tmp_path):
    # main อ่าน RATE_LIMIT ครั้งเดียวตอน import ตั้งทีหลังไม่มีผล · ใช้ main ปลอมที่จดค่าตอนถูก import
    (tmp_path / "main.py").write_text(
        "import os\nfrom fastapi import FastAPI\n"
        "app = FastAPI()\nseen = os.environ.get('RATE_LIMIT')\n", encoding="utf-8")
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "main")
    prefetch_cache.connect()
    assert sys.modules["main"].seen == "100000/minute"


def test_recommend_jobs_follow_year_order():
    assert prefetch_cache.build_jobs(["recommend"], [BKK], [2025, 2026]) == [
        ("recommend", BKK, None, 2025), ("recommend", BKK, None, 2026)]


def test_district_filter_limits_jobs():
    jobs = prefetch_cache.build_jobs(["district-recommend"], [BKK], [2025, 2026], ["NongChok"])
    assert jobs == [("district-recommend", BKK, "NongChok", 2025),
                    ("district-recommend", BKK, "NongChok", 2026)]


def test_no_district_filter_means_every_district():
    jobs = prefetch_cache.build_jobs(["district-recommend"], [BKK], [2025, 2026])
    assert [sum(j[3] == y for j in jobs) for y in (2025, 2026)] == [50, 50]


def test_district_filter_applies_only_where_the_name_exists():
    # Chalermphrakiet มีใน 5 จังหวัด แต่ไม่มีในกรุงเทพฯ
    jobs = prefetch_cache.build_jobs(["district-ndvi"], [BKK, "Buri Ram", "Nan"], [2025],
                                     ["Chalermphrakiet"])
    assert [(p, d) for _, p, d, _ in jobs] == [("Buri Ram", "Chalermphrakiet"),
                                              ("Nan", "Chalermphrakiet")]


@pytest.mark.parametrize("client,expected", [
    (FakeClient(from_cache=True), "cached"),
    (FakeClient(from_cache=False), "computed"),
])
def test_warm_one_status(client, expected):
    assert prefetch_cache.warm_one(client, "recommend", BKK, None, 2025)[0] == expected


def test_computed_but_not_saved_is_reported_as_failed(run_cli, capsys):
    # urban กับ recommend ตอบ 200 แม้เขียนลง Supabase ไม่ได้ ถ้านับว่าสำเร็จจะไม่มีใครรู้ว่าต้องรันใหม่
    run_cli.client.saves = False
    run_cli("--layer", "urban", "--only", BKK, "--years", "2026")
    out = capsys.readouterr().out
    assert "compute ใหม่ 0 · ล้มเหลว 1" in out
    assert "urban Bangkok Metropolis/2026 — error: คำนวณได้แต่ไม่ได้เก็บลงแคช" in out


def test_spots_not_checked_against_ldd_are_reported_as_failed(monkeypatch):
    """ผลแบบนี้ถูกเก็บก็จริง แต่ใช้ตอบได้แค่ชั่วโมงเดียว ถ้านับว่าสำเร็จ วันรุ่งขึ้นผู้ใช้คนแรกต้องรอคำนวณ"""
    monkeypatch.setattr(prefetch_cache, "ldd_source_for", lambda province: {"asset": "a"})
    for layer in ("recommend", "district-recommend"):
        status, _ = prefetch_cache.warm_one(FakeClient(), layer, BKK, "NongChok", 2025)
        assert status.startswith("error: ตรวจจุดกับ LDD ไม่สำเร็จ")
    assert prefetch_cache.warm_one(FakeClient(), "ndvi", BKK, None, 2025)[0] == "computed"


def test_exception_inside_an_endpoint_does_not_stop_the_run(monkeypatch, tmp_path):
    # Supabase ไม่ตอบระหว่างรัน 77 จังหวัด ต้องเสียแค่รายการนั้น ไม่ใช่หยุดทั้งรอบ
    (tmp_path / "main.py").write_text(
        "from fastapi import FastAPI\napp = FastAPI()\n"
        "@app.get('/ndvi/{province}')\ndef ndvi(province):\n    raise RuntimeError('timeout')\n",
        encoding="utf-8")
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "main")
    status, _ = prefetch_cache.warm_one(prefetch_cache.connect(), "ndvi", BKK, None, 2025)
    assert status.startswith("error: HTTP 500")


def test_warm_one_reports_404_as_error():
    status, _ = prefetch_cache.warm_one(FakeClient(404), "recommend", BKK, None, 2025)
    assert status.startswith("error: HTTP 404")


def test_recommend_request_sends_year_only():
    # ถ้าส่งน้ำหนักที่ต่างจากค่าเริ่มต้น endpoint จะข้ามแคช แล้วผลที่คำนวณไม่ถูกเก็บ
    client = FakeClient()
    prefetch_cache.warm_one(client, "recommend", BKK, None, 2025)
    prefetch_cache.warm_one(client, "district-recommend", BKK, "NongChok", 2026)
    assert client.asked == [
        ("/recommend/Bangkok Metropolis", {"year": 2025}),
        ("/recommend/Bangkok Metropolis/districts/NongChok", {"year": 2026})]


def test_layer_aliases_leave_recommend_out():
    assert prefetch_cache.expand_layers(["all"]) == ["ndvi", "lst", "urban"]
    assert prefetch_cache.expand_layers(["both"]) == ["ndvi", "lst"]
    # คงลำดับที่พิมพ์และตัดซ้ำ — recommend ต้องอยู่หลัง ndvi/lst ตามที่ผู้ใช้สั่ง
    assert prefetch_cache.expand_layers(["lst", "all", "recommend"]) == [
        "lst", "ndvi", "urban", "recommend"]


def _pilot_commands():
    block = prefetch_cache.__doc__.split("# รอบทดลอง")[1]
    return [shlex.split(x.split("prefetch_cache.py ")[1])
            for x in block.splitlines() if "python prefetch_cache.py" in x]


def test_pilot_commands_in_docstring(run_cli):
    # คำสั่งของรอบทดลองในคำอธิบายหัวไฟล์ต้องรันได้จริง และอุ่น NDVI/LST ก่อนจุดแนะนำ
    ranking, y2025, y2026 = _pilot_commands()
    assert y2025[:-1] == y2026[:-1] and y2025[-1] == "2025"
    asked = run_cli(*ranking).asked
    assert len(asked) == 77 and all(p.startswith("/analysis/urban-subset/") for p, _ in asked)
    assert {params["year"] for _, params in asked} == {2026}
    run_cli.client.calls.clear()
    client = run_cli(*y2026)
    assert [path for path, _ in client.asked] == [
        "/ndvi/Bangkok Metropolis", "/lst/Bangkok Metropolis",
        "/ndvi/Bangkok Metropolis/districts/NongChok",
        "/lst/Bangkok Metropolis/districts/NongChok",
        "/recommend/Bangkok Metropolis",
        "/recommend/Bangkok Metropolis/districts/NongChok"]
    assert {params["year"] for _, params in client.calls} == {2026}


@pytest.mark.parametrize("argv,message", [
    (["--layer", "district-recommend", "--only", BKK, "--district", "Nong Chok"], "Nong Chok"),
    (["--layer", "district-recommend", "--district", "NoSuchDistrict"], "NoSuchDistrict"),
    # NongChok มีจริงแต่ไม่ใช่ในจังหวัดที่เลือก
    (["--layer", "district-recommend", "--only", "Nan", "--district", "NongChok"], "NongChok"),
    # ไม่มีชั้นระดับอำเภอ = อำเภอที่สั่งจะไม่ถูกอุ่นเลย
    (["--layer", "recommend", "--only", BKK, "--district", "NongChok"], "--district"),
    (["--layer", "recommend", "--only", "Bangkok"], "Bangkok"),
])
def test_bad_place_stops_before_connecting(run_cli, capsys, argv, message):
    with pytest.raises(SystemExit) as stop:
        run_cli(*argv)
    assert stop.value.code == 1
    assert message in capsys.readouterr().out
    assert run_cli.client.connected == 0  # connect() คือจุดที่ต่อ GEE

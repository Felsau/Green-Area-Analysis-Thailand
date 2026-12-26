"""คำตอบ 429 ต้องมี header ของ CORS

ถ้าไม่มี เบราว์เซอร์จะบล็อกคำตอบ หน้าเว็บอ่านสถานะไม่ได้ จึงบอกผู้ใช้ว่าอินเทอร์เน็ตมีปัญหา
แล้วยิงซ้ำอีกหลายครั้ง ทั้งที่สาเหตุคือเรียกถี่เกินไป
"""
from fastapi.testclient import TestClient


def test_429_can_be_read_by_the_browser():
    import main

    origin = main.ALLOWED_ORIGINS[0]
    # ใช้ที่อยู่ของตัวเอง ไม่งั้นโควตาของเทสต์อื่นที่ใช้ client เดียวกันจะหมดตาม
    client = TestClient(main.app, client=("203.0.113.9", 50000))
    for _ in range(300):
        res = client.get("/health", headers={"Origin": origin})
        if res.status_code == 429:
            break
    assert res.status_code == 429
    assert res.headers["access-control-allow-origin"] == origin


def test_preflight_still_answered():
    import main

    client = TestClient(main.app, client=("203.0.113.10", 50000))
    res = client.options("/account/me", headers={
        "Origin": main.ALLOWED_ORIGINS[0],
        "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == main.ALLOWED_ORIGINS[0]

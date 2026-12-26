"""Auth dependency tests — require_user / require_admin (dependencies.py)

Mock ทุกอย่างที่แตะ Supabase จริง (SUPABASE_URL=None ปิด local JWKS path,
get_supabase()/supa_call ปลอมด้วย SimpleNamespace) — ไม่มี test ไหนยิง network จริง
รัน: cd green-area-backend && pytest tests/test_auth_dependencies.py -v
"""
import logging
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from supabase_auth.errors import AuthApiError, AuthRetryableError

import dependencies
from dependencies import require_admin, require_user


def _fake_user_response(user_id="uid-1", email="user@example.com"):
    return SimpleNamespace(user=SimpleNamespace(id=user_id, email=email))


class TestRequireUser:
    def test_no_authorization_header_raises_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        with pytest.raises(HTTPException) as exc:
            require_user(None)
        assert exc.value.status_code == 401

    def test_non_bearer_header_raises_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        with pytest.raises(HTTPException) as exc:
            require_user("Basic abc123")
        assert exc.value.status_code == 401

    def test_empty_bearer_token_raises_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        with pytest.raises(HTTPException) as exc:
            require_user("Bearer ")
        assert exc.value.status_code == 401

    def test_valid_token_via_network_fallback_returns_user(self, monkeypatch):
        # SUPABASE_URL=None → ข้าม local JWKS path ตรงไป network fallback
        # (โปรเจกต์จริงมี SUPABASE_URL ตั้งไว้ใน .env — ปิดที่นี่กันเทสต์ยิง JWKS จริง)
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        fake_client = SimpleNamespace(auth=SimpleNamespace(
            get_user=lambda token: _fake_user_response("uid-42", "a@b.com")))
        monkeypatch.setattr(dependencies, "get_supabase", lambda: fake_client)

        user = require_user("Bearer sometoken")
        assert user == {"id": "uid-42", "email": "a@b.com"}

    # ติดต่อ Supabase ไม่ได้ ≠ token ใช้ไม่ได้ — เดิมตอบ 401 เหมือนกันหมด หน้าเว็บจึงไม่ลองซ้ำ
    # และบอกผู้ใช้ให้เข้าสู่ระบบใหม่ทั้งที่ไม่ช่วย
    @pytest.mark.parametrize("err, status", [
        (RuntimeError("network down"), 503),
        (AuthRetryableError("connect timeout", 0), 503),
        (AuthApiError("over_request_rate_limit", 429, None), 503),
        (AuthApiError("server error", 500, None), 503),
        (AuthApiError("invalid JWT", 403, None), 401),
    ])
    def test_network_error_is_503_but_refused_token_is_401(self, monkeypatch, err, status):
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)

        def _raise(token):
            raise err
        monkeypatch.setattr(dependencies, "get_supabase",
                            lambda: SimpleNamespace(auth=SimpleNamespace(get_user=_raise)))

        with pytest.raises(HTTPException) as exc:
            require_user("Bearer sometoken")
        assert exc.value.status_code == status

    def test_network_no_user_returns_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        fake_client = SimpleNamespace(auth=SimpleNamespace(
            get_user=lambda token: SimpleNamespace(user=None)))
        monkeypatch.setattr(dependencies, "get_supabase", lambda: fake_client)

        with pytest.raises(HTTPException) as exc:
            require_user("Bearer sometoken")
        assert exc.value.status_code == 401


class TestLocalJwt:
    """ตรวจ token ในเครื่องด้วยกุญแจจริง (ES256 เหมือน Supabase) — ไม่ยิง network"""

    KEY = ec.generate_private_key(ec.SECP256R1())

    @pytest.fixture(autouse=True)
    def _local_key(self, monkeypatch):
        monkeypatch.setattr(dependencies, "SUPABASE_URL", "https://project.test")
        monkeypatch.setattr(dependencies, "_jwks_client", lambda: SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=self.KEY.public_key())))
        # มาถึงตรงนี้แปลว่าตรวจในเครื่องไม่จบ ซึ่งไม่ควรเกิดในชุดนี้
        monkeypatch.setattr(dependencies, "get_supabase", lambda: pytest.fail("ไม่ควรถาม Supabase"))

    def _token(self, iat=-5, exp=3600, aud="authenticated", key=None):
        now = int(time.time())
        return jwt.encode({"sub": "uid-1", "email": "user@example.com", "aud": aud,
                           "iat": now + iat, "exp": now + exp}, key or self.KEY, algorithm="ES256")

    def test_valid_token(self):
        assert require_user(f"Bearer {self._token()}") == {"id": "uid-1", "email": "user@example.com"}

    # นาฬิกาเซิร์ฟเวอร์ช้ากว่า Supabase → token ที่เพิ่งออกดูเหมือนออกในอนาคต ต้องไม่โดน 401
    @pytest.mark.parametrize("ahead", [2, 180, 900])
    def test_token_issued_ahead_of_server_clock_is_accepted(self, ahead):
        assert require_user(f"Bearer {self._token(iat=ahead, exp=ahead + 3600)}")["id"] == "uid-1"

    def test_just_expired_token_is_accepted_within_leeway(self):
        assert require_user(f"Bearer {self._token(iat=-3610, exp=-10)}")["id"] == "uid-1"

    @pytest.mark.parametrize("token_args, reason", [
        ({"iat": -3900, "exp": -300}, "ExpiredSignatureError"),
        ({"aud": "anon"}, "InvalidAudienceError"),
        ({"key": ec.generate_private_key(ec.SECP256R1())}, "InvalidSignatureError"),
    ])
    def test_bad_token_is_401_and_reason_is_logged(self, caplog, token_args, reason):
        token = self._token(**token_args)
        with caplog.at_level(logging.WARNING), pytest.raises(HTTPException) as exc:
            require_user(f"Bearer {token}")
        assert exc.value.status_code == 401
        assert reason in caplog.text
        assert "exp" in caplog.text                      # เห็นเวลาเทียบนาฬิกาเครื่อง
        assert token not in caplog.text and "user@example.com" not in caplog.text

    def test_keys_and_supabase_both_unreachable_is_503(self, monkeypatch):
        def _down(*_):
            raise ConnectionError("no route")
        monkeypatch.setattr(dependencies, "_jwks_client",
                            lambda: SimpleNamespace(get_signing_key_from_jwt=_down))
        monkeypatch.setattr(dependencies, "get_supabase", _down)
        with pytest.raises(HTTPException) as exc:
            require_user(f"Bearer {self._token()}")
        assert exc.value.status_code == 503


class TestRequireAdminOrUser:
    def test_valid_admin_token_passes(self, monkeypatch):
        monkeypatch.setattr(dependencies, "ADMIN_TOKEN", "secret-token")
        require_admin(x_admin_token="secret-token", authorization=None)  # ไม่ raise = ผ่าน

    def test_wrong_admin_token_and_no_auth_raises_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "ADMIN_TOKEN", "secret-token")
        with pytest.raises(HTTPException) as exc:
            require_admin(x_admin_token="wrong", authorization=None)
        assert exc.value.status_code == 401

    def test_authenticated_admin_role_passes(self, monkeypatch):
        monkeypatch.setattr(dependencies, "ADMIN_TOKEN", "secret-token")
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        fake_client = SimpleNamespace(auth=SimpleNamespace(
            get_user=lambda token: _fake_user_response("admin-uid")))
        monkeypatch.setattr(dependencies, "get_supabase", lambda: fake_client)
        monkeypatch.setattr(dependencies, "supa_call",
            lambda fn, **kw: SimpleNamespace(data=[{"role": "admin"}]))

        require_admin(x_admin_token=None, authorization="Bearer sometoken")  # ไม่ raise = ผ่าน

    def test_authenticated_non_admin_raises_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "ADMIN_TOKEN", "secret-token")
        monkeypatch.setattr(dependencies, "SUPABASE_URL", None)
        fake_client = SimpleNamespace(auth=SimpleNamespace(
            get_user=lambda token: _fake_user_response("user-uid")))
        monkeypatch.setattr(dependencies, "get_supabase", lambda: fake_client)
        monkeypatch.setattr(dependencies, "supa_call",
            lambda fn, **kw: SimpleNamespace(data=[{"role": "user"}]))

        with pytest.raises(HTTPException) as exc:
            require_admin(x_admin_token=None, authorization="Bearer sometoken")
        assert exc.value.status_code == 401

    def test_nothing_provided_raises_401(self, monkeypatch):
        monkeypatch.setattr(dependencies, "ADMIN_TOKEN", "secret-token")
        with pytest.raises(HTTPException) as exc:
            require_admin(x_admin_token=None, authorization=None)
        assert exc.value.status_code == 401


class TestRequireAdminName:
    """D7: ชื่อเดิม require_admin_or_user ชวนเข้าใจว่าผู้ใช้ทั่วไปเข้าได้ ทั้งที่ต้องเป็น
    แอดมินทั้งสองทาง → เปลี่ยนเป็น require_admin · route ที่กั้นสิทธิ์ต้องใช้ชื่อใหม่"""

    def test_old_name_removed(self):
        assert hasattr(dependencies, "require_admin")
        assert not hasattr(dependencies, "require_admin_or_user")

    def test_admin_routes_depend_on_require_admin(self):
        import main
        guarded = {("DELETE", "/cache"), ("DELETE", "/cache/{province_name}"),
                   ("GET", "/admin/saved-areas")}
        found = set()
        for route in main.app.routes:
            for method in getattr(route, "methods", None) or ():
                if (method, route.path) in guarded:
                    calls = [d.call for d in route.dependant.dependencies]
                    assert getattr(dependencies, "require_admin", None) in calls
                    found.add((method, route.path))
        assert found == guarded

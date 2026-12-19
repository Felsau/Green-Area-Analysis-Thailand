"""บัญชีทดสอบที่ใช้ร่วมกัน: ผู้ทดสอบคนเดียวต้องลบหรือแก้บัญชีไม่ได้ เพราะทุกคนใช้บัญชีเดียวกัน"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

SHARED = "Tester@Example.com"


@pytest.fixture
def client(monkeypatch):
    import main
    from dependencies import require_user
    calls = []
    monkeypatch.setenv("SHARED_ACCOUNT_EMAILS", f" other@x.com , {SHARED} ")
    monkeypatch.setattr("routers.account.supa_call",
                        lambda fn, **kw: calls.append("supa") or SimpleNamespace(data=[]))
    monkeypatch.setattr("routers.account.get_supabase",
                        lambda: calls.append("admin") or (_ for _ in ()).throw(AssertionError("must not delete")))

    def as_user(email):
        main.app.dependency_overrides[require_user] = lambda: {"id": "u1", "email": email}
    yield TestClient(main.app), as_user, calls
    main.app.dependency_overrides.pop(require_user, None)


def test_shared_account_cannot_be_deleted(client):
    c, as_user, calls = client
    as_user("tester@example.com")  # case-insensitive match
    r = c.delete("/account/me")
    assert r.status_code == 403
    assert "ใช้ร่วมกัน" in r.json()["detail"]
    assert calls == []


def test_shared_account_cannot_change_profile(client):
    c, as_user, calls = client
    as_user(SHARED)
    r = c.patch("/account/me", json={"display_name": "x"})
    assert r.status_code == 403
    assert calls == []


def test_other_accounts_unaffected(client):
    from routers.account import is_shared_account
    assert is_shared_account("someone@x.com") is False
    assert is_shared_account(None) is False
    assert is_shared_account("other@x.com") is True


def test_unset_env_locks_nobody(monkeypatch):
    from routers.account import is_shared_account
    monkeypatch.delenv("SHARED_ACCOUNT_EMAILS", raising=False)
    assert is_shared_account("tester@example.com") is False

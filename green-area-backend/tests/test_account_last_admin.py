"""The last admin must not be able to delete their own account (no admin would remain)."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    import main
    from dependencies import require_user
    deleted = []
    state = {"admins": []}

    def fake_supa(fn, **kw):
        class Q:
            def __init__(self):
                self.eqs = {}

            def table(self, _name):
                return self

            def select(self, *_a, **_k):
                return self

            def limit(self, *_a):
                return self

            def eq(self, col, val):
                self.eqs[col] = val
                return self

            def execute(self):
                if "id" in self.eqs:   # my own profile
                    role = "admin" if self.eqs["id"] in state["admins"] else "user"
                    return SimpleNamespace(data=[{"role": role}])
                return SimpleNamespace(data=[{"id": a} for a in state["admins"]])
        return fn(Q())

    monkeypatch.delenv("SHARED_ACCOUNT_EMAILS", raising=False)
    monkeypatch.setattr("routers.account.supa_call", fake_supa)
    monkeypatch.setattr("routers.account.get_supabase", lambda: SimpleNamespace(
        auth=SimpleNamespace(admin=SimpleNamespace(delete_user=deleted.append))))
    main.app.dependency_overrides[require_user] = lambda: {"id": "u1", "email": "a@x.com"}
    yield TestClient(main.app), state, deleted
    main.app.dependency_overrides.pop(require_user, None)


def test_last_admin_cannot_delete_self(client):
    c, state, deleted = client
    state["admins"] = ["u1"]
    r = c.delete("/account/me")
    assert r.status_code == 400
    assert deleted == []


def test_admin_can_delete_self_when_another_admin_remains(client):
    c, state, deleted = client
    state["admins"] = ["u1", "u2"]
    assert c.delete("/account/me").status_code == 200
    assert deleted == ["u1"]


def test_normal_user_can_delete_self(client):
    c, state, deleted = client
    state["admins"] = ["u2"]
    assert c.delete("/account/me").status_code == 200
    assert deleted == ["u1"]

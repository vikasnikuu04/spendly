import pytest
import app as app_module
from database import db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def login(client):
    return client.post("/login", data={"email": "demo@spendly.com", "password": "demo123"})


def test_logged_out_redirects_to_login(client):
    resp = client.get("/analytics")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/login")


def test_logged_in_sees_coming_soon(client):
    login(client)
    resp = client.get("/analytics")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "COMING SOON" in html and "Advanced Analytics" in html


def test_navbar_analytics_only_when_logged_in(client):
    assert "/analytics" not in client.get("/login").get_data(as_text=True)
    login(client)
    assert "/analytics" in client.get("/profile").get_data(as_text=True)


def test_active_state_on_analytics_only(client):
    login(client)
    html = client.get("/analytics").get_data(as_text=True)
    assert 'href="/analytics" class="active"' in html
    assert 'href="/profile" class="active"' not in html

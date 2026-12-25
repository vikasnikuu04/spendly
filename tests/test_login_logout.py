import pytest

import app as app_module
from database import db

ERROR = b"Invalid email or password."


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def login(client, email="demo@spendly.com", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})


def test_get_login(client):
    assert client.get("/login").status_code == 200


def test_demo_login_redirects_to_home(client):
    resp = login(client)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")
    with client.session_transaction() as sess:
        assert isinstance(sess["user_id"], int)


def test_email_case_insensitive(client):
    assert login(client, email="  Demo@Spendly.com ").status_code == 302


def test_newly_registered_user_can_login(client):
    db.create_user("New User", "new@example.com", "password123")
    assert login(client, "new@example.com", "password123").status_code == 302


@pytest.mark.parametrize(
    "email, password",
    [("demo@spendly.com", "wrongpass"), ("nobody@example.com", "demo123")],
)
def test_bad_credentials_generic_error(client, email, password):
    resp = login(client, email, password)
    assert resp.status_code == 200
    assert ERROR in resp.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_failed_login_keeps_email_not_password(client):
    resp = login(client, "demo@spendly.com", "wrongpass99")
    assert b'value="demo@spendly.com"' in resp.data
    assert b"wrongpass99" not in resp.data


def test_sql_injection_email(client):
    resp = login(client, "' OR 1=1 --", "x")
    assert resp.status_code == 200
    assert ERROR in resp.data


def test_login_page_redirects_when_logged_in(client):
    login(client)
    resp = client.get("/login")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")


def test_navbar_logged_out(client):
    html = client.get("/").data
    assert b"Sign in" in html
    assert b"Get started" in html
    assert b"Sign out" not in html


def test_navbar_logged_in(client):
    login(client)
    html = client.get("/").data
    assert b"Sign out" in html
    assert b"Get started" not in html


def test_logout_clears_session(client):
    login(client)
    resp = client.get("/logout")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")
    with client.session_transaction() as sess:
        assert "user_id" not in sess
    assert client.get("/login").status_code == 200


def test_logout_anonymous(client):
    resp = client.get("/logout")
    assert resp.status_code == 302


def test_registered_notice_still_shown(client):
    assert b"Account created" in client.get("/login?registered=1").data


def test_no_welcome_message_after_login(client):
    resp = client.post(
        "/login",
        data={"email": "demo@spendly.com", "password": "demo123"},
        follow_redirects=True,
    )
    assert b"Welcome back!" not in resp.data
    assert b"Sign out" in resp.data


def test_profile_page_shows_sign_out(client):
    login(client)
    html = client.get("/profile").data
    assert b"Sign out" in html


def test_register_redirects_when_logged_in(client):
    login(client)
    for resp in (
        client.get("/register"),
        client.post("/register", data={"name": "X", "email": "x@y.com", "password": "password123", "confirm_password": "password123"}),
    ):
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/profile")
    assert db.get_user_by_email("x@y.com") is None

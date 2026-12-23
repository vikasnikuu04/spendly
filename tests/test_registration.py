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


def user_count():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


def post(client, name="Jane Doe", email="jane@example.com", password="password123", confirm=None):
    return client.post(
        "/register",
        data={
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": confirm if confirm is not None else password,
        },
    )


def test_get_register(client):
    assert client.get("/register").status_code == 200


def test_valid_signup(client):
    before = user_count()
    resp = post(client)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
    assert user_count() == before + 1
    user = db.get_user_by_email("jane@example.com")
    assert user["password_hash"] != "password123"
    assert user["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_login_shows_notice_after_signup(client):
    resp = client.get("/login?registered=1")
    assert b"Account created" in resp.data


def test_duplicate_email_case_insensitive(client):
    post(client, email="a@x.com")
    before = user_count()
    resp = post(client, email="A@X.com")
    assert resp.status_code == 200
    assert b"already exists" in resp.data
    assert user_count() == before


def test_demo_email_rejected(client):
    before = user_count()
    resp = post(client, email="demo@spendly.com")
    assert b"already exists" in resp.data
    assert user_count() == before


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"password": "short12"}, b"at least 8"),
        ({"name": "   "}, b"full name"),
        ({"email": "foo"}, b"valid email"),
    ],
)
def test_validation_errors(client, kwargs, message):
    before = user_count()
    resp = post(client, **kwargs)
    assert resp.status_code == 200
    assert message in resp.data
    assert user_count() == before


def test_password_mismatch(client):
    before = user_count()
    resp = post(client, password="password123", confirm="password124")
    assert resp.status_code == 200
    assert b"do not match" in resp.data
    assert user_count() == before


def test_form_repopulated_without_password(client):
    resp = post(client, name="Jane", email="bad", password="secretpw1")
    assert b'value="Jane"' in resp.data
    assert b'value="bad"' in resp.data
    assert b"secretpw1" not in resp.data


def test_name_is_escaped(client):
    post(client, name="<script>alert(1)</script>", email="bad")
    resp = post(client, name="<script>alert(1)</script>", email="bad")
    assert b"<script>alert(1)</script>" not in resp.data
    assert b"&lt;script&gt;" in resp.data


def test_sql_injection_email_safe(client):
    before = user_count()
    resp = post(client, email="' OR 1=1 --")
    assert resp.status_code == 200
    assert user_count() == before

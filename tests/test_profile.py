import pathlib
import re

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
    return client.post(
        "/login", data={"email": "demo@spendly.com", "password": "demo123"}
    )


def test_profile_requires_login(client):
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_profile_ok_when_logged_in(client):
    login(client)
    assert client.get("/profile").status_code == 200


def test_profile_content(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "Demo User" in html
    assert "demo@spendly.com" in html
    assert html.count('class="stat-card"') >= 3
    assert html.count("<tbody>") == 1
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    assert body.count("<tr>") >= 3
    assert html.count('class="cat-row"') >= 3


def test_navbar_shows_logged_in_state(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "Sign out" in html
    assert 'class="nav-user">Demo User' in html


def test_profile_template_has_no_hex_or_inline_styles():
    src = pathlib.Path("templates/profile.html").read_text()
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", src)
    assert "style=" not in src

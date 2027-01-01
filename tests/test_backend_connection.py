import pytest

import app as app_module
from database import db, queries


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def seed_user_id():
    return db.get_user_by_email("demo@spendly.com")["id"]


def login(client, email="demo@spendly.com", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})


def new_user(client):
    uid = db.create_user("Fresh Person", "fresh@example.com", "password123")
    login(client, "fresh@example.com", "password123")
    return uid


# ---- unit tests ---------------------------------------------------- #

def test_get_user_by_id(client):
    user = queries.get_user_by_id(seed_user_id())
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert len(user["member_since"].split()) == 2


def test_get_user_by_id_missing(client):
    assert queries.get_user_by_id(9999) is None


def test_summary_stats(client):
    s = queries.get_summary_stats(seed_user_id())
    assert s["total_spent"] == pytest.approx(6214.74)
    assert s["transaction_count"] == 8
    assert s["top_category"] == "Shopping"


def test_summary_stats_empty(client):
    uid = new_user(client)
    assert queries.get_summary_stats(uid) == {
        "total_spent": 0, "transaction_count": 0, "top_category": "—"}


def test_recent_transactions_newest_first(client):
    rows = queries.get_recent_transactions(seed_user_id())
    assert len(rows) == 8
    assert [r["date"] for r in rows] == sorted((r["date"] for r in rows), reverse=True)
    assert set(rows[0]) == {"id", "date", "description", "category", "amount"}


def test_recent_transactions_limit_and_empty(client):
    assert len(queries.get_recent_transactions(seed_user_id(), limit=3)) == 3
    uid = new_user(client)
    assert queries.get_recent_transactions(uid) == []


def test_category_breakdown(client):
    rows = queries.get_category_breakdown(seed_user_id())
    assert len(rows) == 7
    amounts = [r["amount"] for r in rows]
    assert amounts == sorted(amounts, reverse=True)
    assert all(isinstance(r["pct"], int) for r in rows)
    assert sum(r["pct"] for r in rows) == 100


def test_category_breakdown_empty(client):
    uid = new_user(client)
    assert queries.get_category_breakdown(uid) == []


def test_queries_are_scoped_per_user(client):
    uid = new_user(client)
    assert queries.get_summary_stats(uid)["transaction_count"] == 0
    assert queries.get_summary_stats(seed_user_id())["transaction_count"] == 8


# ---- route tests --------------------------------------------------- #

def test_profile_redirects_when_logged_out(client):
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_profile_shows_real_data(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "Demo User" in html and "demo@spendly.com" in html
    assert "₹6,214.74" in html
    assert html.index("Dinner out") < html.index("New shoes")
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    assert body.count("<tr>") == 8
    assert html.count('class="cat-row"') == 7


def test_profile_for_new_user_has_empty_state(client):
    new_user(client)
    resp = client.get("/profile")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Fresh Person" in html
    assert "₹0.00" in html
    assert "No expenses yet." in html
    assert html.count('class="cat-row"') == 0


def test_profile_with_deleted_user_redirects(client):
    login(client)
    conn = db.get_db()
    conn.execute("DELETE FROM expenses")
    conn.execute("DELETE FROM users")
    conn.commit()
    conn.close()
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")

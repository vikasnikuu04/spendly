from datetime import date

import pytest

import app as app_module
from database import db

CATEGORIES = app_module.EXPENSE_CATEGORIES
SEED_COUNT = 8


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def login(client, email="demo@spendly.com", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})


@pytest.fixture
def auth(client):
    login(client)
    return client


def uid(email="demo@spendly.com"):
    return db.get_user_by_email(email)["id"]


def first_expense_id(user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT id FROM expenses WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchone()[0]
    finally:
        conn.close()


def row(expense_id):
    conn = db.get_db()
    try:
        return dict(conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone())
    finally:
        conn.close()


def expense_count():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    finally:
        conn.close()


def valid_form(**overrides):
    data = {
        "amount": "99.50",
        "category": "Bills",
        "date": date.today().isoformat(),
        "description": "Edited",
    }
    data.update(overrides)
    return data


def edit(client, expense_id, **overrides):
    return client.post(f"/expenses/{expense_id}/edit", data=valid_form(**overrides))


def other_user_expense():
    other = db.create_user("Other", "other@example.com", "secret123")
    return db.create_expense(other, 10.0, "Food", "2026-01-01", "theirs")


# ---------------- auth / ownership ---------------- #

def test_logged_out_redirects(client):
    eid = first_expense_id(uid())
    for r in (client.get(f"/expenses/{eid}/edit"), edit(client, eid)):
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/login")


def test_nonexistent_id_404(auth):
    assert auth.get("/expenses/99999/edit").status_code == 404
    assert edit(auth, 99999).status_code == 404


def test_other_users_expense_404_and_unchanged(auth):
    other_id = other_user_expense()
    before = row(other_id)
    assert auth.get(f"/expenses/{other_id}/edit").status_code == 404
    assert edit(auth, other_id).status_code == 404
    assert row(other_id) == before


# ---------------- GET ---------------- #

def test_get_prefilled(auth):
    eid = first_expense_id(uid())
    r = auth.get(f"/expenses/{eid}/edit")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    cur = row(eid)
    assert f'value="{cur["amount"]:.2f}"' in html
    assert f'value="{cur["date"]}"' in html
    assert f'value="{cur["description"]}"' in html
    assert f'<option value="{cur["category"]}" selected>' in html
    assert f'action="/expenses/{eid}/edit"' in html


# ---------------- valid edit ---------------- #

def test_valid_edit_updates_and_redirects(auth):
    eid = first_expense_id(uid())
    r = edit(auth, eid)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/profile")
    cur = row(eid)
    assert cur["amount"] == 99.5
    assert cur["category"] == "Bills"
    assert cur["description"] == "Edited"
    assert cur["user_id"] == uid()
    assert expense_count() == SEED_COUNT


def test_blank_description_saves(auth):
    eid = first_expense_id(uid())
    assert edit(auth, eid, description="").status_code == 302
    assert row(eid)["description"] == ""


def test_profile_reflects_edit(auth):
    eid = first_expense_id(uid())
    edit(auth, eid, amount="1.00", description="Zzz unique")
    html = auth.get("/profile").get_data(as_text=True)
    assert "Zzz unique" in html
    assert f'href="/expenses/{eid}/edit"' in html


# ---------------- invalid input ---------------- #

@pytest.mark.parametrize("overrides", [
    {"amount": ""}, {"amount": "abc"}, {"amount": "0"}, {"amount": "-5"},
    {"amount": "nan"}, {"amount": "inf"},
    {"date": "not-a-date"}, {"date": ""},
    {"category": "Nope"}, {"category": ""},
    {"description": "x" * 201},
])
def test_invalid_input_rejected(auth, overrides):
    eid = first_expense_id(uid())
    before = row(eid)
    r = edit(auth, eid, **overrides)
    assert r.status_code == 200
    assert b"auth-error" in r.data
    assert row(eid) == before


def test_failed_submit_keeps_values(auth):
    eid = first_expense_id(uid())
    r = edit(auth, eid, amount="-1", description="keep me")
    assert "keep me" in r.get_data(as_text=True)


def test_sql_injection_stored_as_data(auth):
    eid = first_expense_id(uid())
    payload = "x'); DROP TABLE expenses;--"
    assert edit(auth, eid, description=payload).status_code == 302
    assert row(eid)["description"] == payload
    assert expense_count() == SEED_COUNT


# ---------------- DB helper / stubs ---------------- #

def test_update_expense_wrong_user_returns_false(client):
    eid = first_expense_id(uid())
    other = db.create_user("Other", "other@example.com", "secret123")
    assert db.update_expense(eid, other, 1.0, "Food", "2026-01-01", "x") is False
    assert db.get_expense(eid, other) is None


def test_delete_stub_unchanged(auth):
    r = auth.get("/expenses/1/delete")
    assert r.status_code == 200
    assert b"Step 9" in r.data


def test_profile_stats_and_breakdown_reflect_edit(auth):
    from database import queries
    user = uid()
    eid = first_expense_id(user)
    old = row(eid)
    before = queries.get_summary_stats(user)
    edit(auth, eid, amount="1.00", category="Other")
    after = queries.get_summary_stats(user)
    assert after["transaction_count"] == before["transaction_count"]
    assert round(after["total_spent"], 2) == round(
        before["total_spent"] - old["amount"] + 1.0, 2
    )
    breakdown = {c["name"]: c["amount"] for c in queries.get_category_breakdown(user)}
    assert breakdown["Other"] >= 1.0
    assert "₹" in auth.get("/profile").get_data(as_text=True)

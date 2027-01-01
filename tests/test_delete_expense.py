import pytest

import app as app_module
from database import db, queries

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


def all_rows():
    conn = db.get_db()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM expenses ORDER BY id")]
    finally:
        conn.close()


def ids_for(user_id):
    return [r["id"] for r in all_rows() if r["user_id"] == user_id]


def row(expense_id):
    return next((r for r in all_rows() if r["id"] == expense_id), None)


def other_user_expense():
    other = db.create_user("Other", "other@example.com", "secret123")
    return db.create_expense(other, 10.0, "Food", "2026-01-01", "theirs")


# ---------------- auth / ownership ---------------- #

def test_logged_out_redirects_and_keeps_row(client):
    eid = ids_for(uid())[0]
    for r in (client.get(f"/expenses/{eid}/delete"),
              client.post(f"/expenses/{eid}/delete")):
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/login")
    assert len(all_rows()) == SEED_COUNT


def test_nonexistent_id_404(auth):
    assert auth.get("/expenses/99999/delete").status_code == 404
    assert auth.post("/expenses/99999/delete").status_code == 404


def test_other_users_expense_404_and_untouched(auth):
    other_id = other_user_expense()
    before = row(other_id)
    assert auth.get(f"/expenses/{other_id}/delete").status_code == 404
    assert auth.post(f"/expenses/{other_id}/delete").status_code == 404
    assert row(other_id) == before


# ---------------- GET confirmation ---------------- #

def test_get_shows_confirmation_and_does_not_delete(auth):
    eid = ids_for(uid())[0]
    cur = row(eid)
    r = auth.get(f"/expenses/{eid}/delete")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "₹" in html
    assert cur["category"] in html
    assert cur["date"] in html
    assert cur["description"] in html
    assert f'action="/expenses/{eid}/delete"' in html
    assert 'method="POST"' in html
    assert 'href="/profile"' in html
    assert row(eid) == cur
    assert len(all_rows()) == SEED_COUNT


# ---------------- POST delete ---------------- #

def test_post_deletes_and_redirects(auth):
    eid = ids_for(uid())[0]
    r = auth.post(f"/expenses/{eid}/delete")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/profile")
    assert row(eid) is None
    assert len(all_rows()) == SEED_COUNT - 1


def test_other_expenses_untouched(auth):
    eid = ids_for(uid())[0]
    before = [r for r in all_rows() if r["id"] != eid]
    auth.post(f"/expenses/{eid}/delete")
    assert all_rows() == before


def test_second_post_404(auth):
    eid = ids_for(uid())[0]
    assert auth.post(f"/expenses/{eid}/delete").status_code == 302
    assert auth.post(f"/expenses/{eid}/delete").status_code == 404
    assert len(all_rows()) == SEED_COUNT - 1


def test_stats_reflect_delete(auth):
    user = uid()
    eid = ids_for(user)[0]
    amount = row(eid)["amount"]
    before = queries.get_summary_stats(user)
    auth.post(f"/expenses/{eid}/delete")
    after = queries.get_summary_stats(user)
    assert after["transaction_count"] == before["transaction_count"] - 1
    assert after["total_spent"] == pytest.approx(before["total_spent"] - amount)


def test_deleting_last_expense_shows_empty_state(auth):
    user = uid()
    for eid in ids_for(user):
        assert auth.post(f"/expenses/{eid}/delete").status_code == 302
    r = auth.get("/profile")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "No expenses yet." in html
    assert queries.get_summary_stats(user)["transaction_count"] == 0
    assert queries.get_category_breakdown(user) == []


# ---------------- profile links ---------------- #

def test_profile_has_delete_link_next_to_edit(auth):
    html = auth.get("/profile").get_data(as_text=True)
    assert html.count('class="txn-delete"') == SEED_COUNT
    eid = ids_for(uid())[0]
    edit_pos = html.index(f'href="/expenses/{eid}/edit"')
    delete_pos = html.index(f'href="/expenses/{eid}/delete"')
    assert edit_pos < delete_pos


def test_edit_still_works(auth):
    eid = ids_for(uid())[0]
    assert auth.get(f"/expenses/{eid}/edit").status_code == 200


# ---------------- DB helper ---------------- #

def test_db_delete_expense_helper(client):
    user = uid()
    eid = ids_for(user)[0]
    assert db.delete_expense(eid, user) is True
    assert db.delete_expense(eid, user) is False
    other_id = other_user_expense()
    assert db.delete_expense(other_id, user) is False
    assert row(other_id) is not None


def test_breakdown_reflects_single_delete(auth):
    user = uid()
    target = next(r for r in all_rows() if r["user_id"] == user)
    before = {c["name"]: c["amount"] for c in queries.get_category_breakdown(user)}
    auth.post(f"/expenses/{target['id']}/delete")
    after = {c["name"]: c["amount"] for c in queries.get_category_breakdown(user)}
    expected = before[target["category"]] - target["amount"]
    if expected > 0.001:
        assert after[target["category"]] == pytest.approx(expected)
    else:
        assert target["category"] not in after

import re
from datetime import date

import pytest

import app as app_module
from database import db, queries

CATEGORIES = app_module.EXPENSE_CATEGORIES
SEED_TOTAL = 6214.74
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


def uid(email="demo@spendly.com"):
    return db.get_user_by_email(email)["id"]


def valid_form(**overrides):
    data = {
        "amount": "123.45",
        "category": "Food",
        "date": date.today().isoformat(),
        "description": "Test lunch",
    }
    data.update(overrides)
    return data


def post(client, **overrides):
    return client.post("/expenses/add", data=valid_form(**overrides))


def expense_count():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    finally:
        conn.close()


def rows_for(user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
    finally:
        conn.close()


@pytest.fixture
def auth(client):
    login(client)
    return client


# ---------------- auth guard ---------------- #

def test_logged_out_get_redirects_to_login(client):
    r = client.get("/expenses/add")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")


def test_logged_out_post_redirects_to_login_and_saves_nothing(client):
    r = post(client)
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert expense_count() == SEED_COUNT


# ---------------- GET form ---------------- #

class TestForm:
    def test_get_returns_200(self, auth):
        assert auth.get("/expenses/add").status_code == 200

    @pytest.mark.parametrize("field", ["amount", "category", "date", "description"])
    def test_form_has_field(self, auth, field):
        html = auth.get("/expenses/add").get_data(as_text=True)
        assert re.search(rf'name="{field}"', html), f"missing field {field}"

    def test_form_has_save_button_and_cancel_link(self, auth):
        html = auth.get("/expenses/add").get_data(as_text=True)
        assert 'type="submit"' in html or "<button" in html
        assert "Cancel" in html
        assert 'href="/profile"' in html

    def test_form_posts_to_add_expense(self, auth):
        html = auth.get("/expenses/add").get_data(as_text=True)
        assert re.search(r'<form[^>]*method="post"', html, re.I)

    def test_date_defaults_to_today(self, auth):
        html = auth.get("/expenses/add").get_data(as_text=True)
        assert f'name="date"' in html
        assert f'value="{date.today().isoformat()}"' in html

    def test_category_options_are_exactly_the_seven(self, auth):
        html = auth.get("/expenses/add").get_data(as_text=True)
        select = re.search(r"<select[^>]*>(.*?)</select>", html, re.S)
        assert select, "expected a category select"
        values = [v for v in re.findall(r'<option[^>]*value="([^"]*)"', select.group(1)) if v]
        assert sorted(values) == sorted(CATEGORIES)
        assert len(values) == 7


# ---------------- happy path ---------------- #

class TestValidSubmit:
    def test_redirects_to_profile(self, auth):
        r = post(auth)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/profile")

    def test_expense_stored_for_logged_in_user(self, auth):
        post(auth, amount="123.45", category="Transport", description="Cab ride")
        rows = rows_for(uid())
        assert len(rows) == SEED_COUNT + 1
        new = rows[-1]
        assert new["amount"] == pytest.approx(123.45)
        assert new["category"] == "Transport"
        assert new["date"] == date.today().isoformat()
        assert new["description"] == "Cab ride"

    def test_summary_stats_reflect_new_expense(self, auth):
        post(auth, amount="100.00")
        s = queries.get_summary_stats(uid())
        assert s["transaction_count"] == SEED_COUNT + 1
        assert s["total_spent"] == pytest.approx(SEED_TOTAL + 100.00)

    def test_new_expense_appears_on_profile(self, auth):
        post(auth, description="UniqueMarkerXYZ")
        html = auth.get("/profile").get_data(as_text=True)
        assert "UniqueMarkerXYZ" in html

    def test_new_expense_is_first_in_transactions(self, auth):
        post(auth, amount="5.00", date="2999-01-01", description="FutureTop")
        tx = queries.get_recent_transactions(uid())
        assert tx[0]["description"] == "FutureTop"

    def test_category_breakdown_reflects_new_expense(self, auth):
        before = {c["name"]: c["amount"] for c in queries.get_category_breakdown(uid())}
        post(auth, amount="50", category="Health")
        after = {c["name"]: c["amount"] for c in queries.get_category_breakdown(uid())}
        assert after["Health"] == pytest.approx(before.get("Health", 0) + 50)

    def test_amount_rounded_to_two_decimals(self, auth):
        post(auth, amount="10.129")
        assert rows_for(uid())[-1]["amount"] == pytest.approx(10.13)

    @pytest.mark.parametrize("category", CATEGORIES)
    def test_every_allowed_category_accepted(self, auth, category):
        r = post(auth, category=category)
        assert r.status_code == 302
        assert rows_for(uid())[-1]["category"] == category

    @pytest.mark.parametrize("desc", ["", "   "])
    def test_blank_description_saves(self, auth, desc):
        r = post(auth, description=desc)
        assert r.status_code == 302
        rows = rows_for(uid())
        assert len(rows) == SEED_COUNT + 1
        assert not (rows[-1]["description"] or "").strip()

    def test_missing_description_field_saves(self, auth):
        data = valid_form()
        del data["description"]
        r = auth.post("/expenses/add", data=data)
        assert r.status_code == 302
        assert len(rows_for(uid())) == SEED_COUNT + 1

    def test_description_of_exactly_200_chars_saves(self, auth):
        r = post(auth, description="a" * 200)
        assert r.status_code == 302
        assert len(rows_for(uid())) == SEED_COUNT + 1


# ---------------- validation ---------------- #

class TestValidation:
    @pytest.mark.parametrize("amount", ["", "   ", "abc", "0", "0.00", "-5", "nan", "inf", "-inf", "NaN", "Infinity"])
    def test_invalid_amount_rejected(self, auth, amount):
        r = post(auth, amount=amount)
        assert r.status_code == 200, "validation failure should re-render with 200"
        assert 'class="auth-error"' in r.get_data(as_text=True)
        assert expense_count() == SEED_COUNT

    def test_missing_amount_field_rejected(self, auth):
        data = valid_form()
        del data["amount"]
        r = auth.post("/expenses/add", data=data)
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    @pytest.mark.parametrize("bad_date", ["", "not-a-date", "2024-13-01", "2024-02-30", "01/02/2024", "2024-1-1x"])
    def test_invalid_date_rejected(self, auth, bad_date):
        r = post(auth, date=bad_date)
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    @pytest.mark.parametrize("bad_cat", ["", "Gambling", "food", "Other; DROP TABLE expenses", "  "])
    def test_invalid_category_rejected(self, auth, bad_cat):
        r = post(auth, category=bad_cat)
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    def test_missing_category_field_rejected(self, auth):
        data = valid_form()
        del data["category"]
        r = auth.post("/expenses/add", data=data)
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    def test_description_over_200_chars_rejected(self, auth):
        r = post(auth, description="a" * 201)
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    def test_description_very_long_rejected_without_500(self, auth):
        r = post(auth, description="x" * 5000)
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    def test_failed_submit_shows_error_message(self, auth):
        r = post(auth, amount="abc")
        html = r.get_data(as_text=True)
        assert 'class="auth-error"' in html
        assert "Please enter a valid amount." in html


# ---------------- sticky values ---------------- #

class TestPreservesValues:
    def test_bad_amount_keeps_other_values(self, auth):
        r = post(auth, amount="abc", category="Shopping", date="2024-05-17",
                 description="Sticky note")
        html = r.get_data(as_text=True)
        assert "abc" in html
        assert "2024-05-17" in html
        assert "Sticky note" in html
        sel = re.search(r'<option[^>]*value="Shopping"[^>]*>', html)
        assert sel and "selected" in sel.group(0), "category should stay selected"

    def test_bad_description_keeps_amount_and_date(self, auth):
        r = post(auth, amount="77.5", date="2024-06-01", description="b" * 250)
        html = r.get_data(as_text=True)
        assert "77.5" in html
        assert "2024-06-01" in html

    def test_bad_date_keeps_entered_text(self, auth):
        r = post(auth, date="garbage-date", description="keepme")
        html = r.get_data(as_text=True)
        assert "garbage-date" in html
        assert "keepme" in html


# ---------------- security ---------------- #

class TestSecurity:
    def test_sql_injection_in_description_stored_as_plain_data(self, auth):
        payload = "x'); DROP TABLE expenses; --"
        r = post(auth, description=payload)
        assert r.status_code == 302
        rows = rows_for(uid())
        assert rows[-1]["description"] == payload
        assert expense_count() == SEED_COUNT + 1
        conn = db.get_db()
        try:
            names = {t[0] for t in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        finally:
            conn.close()
        assert {"users", "expenses"} <= names

    @pytest.mark.parametrize("field", ["amount", "category", "date"])
    def test_sql_injection_in_other_fields_rejected_and_harmless(self, auth, field):
        r = post(auth, **{field: "1; DROP TABLE expenses; --"})
        assert r.status_code == 200
        assert expense_count() == SEED_COUNT

    def test_user_id_in_form_is_ignored(self, auth):
        other = db.create_user("Other Person", "other@example.com", "pw123456")
        auth.post("/expenses/add", data=valid_form(user_id=str(other)))
        assert len(rows_for(other)) == 0
        assert len(rows_for(uid())) == SEED_COUNT + 1

    def test_expense_not_visible_to_other_user(self, client):
        db.create_user("Second User", "second@example.com", "secret123")
        login(client)
        post(client, description="PrivateMarker42", amount="999")
        client.get("/logout")

        r = login(client, "second@example.com", "secret123")
        assert r.status_code in (200, 302)
        assert len(rows_for(uid("second@example.com"))) == 0
        s = queries.get_summary_stats(uid("second@example.com"))
        assert s["transaction_count"] == 0
        html = client.get("/profile").get_data(as_text=True)
        assert "PrivateMarker42" not in html

    def test_expense_row_owned_by_session_user(self, client):
        second = db.create_user("Second User", "second@example.com", "secret123")
        login(client, "second@example.com", "secret123")
        post(client, description="MineOnly")
        assert len(rows_for(second)) == 1
        assert rows_for(second)[0]["description"] == "MineOnly"
        assert len(rows_for(uid())) == SEED_COUNT


# ---------------- DB helper ---------------- #

def test_create_expense_helper_inserts_row(client):
    user_id = uid()
    db.create_expense(user_id, 42.5, "Bills", "2024-03-03", "helper")
    last = rows_for(user_id)[-1]
    assert last["amount"] == pytest.approx(42.5)
    assert last["category"] == "Bills"
    assert last["date"] == "2024-03-03"
    assert last["description"] == "helper"


# ---------------- profile link & stubs ---------------- #

def test_profile_links_to_add_expense(auth):
    html = auth.get("/profile").get_data(as_text=True)
    assert 'href="/expenses/add"' in html


def test_profile_empty_state_links_to_add_expense(client):
    db.create_user("Empty User", "empty@example.com", "secret123")
    login(client, "empty@example.com", "secret123")
    html = client.get("/profile").get_data(as_text=True)
    assert 'href="/expenses/add"' in html


def test_edit_stub_unchanged(auth):
    r = auth.get("/expenses/1/edit")
    assert r.status_code == 200
    assert b"Step 8" in r.data


def test_delete_stub_unchanged(auth):
    r = auth.get("/expenses/1/delete")
    assert r.status_code == 200
    assert b"Step 9" in r.data


# ---------------- hardening ---------------- #

def test_amount_above_maximum_rejected(auth):
    r = post(auth, amount="1e308")
    assert r.status_code == 200
    assert 'class="auth-error"' in r.get_data(as_text=True)
    assert expense_count() == SEED_COUNT


def test_amount_at_maximum_accepted(auth):
    r = post(auth, amount=str(app_module.MAX_EXPENSE_AMOUNT))
    assert r.status_code == 302
    assert expense_count() == SEED_COUNT + 1


def test_oversized_request_body_rejected(auth):
    r = post(auth, description="x" * 20000)
    assert r.status_code == 413
    assert expense_count() == SEED_COUNT


def test_session_cookie_is_samesite_lax(client):
    assert app_module.app.config["SESSION_COOKIE_SAMESITE"] == "Lax"

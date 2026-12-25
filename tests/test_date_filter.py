from datetime import date, timedelta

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


def login(client):
    return client.post("/login", data={"email": "demo@spendly.com", "password": "demo123"})


def uid():
    return db.get_user_by_email("demo@spendly.com")["id"]


def day(n):
    return date.today().replace(day=n).isoformat()


# Seed: d1 450 Food, d3 120.50 Transport, d5 1800 Bills, d8 650 Health,
# d12 499 Entertainment, d15 2299.99 Shopping, d18 75.25 Other, d22 320 Food


# ---------------- queries ---------------- #

def test_no_bounds_equals_unfiltered(client):
    s = queries.get_summary_stats(uid())
    assert s["total_spent"] == pytest.approx(6214.74)
    assert s["transaction_count"] == 8
    assert queries.get_summary_stats(uid(), date_from=None, date_to=None) == s


def test_from_is_inclusive(client):
    s = queries.get_summary_stats(uid(), date_from=day(15))
    assert s["transaction_count"] == 3  # d15, d18, d22
    assert s["total_spent"] == pytest.approx(2299.99 + 75.25 + 320)


def test_to_is_inclusive(client):
    s = queries.get_summary_stats(uid(), date_to=day(5))
    assert s["transaction_count"] == 3  # d1, d3, d5
    assert s["top_category"] == "Bills"


def test_both_bounds(client):
    tx = queries.get_recent_transactions(uid(), date_from=day(8), date_to=day(15))
    assert [t["amount"] for t in tx] == [2299.99, 499.00, 650.00]


def test_empty_range(client):
    s = queries.get_summary_stats(uid(), date_from="2000-01-01", date_to="2000-01-31")
    assert s == {"total_spent": 0, "transaction_count": 0, "top_category": "—"}
    assert queries.get_recent_transactions(uid(), date_from="2000-01-01", date_to="2000-01-31") == []
    assert queries.get_category_breakdown(uid(), date_from="2000-01-01", date_to="2000-01-31") == []


def test_filtered_pct_sums_to_100(client):
    cats = queries.get_category_breakdown(uid(), date_from=day(3), date_to=day(18))
    assert cats and sum(c["pct"] for c in cats) == 100


def test_other_users_excluded(client):
    other = db.create_user("Other", "other@example.com", "password123")
    conn = db.get_db()
    conn.execute(
        "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, 999, 'Food', ?)",
        (other, day(12)),
    )
    conn.commit()
    conn.close()
    s = queries.get_summary_stats(uid(), date_from=day(12), date_to=day(12))
    assert s["transaction_count"] == 1
    assert s["total_spent"] == pytest.approx(499.00)


def test_sql_injection_value_is_inert(client):
    # Bound as a plain string: "'" sorts before digits, so nothing is <= it.
    # An injection would have returned all 8 rows (or raised).
    s = queries.get_summary_stats(uid(), date_to="' OR 1=1 --")
    assert s["transaction_count"] == 0


# ---------------- parser ---------------- #

def test_parse_valid_and_blank():
    r = app_module._parse_date_filter({"from": "2026-12-01", "to": ""})
    assert r.start == date(2026, 12, 1) and r.end is None
    assert r.active is True and r.error is None
    r = app_module._parse_date_filter({"from": "", "to": ""})
    assert r.active is False and r.error is None


@pytest.mark.parametrize("args", [
    {"from": "garbage"},
    {"to": "2026-13-45"},
    {"from": "' OR 1=1 --"},
    {"from": "2026-12-31", "to": "2026-12-01"},
])
def test_parse_invalid(args):
    r = app_module._parse_date_filter(args)
    assert r.error and r.start is None and r.end is None and not r.active


def test_parse_normalises_unpadded():
    assert app_module._parse_date_filter({"from": "2026-1-5"}).start == date(2026, 1, 5)


# ---------------- route ---------------- #

def test_unauthenticated_redirects(client):
    r = client.get("/profile?from=2026-12-01")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_unfiltered_unchanged(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "₹6,214.74" in html
    assert html.count('class="cat-row"') == 7
    assert "Showing" not in html


def test_filtered_page(client):
    login(client)
    html = client.get(f"/profile?from={day(15)}&to={day(22)}").get_data(as_text=True)
    assert "₹2,695.24" in html
    assert "Shopping" in html
    assert f'value="{day(15)}"' in html and f'value="{day(22)}"' in html
    assert "Showing" in html
    assert "Groceries" not in html


def test_empty_range_page(client):
    login(client)
    html = client.get("/profile?from=2000-01-01&to=2000-01-31").get_data(as_text=True)
    assert "₹0.00" in html
    assert "No expenses in this date range." in html


@pytest.mark.parametrize("qs", [
    "from=garbage",
    "from=2026-12-31&to=2026-12-01",
    "from=%27+OR+1%3D1+--",
])
def test_invalid_input_shows_error_and_unfiltered(client, qs):
    login(client)
    r = client.get(f"/profile?{qs}")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert 'class="filter-error"' in html
    assert "₹6,214.74" in html


def test_blank_form_submission_is_unfiltered(client):
    login(client)
    html = client.get("/profile?from=&to=").get_data(as_text=True)
    assert "₹6,214.74" in html and 'class="filter-error"' not in html


def test_presets_and_clear_links(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    today = date.today()
    for label in ("This month", "Last 30 days", "This year", "All time"):
        assert label in html
    assert f"from={today.replace(day=1).isoformat()}" in html
    assert f"from={(today - timedelta(days=29)).isoformat()}" in html
    assert 'href="/profile">Clear</a>' in html

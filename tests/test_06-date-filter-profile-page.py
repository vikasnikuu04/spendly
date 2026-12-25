"""Spec-driven tests for Step 6: date-range filter on GET /profile."""
import html
import os
import re
from datetime import date, timedelta

import pytest

import app as app_module
from database import db, queries

SEED = [
    (1, 450.00),
    (3, 120.50),
    (5, 1800.00),
    (8, 650.00),
    (12, 499.00),
    (15, 2299.99),
    (18, 75.25),
    (22, 320.00),
]
TODAY = date.today()
OTHER_AMOUNT = 98765.43

PROFILE_TEMPLATE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "templates",
    "profile.html",
)


def d(day):
    return TODAY.replace(day=day)


def money(amount):
    return f"\u20b9{amount:,.2f}"


def expected(lo=None, hi=None):
    """Amounts of seed expenses within [lo, hi] (dates inclusive, None=open)."""
    out = []
    for day, amt in SEED:
        dt = d(day)
        if lo is not None and dt < lo:
            continue
        if hi is not None and dt > hi:
            continue
        out.append(amt)
    return out


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


@pytest.fixture
def auth_client(client):
    resp = client.post(
        "/login", data={"email": "demo@spendly.com", "password": "demo123"}
    )
    assert resp.status_code in (200, 302)
    return client


def get_profile(client, **params):
    return client.get("/profile", query_string=params)


def page(resp):
    return resp.get_data(as_text=True)


def user_id():
    return db.get_user_by_email("demo@spendly.com")["id"]


class TestAuthGuard:
    def test_unauthenticated_filtered_profile_redirects_to_login(self, client):
        resp = client.get("/profile?from=2026-12-01")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    def test_unauthenticated_unfiltered_profile_redirects_to_login(self, client):
        resp = client.get("/profile")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]


class TestUnfiltered:
    def test_no_params_shows_all_seed_data(self, auth_client):
        resp = get_profile(auth_client)
        assert resp.status_code == 200
        assert money(6214.74) in page(resp)

    def test_no_params_shows_every_seed_amount(self, auth_client):
        body = page(get_profile(auth_client))
        for _, amt in SEED:
            assert money(amt) in body, f"missing {amt}"

    def test_no_params_has_no_error_or_range_label(self, auth_client):
        body = page(get_profile(auth_client))
        assert "Showing " not in body
        assert "No expenses in this date range." not in body


class TestFilterForm:
    def test_form_has_date_inputs_apply_and_clear(self, auth_client):
        body = page(get_profile(auth_client))
        assert re.search(r'<input[^>]*type="date"[^>]*name="from"', body) or \
            re.search(r'<input[^>]*name="from"[^>]*type="date"', body)
        assert re.search(r'<input[^>]*type="date"[^>]*name="to"', body) or \
            re.search(r'<input[^>]*name="to"[^>]*type="date"', body)
        assert "Apply" in body
        assert "Clear" in body

    def test_form_uses_get_method_and_profile_action(self, auth_client):
        body = page(get_profile(auth_client))
        form = re.search(r"<form[^>]*>", body[body.find("Apply") - 2000:])
        forms = re.findall(r"<form[^>]*>", body)
        assert any(
            re.search(r'method="get"', f, re.I) and 'action="/profile"' in f
            for f in forms
        ), f"No GET form targeting /profile in {forms}"

    def test_clear_link_points_to_plain_profile(self, auth_client):
        body = page(get_profile(auth_client, **{"from": d(3).isoformat()}))
        m = re.search(r'<a[^>]*href="([^"]*)"[^>]*>\s*Clear', body)
        assert m, "Clear link not found"
        assert html.unescape(m.group(1)) == "/profile"

    def test_clear_returns_to_unfiltered_view(self, auth_client):
        filtered = get_profile(auth_client, **{"from": d(15).isoformat()})
        assert money(450.00) not in page(filtered)
        cleared = auth_client.get("/profile")
        assert money(6214.74) in page(cleared)
        assert money(450.00) in page(cleared)


class TestFilteredResults:
    def test_both_bounds_filter_total_and_rows(self, auth_client):
        lo, hi = d(3), d(12)
        resp = get_profile(
            auth_client, **{"from": lo.isoformat(), "to": hi.isoformat()}
        )
        assert resp.status_code == 200
        body = page(resp)
        inc = expected(lo, hi)
        assert money(sum(inc)) in body
        for amt in inc:
            assert money(amt) in body
        for amt in set(a for _, a in SEED) - set(inc):
            assert money(amt) not in body, f"{amt} should be excluded"

    def test_from_bound_is_inclusive(self, auth_client):
        body = page(get_profile(auth_client, **{"from": d(15).isoformat()}))
        assert money(2299.99) in body
        assert money(sum(expected(d(15), None))) in body
        assert money(1800.00) not in body

    def test_to_bound_is_inclusive(self, auth_client):
        body = page(get_profile(auth_client, to=d(5).isoformat()))
        assert money(1800.00) in body
        assert money(sum(expected(None, d(5)))) in body
        assert money(650.00) not in body

    def test_exact_single_day_range(self, auth_client):
        day = d(12).isoformat()
        body = page(get_profile(auth_client, **{"from": day, "to": day}))
        assert money(499.00) in body
        assert money(450.00) not in body
        assert money(2299.99) not in body

    def test_only_from_is_open_ended_upward(self, auth_client):
        body = page(get_profile(auth_client, **{"from": d(18).isoformat()}))
        assert money(75.25) in body
        assert money(320.00) in body
        assert money(sum(expected(d(18), None))) in body

    def test_only_to_is_open_ended_downward(self, auth_client):
        body = page(get_profile(auth_client, to=d(3).isoformat()))
        assert money(450.00) in body
        assert money(120.50) in body
        assert money(sum(expected(None, d(3)))) in body

    def test_range_label_shown_when_filtered(self, auth_client):
        body = page(
            get_profile(
                auth_client,
                **{"from": d(3).isoformat(), "to": d(12).isoformat()},
            )
        )
        assert "Showing" in body

    def test_inputs_prefilled_with_active_range(self, auth_client):
        lo, hi = d(3).isoformat(), d(12).isoformat()
        body = page(get_profile(auth_client, **{"from": lo, "to": hi}))
        assert f'value="{lo}"' in body
        assert f'value="{hi}"' in body

    def test_only_from_prefills_only_from(self, auth_client):
        lo = d(3).isoformat()
        body = page(get_profile(auth_client, **{"from": lo}))
        assert f'value="{lo}"' in body

    def test_filtered_category_pct_sums_to_100(self, auth_client):
        rows = queries.get_category_breakdown(
            user_id(), date_from=d(3).isoformat(), date_to=d(18).isoformat()
        )
        assert rows, "expected categories in range"
        total = sum(r["pct"] for r in rows)
        assert total == 100, f"pct sums to {total}"

    def test_unfiltered_category_pct_sums_to_100(self, auth_client):
        rows = queries.get_category_breakdown(user_id())
        assert sum(r["pct"] for r in rows) == 100

    def test_query_helpers_default_params_remain_optional(self, auth_client):
        uid = user_id()
        assert queries.get_summary_stats(uid) is not None
        assert queries.get_recent_transactions(uid) is not None
        assert queries.get_category_breakdown(uid) is not None


class TestEmptyRange:
    def test_empty_range_shows_zero_and_empty_message(self, auth_client):
        resp = get_profile(
            auth_client, **{"from": "2000-01-01", "to": "2000-01-31"}
        )
        assert resp.status_code == 200
        body = page(resp)
        assert money(0) in body
        assert "No expenses in this date range." in body
        assert "\u2014" in body, "expected em dash for top category"
        assert money(6214.74) not in body


class TestPresets:
    LABELS = ["This month", "Last 30 days", "This year", "All time"]

    def _href(self, body, label):
        m = re.search(
            r'<a[^>]*href="([^"]*)"[^>]*>\s*' + re.escape(label), body
        )
        assert m, f"preset link '{label}' not found"
        return html.unescape(m.group(1))

    @pytest.mark.parametrize("label", LABELS)
    def test_preset_links_present(self, auth_client, label):
        body = page(get_profile(auth_client))
        self._href(body, label)

    def test_this_month_preset_range(self, auth_client):
        href = self._href(page(get_profile(auth_client)), "This month")
        assert f"from={TODAY.replace(day=1).isoformat()}" in href
        assert f"to={TODAY.isoformat()}" in href

    def test_this_year_preset_range(self, auth_client):
        href = self._href(page(get_profile(auth_client)), "This year")
        assert f"from={TODAY.replace(month=1, day=1).isoformat()}" in href
        assert f"to={TODAY.isoformat()}" in href

    def test_last_30_days_preset_range(self, auth_client):
        href = self._href(page(get_profile(auth_client)), "Last 30 days")
        assert f"to={TODAY.isoformat()}" in href
        m = re.search(r"from=(\d{4}-\d{2}-\d{2})", href)
        assert m, f"no from in {href}"
        start = date.fromisoformat(m.group(1))
        assert TODAY - start in (timedelta(days=29), timedelta(days=30))

    def test_all_time_preset_has_no_date_bounds(self, auth_client):
        href = self._href(page(get_profile(auth_client)), "All time")
        assert "from=" not in href
        assert "to=" not in href

    def test_all_time_preset_shows_everything(self, auth_client):
        href = self._href(page(get_profile(auth_client)), "All time")
        resp = auth_client.get(href)
        assert resp.status_code == 200
        assert money(6214.74) in page(resp)

    def test_this_month_preset_followed_returns_month_data(self, auth_client):
        href = self._href(page(get_profile(auth_client)), "This month")
        resp = auth_client.get(href)
        assert resp.status_code == 200
        assert money(sum(expected(TODAY.replace(day=1), TODAY))) in page(resp)


class TestInvalidInput:
    @pytest.mark.parametrize(
        "params",
        [
            {"from": "garbage"},
            {"to": "garbage"},
            {"from": "garbage", "to": "also-bad"},
            {"from": "2026-13-45"},
            {"from": "2026-02-30"},
            {"from": "12/01/2026"},
            {"from": "2026-12-31", "to": "2026-12-01"},
            {"from": "' OR 1=1 --"},
            {"to": "' OR 1=1 --"},
            {"from": "2026-01-01'; DROP TABLE expenses; --"},
            {"from": "' OR '1'='1", "to": "' OR '1'='1"},
        ],
    )
    def test_invalid_input_returns_200_with_error_and_unfiltered_data(
        self, auth_client, params
    ):
        resp = get_profile(auth_client, **params)
        assert resp.status_code == 200
        body = page(resp)
        assert re.search(r"invalid|error", body, re.I), "expected error message"
        assert money(6214.74) in body, "expected unfiltered total"

    def test_sql_injection_does_not_damage_table(self, auth_client):
        get_profile(auth_client, **{"from": "x'; DROP TABLE expenses; --"})
        resp = get_profile(auth_client)
        assert money(6214.74) in page(resp)

    def test_from_after_to_does_not_filter(self, auth_client):
        body = page(
            get_profile(
                auth_client, **{"from": "2026-12-31", "to": "2026-12-01"}
            )
        )
        for _, amt in SEED:
            assert money(amt) in body

    def test_valid_filter_has_no_error_message(self, auth_client):
        body = page(get_profile(auth_client, **{"from": d(3).isoformat()}))
        assert not re.search(r"invalid date", body, re.I)

    def test_empty_param_values_treated_as_unfiltered(self, auth_client):
        resp = get_profile(auth_client, **{"from": "", "to": ""})
        assert resp.status_code == 200
        assert money(6214.74) in page(resp)


class TestIsolation:
    def test_other_users_expenses_never_included(self, auth_client):
        other = db.create_user("Other", "other@example.com", "pw12345")
        conn = db.get_db()
        try:
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description)"
                " VALUES (?, ?, ?, ?, ?)",
                (other, OTHER_AMOUNT, "Food", d(5).isoformat(), "other"),
            )
            conn.commit()
        finally:
            conn.close()
        for params in (
            {},
            {"from": d(1).isoformat(), "to": d(28).isoformat()},
            {"from": d(5).isoformat(), "to": d(5).isoformat()},
        ):
            body = page(get_profile(auth_client, **params))
            assert money(OTHER_AMOUNT) not in body, f"leak with {params}"

    def test_user_with_no_expenses_sees_zero_when_filtered(self, client):
        db.create_user("Empty", "empty@example.com", "pw12345")
        client.post(
            "/login", data={"email": "empty@example.com", "password": "pw12345"}
        )
        resp = get_profile(client, **{"from": d(1).isoformat()})
        assert resp.status_code == 200
        assert money(0) in page(resp)


class TestTemplateStyling:
    def _source(self):
        with open(PROFILE_TEMPLATE, encoding="utf-8") as f:
            return f.read()

    def test_no_inline_styles(self):
        assert not re.search(r"\sstyle\s*=", self._source(), re.I)

    def test_no_hardcoded_hex_colors(self):
        assert not re.search(
            r"(?<![\w&/])#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b(?=\s*[;\"')])",
            self._source(),
        )

    def test_template_extends_base(self):
        assert "{% extends" in self._source()
        assert "base.html" in self._source()

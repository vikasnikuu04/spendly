import math
import os
import sqlite3
from datetime import date, datetime, timedelta
from typing import NamedTuple

from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import queries
from database.db import (
    create_expense, create_user, delete_expense as db_delete_expense, get_db,
    get_expense, get_user_by_email, init_db, seed_db, update_expense,
)

EXPENSE_CATEGORIES = [
    "Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other",
]
MAX_DESCRIPTION_LENGTH = 200
MAX_EXPENSE_AMOUNT = 10_000_000

app = Flask(__name__)
# The fallback key is for local development only; set SECRET_KEY in production.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
# Mitigate cross-site form posts and oversized request bodies.
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


def _valid_email(email):
    local, sep, domain = email.partition("@")
    return bool(
        sep and local and "@" not in domain and "." in domain
        and not domain.startswith(".") and not domain.endswith(".")
        and " " not in email
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def fail(message):
        return render_template("register.html", error=message, name=name, email=email)

    if not name:
        return fail("Please enter your full name.")
    if not _valid_email(email):
        return fail("Please enter a valid email address.")
    if len(password) < 8:
        return fail("Password must be at least 8 characters.")
    if password != request.form.get("confirm_password", ""):
        return fail("Passwords do not match.")

    try:
        create_user(name, email, password)
    except sqlite3.IntegrityError:
        return fail("An account with this email already exists.")

    return redirect(url_for("login", registered=1))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html", registered=request.args.get("registered"))

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return render_template(
            "login.html", error="Invalid email or password.", email=email
        )

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


def _inr(amount):
    """Format a number as Indian Rupees, e.g. 1234.5 -> ₹1,234.50."""
    return f"₹{amount:,.2f}"


class DateFilter(NamedTuple):
    """Validated `from`/`to` range for the profile page (both inclusive)."""
    start: date | None = None
    end: date | None = None
    error: str | None = None

    @property
    def active(self):
        return bool(self.start or self.end)

    @property
    def label(self):
        def fmt(d):
            return d.strftime("%d %b %Y")
        if self.start and self.end:
            return f"{fmt(self.start)} – {fmt(self.end)}"
        if self.start:
            return f"From {fmt(self.start)}"
        if self.end:
            return f"Up to {fmt(self.end)}"
        return ""


def _parse_date_filter(args):
    """Validate the `from`/`to` query params (inclusive, YYYY-MM-DD).

    Blank values are treated as absent. A malformed value, or from > to,
    disables the filter and sets `error`.
    """
    parsed = {}
    for key in ("from", "to"):
        raw = args.get(key, "").strip()
        if not raw:
            continue
        try:
            parsed[key] = datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            return DateFilter(error="Please enter valid dates (YYYY-MM-DD).")
    start, end = parsed.get("from"), parsed.get("to")
    if start and end and start > end:
        return DateFilter(error="The start date must not be after the end date.")
    return DateFilter(start=start, end=end)


def _build_presets(today=None):
    """Quick-range links for the filter bar, all ending today."""
    today = today or date.today()

    def range_url(start):
        # `from` is a Python keyword, so it can't be passed as a kwarg directly.
        return url_for("profile", **{"from": start.isoformat(),
                                     "to": today.isoformat()})

    return [
        {"label": "This month", "url": range_url(today.replace(day=1))},
        {"label": "Last 30 days", "url": range_url(today - timedelta(days=29))},
        {"label": "This year", "url": range_url(today.replace(month=1, day=1))},
        {"label": "All time", "url": url_for("profile")},
    ]


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_row = queries.get_user_by_id(session["user_id"])
    if user_row is None:
        session.clear()
        return redirect(url_for("login"))
    user = dict(user_row)
    user["initials"] = "".join(w[0] for w in user["name"].split()[:2]).upper()

    date_filter = _parse_date_filter(request.args)
    date_from = date_filter.start.isoformat() if date_filter.start else None
    date_to = date_filter.end.isoformat() if date_filter.end else None

    # ---- SUBAGENT 1 SECTION: transaction history (start) ----
    transactions = [
        {**t, "amount": _inr(t["amount"])}
        for t in queries.get_recent_transactions(
            session["user_id"], date_from=date_from, date_to=date_to
        )
    ]
    # ---- SUBAGENT 1 SECTION: transaction history (end) ----

    # ---- SUBAGENT 2 SECTION: summary stats (start) ----
    _s = queries.get_summary_stats(
        session["user_id"], date_from=date_from, date_to=date_to
    )
    stats = {
        "total_spent": _inr(_s["total_spent"]),
        "transaction_count": _s["transaction_count"],
        "top_category": _s["top_category"],
    }
    # ---- SUBAGENT 2 SECTION: summary stats (end) ----

    # ---- SUBAGENT 3 SECTION: category breakdown (start) ----
    # width_class maps to .w-<n> in style.css (no inline styles allowed).
    categories = []
    for c in queries.get_category_breakdown(
        session["user_id"], date_from=date_from, date_to=date_to
    ):
        pct = c["pct"]
        step = 0 if pct <= 0 else min(100, max(5, int(round(pct / 5.0)) * 5))
        categories.append({
            "name": c["name"],
            "total": _inr(c["amount"]),
            "percent": pct,
            "width_class": f"w-{step}" if step else "w-0",
        })
    # ---- SUBAGENT 3 SECTION: category breakdown (end) ----

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
        date_filter=date_filter,
        presets=_build_presets(),
    )


@app.route("/analytics")
def analytics():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("analytics.html")


def _validate_expense_form(form):
    """Validate the add-expense form fields.

    Returns (amount, error). `amount` is the value rounded to 2 decimals when
    the form is valid; otherwise `amount` is None and `error` is a message.
    """
    try:
        amount = float(form["amount"])
    except ValueError:
        return None, "Please enter a valid amount."
    if not math.isfinite(amount) or amount <= 0:
        return None, "Amount must be greater than zero."
    if amount > MAX_EXPENSE_AMOUNT:
        return None, f"Amount must not exceed {_inr(MAX_EXPENSE_AMOUNT)}."

    if form["category"] not in EXPENSE_CATEGORIES:
        return None, "Please choose a category."

    try:
        datetime.strptime(form["date"], "%Y-%m-%d")
    except ValueError:
        return None, "Please enter a valid date (YYYY-MM-DD)."

    if len(form["description"]) > MAX_DESCRIPTION_LENGTH:
        return None, (
            f"Description must be {MAX_DESCRIPTION_LENGTH} characters or fewer."
        )
    return round(amount, 2), None


def _render_add_form(form, error=None):
    return render_template(
        "add_expense.html",
        categories=EXPENSE_CATEGORIES,
        max_description_length=MAX_DESCRIPTION_LENGTH,
        form=form,
        error=error,
    )


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if request.method == "GET":
        return _render_add_form({"date": date.today().isoformat()})

    form = {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", "").strip(),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }
    amount, error = _validate_expense_form(form)
    if error:
        return _render_add_form(form, error)

    create_expense(
        user_id=session["user_id"],
        amount=amount,
        category=form["category"],
        expense_date=form["date"],
        description=form["description"],
    )
    return redirect(url_for("profile"))


def _render_edit_form(expense_id, form, error=None):
    return render_template(
        "edit_expense.html",
        categories=EXPENSE_CATEGORIES,
        max_description_length=MAX_DESCRIPTION_LENGTH,
        expense_id=expense_id,
        form=form,
        error=error,
    )


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    expense = get_expense(id, session["user_id"])
    if expense is None:
        abort(404)

    if request.method == "GET":
        return _render_edit_form(id, {
            "amount": f"{expense['amount']:.2f}",
            "category": expense["category"],
            "date": expense["date"],
            "description": expense["description"] or "",
        })

    form = {
        key: request.form.get(key, "").strip()
        for key in ("amount", "category", "date", "description")
    }
    amount, error = _validate_expense_form(form)
    if error:
        return _render_edit_form(id, form, error)

    if not update_expense(
        id, session["user_id"], amount, form["category"],
        form["date"], form["description"],
    ):
        abort(404)
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["GET", "POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    expense = get_expense(id, session["user_id"])
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "delete_expense.html", expense=expense, amount=_inr(expense["amount"])
        )

    if not db_delete_expense(id, session["user_id"]):
        abort(404)
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1", port=5001)

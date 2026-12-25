import os
import sqlite3

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import queries
from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

app = Flask(__name__)
# The fallback key is for local development only; set SECRET_KEY in production.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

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

    # ---- SUBAGENT 1 SECTION: transaction history (start) ----
    transactions = [
        {**t, "amount": _inr(t["amount"])}
        for t in queries.get_recent_transactions(session["user_id"])
    ]
    # ---- SUBAGENT 1 SECTION: transaction history (end) ----

    # ---- SUBAGENT 2 SECTION: summary stats (start) ----
    _s = queries.get_summary_stats(session["user_id"])
    stats = {
        "total_spent": _inr(_s["total_spent"]),
        "transaction_count": _s["transaction_count"],
        "top_category": _s["top_category"],
    }
    # ---- SUBAGENT 2 SECTION: summary stats (end) ----

    # ---- SUBAGENT 3 SECTION: category breakdown (start) ----
    # width_class maps to .w-<n> in style.css (no inline styles allowed).
    categories = []
    for c in queries.get_category_breakdown(session["user_id"]):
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
    )


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)

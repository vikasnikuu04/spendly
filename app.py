import os
import sqlite3

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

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


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    # PLACEHOLDER DATA — hardcoded for the Step 4 design pass.
    # Step 5 replaces all of this with real database queries.
    user = {
        "name": "Demo User",
        "email": "demo@spendly.com",
        "initials": "DU",
        "member_since": "January 2026",
    }
    stats = {
        "total_spent": "₹5,914.74",
        "transaction_count": 8,
        "top_category": "Shopping",
    }
    transactions = [
        {"date": "2026-12-22", "description": "Dinner out", "category": "Food", "amount": "₹320.00"},
        {"date": "2026-12-15", "description": "New shoes", "category": "Shopping", "amount": "₹2,299.99"},
        {"date": "2026-12-12", "description": "Movie and snacks", "category": "Entertainment", "amount": "₹499.00"},
        {"date": "2026-12-08", "description": "Pharmacy", "category": "Health", "amount": "₹650.00"},
        {"date": "2026-12-05", "description": "Electricity bill", "category": "Bills", "amount": "₹1,800.00"},
        {"date": "2026-12-03", "description": "Metro card recharge", "category": "Transport", "amount": "₹120.50"},
    ]
    # width_class maps to .w-<n> in style.css (no inline styles allowed).
    categories = [
        {"name": "Shopping", "total": "₹2,299.99", "percent": 39, "width_class": "w-40"},
        {"name": "Bills", "total": "₹1,800.00", "percent": 30, "width_class": "w-30"},
        {"name": "Food", "total": "₹770.00", "percent": 13, "width_class": "w-15"},
        {"name": "Health", "total": "₹650.00", "percent": 11, "width_class": "w-10"},
        {"name": "Entertainment", "total": "₹499.00", "percent": 7, "width_class": "w-5"},
    ]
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

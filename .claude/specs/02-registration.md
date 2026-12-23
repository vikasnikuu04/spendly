# Spec: Registration

## Overview
Make the existing `/register` page functional. Today `GET /register` only renders a static form that posts to `/register`, which has no POST handler. This step adds server-side handling: validate the submitted name, email and password, reject duplicate emails, store the user with a werkzeug-hashed password, and redirect to the login page. It is the first step that writes user data and is the prerequisite for login/logout and every logged-in feature.

## Depends on
- Step 1 — Database setup (`users` table, `get_db()`, `init_db()`).

## Routes
- `GET /register` — render the registration form (already exists, unchanged) — public
- `POST /register` — validate input, create the user, redirect to `/login` on success; re-render the form with an error message on failure — public

## Database changes
No database changes. The existing `users` table (`id`, `name`, `email` UNIQUE, `password_hash`, `created_at`) in `database/db.py` is sufficient.

A helper is added to `database/db.py` (no schema change):
- `create_user(name, email, password)` — inserts a user with `generate_password_hash(password)` using a parameterised query; raises `sqlite3.IntegrityError` on duplicate email; returns the new user id.
- `get_user_by_email(email)` — returns the matching `sqlite3.Row` or `None`.

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — repopulate `name` and `email` inputs from the submitted values after a failed attempt (never the password); set `minlength="8"` on the password input; use `url_for('register')` for the form action; keep the existing `auth-error` block for errors.

## Files to change
- `app.py` — change `/register` to accept `GET` and `POST`; add validation and redirect logic; set `app.secret_key` only if flash messages are used (see rules).
- `database/db.py` — add `create_user` and `get_user_by_email`.
- `templates/register.html` — as above.
- `static/css/style.css` — only if a needed style (e.g. a success notice on the login page) is missing; use existing CSS variables.

## Files to create
- None (the spec file itself aside).

## New dependencies
No new dependencies. Uses `sqlite3` and `werkzeug.security`, already available.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with string formatting
- Passwords hashed with werkzeug (`generate_password_hash`); never store or log plaintext passwords
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Validation, all server-side (HTML attributes are a convenience only):
  - `name`: required, trimmed, non-empty
  - `email`: required, trimmed, lower-cased, must contain `@` and a domain part
  - `password`: required, at least 8 characters
- Duplicate email: catch `sqlite3.IntegrityError` (do not rely on a pre-check alone) and show "An account with this email already exists."
- Always close DB connections (`try/finally`), consistent with existing `db.py` style.
- On validation failure return HTTP 200 with the form and an `error` message (existing template variable); do not leak whether other fields were valid beyond the single message shown.
- On success redirect (`redirect(url_for('login'))`, HTTP 302) — do not log the user in; sessions belong to Step 3.
- Do not change other placeholder routes.
- Jinja autoescaping must remain on; do not use `|safe` on user input.

## Definition of done
- [ ] `flask run`/`python app.py` starts without errors and `GET /register` renders the form
- [ ] Submitting valid name, a new email and an 8+ character password redirects to `/login`
- [ ] The new row exists in `users` with a `password_hash` that is not the plaintext password (starts with a werkzeug hash prefix such as `scrypt:` or `pbkdf2:`)
- [ ] Registering the same email again (also with different letter case, e.g. `A@x.com` vs `a@x.com`) shows "An account with this email already exists." and creates no second row
- [ ] Registering with `demo@spendly.com` is rejected as a duplicate
- [ ] A password shorter than 8 characters shows an error and creates no user
- [ ] An empty or whitespace-only name shows an error and creates no user
- [ ] An invalid email (e.g. `foo`) shows an error and creates no user
- [ ] After a failed attempt the name and email fields keep their values and the password field is empty
- [ ] Submitting `<script>alert(1)</script>` as the name does not execute and is displayed escaped
- [ ] A SQL-injection attempt such as `' OR 1=1 --` in the email field does not error out or alter other rows
- [ ] The "Sign in" link on the register page still goes to `/login`

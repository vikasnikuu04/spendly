# Spec: Login and Logout

## Overview
Make the existing `/login` page functional and implement `/logout`. A user enters email and password; the server looks the user up, verifies the password against the stored werkzeug hash, and stores the user id in the Flask session. Logout clears the session. This is the step that introduces authenticated state, which every later feature (profile, expenses) relies on. The navbar also becomes session-aware: it shows Sign in / Get started to anonymous visitors and a "Sign out" link to signed-in users. After a successful login the user lands on the home page with a one-time "Welcome back!" message, and logged-in users are kept away from the Sign in and Create account pages.

## Depends on
- Step 1 — Database setup (`users` table, `get_db()`).
- Step 2 — Registration (`create_user`, `get_user_by_email`, redirect to `/login?registered=1`, `.auth-success` style).

## Routes
- `GET /login` — render the sign-in form; if already logged in, redirect to `/` — public
- `POST /login` — validate credentials, start a session, flash "Welcome back!", redirect to `/`; re-render the form with an error on failure — public
- `GET`/`POST /register` — (Step 2 route) now also redirects to `/` when the user is already logged in — public
- `GET /logout` — clear the session and redirect to `/` — public (safe to call when not logged in). Replaces the existing placeholder in `app.py`.

After login the user lands on the landing page (`/`), as in the reference design. `/profile` remains the Step 4 placeholder, but it renders a minimal template extending `base.html` (so the navbar shows) rather than plain text.

## Database changes
No database changes. The existing `users` table and the `get_user_by_email(email)` helper in `database/db.py` are sufficient.

## Templates
- **Create:** `templates/profile.html` (placeholder, see below)
- **Modify:**
  - `templates/login.html` — form `action` uses `url_for('login')`; repopulate `email` after a failed attempt (never the password); keep the existing `auth-success` and `auth-error` blocks.
  - `templates/base.html` — navbar is session-aware: if `session.user_id` is set, show a "Sign out" link (`url_for('logout')`) instead of "Sign in" / "Get started". Also render flashed messages (`get_flashed_messages()`) at the top of `<main>`, above `{% block content %}`.
  - `templates/profile.html` — placeholder page extending `base.html` ("You're signed in" / profile coming in Step 4).

## Files to change
- `app.py` — set `app.secret_key`; import `session`, `flash`, `check_password_hash`, `get_user_by_email`; implement `POST /login` (flash "Welcome back!" on success), redirect-if-logged-in on `/login` and `/register`, real `/logout`; make `/profile` render `profile.html`.
- `templates/login.html` — as above.
- `templates/base.html` — as above.
- `static/css/style.css` — add `.flash-container` / `.flash-message` styles for the welcome message; use existing CSS variables only.

## Files to create
- `templates/profile.html` — placeholder profile page.
- `tests/test_login_logout.py` — pytest coverage for the Definition of done.

## New dependencies
No new dependencies. Uses Flask's built-in `session` and `werkzeug.security.check_password_hash`.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — reuse `get_user_by_email`; no string-built SQL
- Passwords hashed with werkzeug — verify with `check_password_hash`; never compare plaintext, never log or echo passwords
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- `app.secret_key` must be read from an environment variable (e.g. `SECRET_KEY`) with a clearly-labelled development fallback; do not commit a real secret.
- Normalise email (`strip().lower()`) before lookup, matching registration.
- Use one generic error for every failure — "Invalid email or password." — whether the email is unknown or the password is wrong (no user enumeration). Run the same code path for both.
- Store only `session["user_id"]` (integer) in the session — not the hash or other user data.
- On successful login call `session.clear()` before setting `user_id` to avoid session fixation, then `flash("Welcome back!")`.
- Logged-in users visiting `/login` or `/register` (GET or POST) are redirected to `landing`; no account can be created while logged in.
- `GET /logout` calls `session.clear()` and redirects to `landing`.
- Re-render on failure with HTTP 200, preserving the email value only.
- Do not implement real `/profile` content here, or any "remember me", password reset, or route-protection decorator (later steps).
- Keep Jinja autoescaping on; no `|safe` on user input.

## Definition of done
- [ ] App starts without errors; `GET /login` renders the form
- [ ] Logging in as `demo@spendly.com` / `demo123` redirects to `/` and shows "Welcome back!" once (gone after a refresh)
- [ ] Registering a new account, then logging in with it, works; email login is case-insensitive (`Demo@Spendly.com` works)
- [ ] Wrong password shows "Invalid email or password." and no session is created
- [ ] Unknown email shows the identical "Invalid email or password." message
- [ ] After a failed attempt the email field keeps its value and the password field is empty
- [ ] After login the navbar shows "Sign out" and no longer shows "Sign in" / "Get started"
- [ ] Visiting `/login` while logged in redirects to `/`
- [ ] Visiting `/register` while logged in redirects to `/`
- [ ] Clicking "Sign out" redirects to `/`, the navbar shows "Sign in" / "Get started" again, and the session cookie no longer authenticates (visiting `/login` shows the form)
- [ ] Visiting `/logout` while not logged in does not error and redirects to `/`
- [ ] The "Account created. Please sign in." notice from registration still appears at `/login?registered=1`
- [ ] A SQL-injection attempt such as `' OR 1=1 --` in the email field is rejected with the generic error
- [ ] After login, `/profile` renders inside the normal page layout (navbar with "Sign out" visible)
- [ ] `pytest` passes, including the new login/logout tests

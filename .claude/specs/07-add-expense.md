# Spec: Add Expense

## Overview
Step 7 lets a logged-in user record a new expense. It replaces the
`GET /expenses/add` stub (currently a raw string) with a real form page and adds
the matching POST handler. The user enters an amount, category, date and an
optional description; on success the expense is saved against their account and
they are redirected to the profile page, where it appears in the transaction
list and updates the stats and category breakdown. Until now expenses only
existed as seed data, so this is the first way for users to create their own.

## Depends on
- Step 1: Database setup (`expenses` table)
- Step 3: Login / Logout (`session["user_id"]`)
- Step 5: Profile backend routes (the page users return to after saving)

## Routes
- `GET /expenses/add` — render the add-expense form (date defaults to today) — logged-in
- `POST /expenses/add` — validate the form, insert the expense, redirect to `url_for("profile")` — logged-in

Unauthenticated requests to either method redirect to `/login`.
The existing `/expenses/<id>/edit` and `/expenses/<id>/delete` stubs stay
untouched (Steps 8 and 9).

## Database changes
No database changes. The `expenses` table already has `user_id`, `amount`,
`category`, `date` (ISO `YYYY-MM-DD` text) and `description`.
(Verified against `database/db.py`.)

## Templates
- **Create:** `templates/add_expense.html` — extends `base.html`; form with
  Amount (number, step 0.01), Category (select), Date (`type="date"`),
  Description (optional text), a Save button and a Cancel link to the profile
  page. Shows an inline error message and re-fills submitted values on failure.
- **Modify:** `templates/profile.html` — add an "Add expense" button/link
  (`url_for("add_expense")`) near the transaction list, and in the empty state.

## Files to change
- `app.py` — change `add_expense()` to accept GET and POST, add the login guard,
  validate input, call the DB helper, render the template or redirect
- `database/db.py` — add `create_expense(user_id, amount, category, date, description)`
  (insert helper; DB logic stays out of the route)
- `templates/profile.html` — link to the add-expense page
- `static/css/style.css` — import/link only if needed; page styles go in the new
  CSS file below

## Files to create
- `templates/add_expense.html`
- `static/css/add_expense.css` — page-specific styles using existing CSS variables
- `tests/test_add_expense.py` — route and DB-helper tests

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only (`?` placeholders); never f-strings in SQL
- Passwords hashed with werkzeug (no auth changes in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no inline `<style>` tags
- Never return raw strings from the route — render the template (CLAUDE.md)
- Build every link and the form action with `url_for(...)` — never hardcode URLs
- Use `abort()` for HTTP errors, not bare error strings
- DB insert lives in `database/db.py`; the route only validates and delegates
- Category must be one of the fixed list used by the seed data: Food, Transport,
  Bills, Health, Entertainment, Shopping, Other. Define the list once (module
  constant) and use it for both the select options and server-side validation.
- Amount: required, must parse as a number, must be greater than 0 and finite
  (reject `nan`/`inf`); store as REAL rounded to 2 decimals
- Date: required, validated with `datetime.strptime(value, "%Y-%m-%d")`; future
  dates are allowed only if you decide otherwise in the plan — default is to
  allow any valid date
- Description: optional, stripped, max 200 characters; store `NULL`/empty
  consistently with the seed data
- Always take `user_id` from `session`, never from the form
- On validation failure re-render with HTTP 200, an error message and the
  user's submitted values preserved — never a 500
- Currency displays as ₹
- Vanilla JS only; none is required for this step
- Do not implement the edit or delete stubs

## Definition of done
- [ ] Logged-out `GET /expenses/add` and `POST /expenses/add` redirect to `/login`
- [ ] Logged-in `GET /expenses/add` shows a form with Amount, Category, Date and Description fields, a Save button and a Cancel link
- [ ] The Date field defaults to today
- [ ] The Category dropdown lists exactly Food, Transport, Bills, Health, Entertainment, Shopping, Other
- [ ] Submitting valid data saves the expense, redirects to `/profile`, and the new expense appears at the top of the transaction list
- [ ] Total spent, transaction count and category breakdown on `/profile` reflect the new expense
- [ ] The saved row belongs to the logged-in user (`user_id` from session) and is not visible to other users
- [ ] Description may be left blank and the expense still saves
- [ ] Missing, non-numeric, zero, negative, `nan` or `inf` amounts show an error, save nothing, and return HTTP 200
- [ ] An invalid date or a category outside the allowed list shows an error and saves nothing
- [ ] A description longer than 200 characters shows an error and saves nothing
- [ ] After a failed submit the form keeps the values the user entered
- [ ] A SQL-injection string in any field is stored/rejected as plain data and does not alter the database
- [ ] The profile page has an "Add expense" link that goes to the form (built with `url_for`)
- [ ] The form uses CSS variables only, has no inline styles, and is usable at mobile width
- [ ] `/expenses/<id>/edit` and `/expenses/<id>/delete` are unchanged

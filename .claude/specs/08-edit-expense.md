# Spec: Edit Expense

## Overview
Step 8 lets a logged-in user correct an existing expense. It replaces the
`/expenses/<id>/edit` stub (currently a raw string) with a pre-filled form and a
POST handler. The user can change the amount, category, date and description;
on success the expense is updated and they are redirected to the profile page,
where the transaction list, stats and category breakdown reflect the change.
Step 7 added creation, so editing is the natural next step for fixing mistakes.
Users may only edit their own expenses.

## Depends on
- Step 1: Database setup (`expenses` table)
- Step 3: Login / Logout (`session["user_id"]`)
- Step 5: Profile backend routes (transaction list the edit links live in)
- Step 7: Add expense (shared validation, category list and form styling)

## Routes
- `GET /expenses/<int:id>/edit` — render the form pre-filled with the expense's current values — logged-in, owner only
- `POST /expenses/<int:id>/edit` — validate, update the expense, redirect to `url_for("profile")` — logged-in, owner only

Unauthenticated requests to either method redirect to `/login`. If the expense
does not exist or belongs to another user, `abort(404)` (do not reveal
existence). The `/expenses/<id>/delete` stub stays untouched (Step 9).

## Database changes
No database changes. The `expenses` table already has all editable columns.
(Verified against `database/db.py`.)

## Templates
- **Create:** `templates/edit_expense.html` — extends `base.html`; same fields
  as the add form (Amount, Category, Date, Description), pre-filled, with a
  "Save changes" button and a Cancel link to the profile page. Shows an inline
  error and preserves submitted values on failure. May reuse
  `static/css/add_expense.css`.
- **Modify:** `templates/profile.html` — add an "Edit" link per transaction row
  (`url_for("edit_expense", id=t.id)`), with a matching column header.

## Files to change
- `app.py` — implement `edit_expense(id)` for GET and POST with login guard,
  ownership check, reuse of `_validate_expense_form`, and redirect
- `database/db.py` — add `get_expense(expense_id, user_id)` and
  `update_expense(expense_id, user_id, amount, category, expense_date, description)`
- `database/queries.py` — include `id` in the dicts returned by
  `get_recent_transactions` so the profile page can build edit links
- `templates/profile.html` — per-row Edit link
- `static/css/add_expense.css` (or `style.css`) — style for the Edit link only if needed

## Files to create
- `templates/edit_expense.html`
- `tests/test_edit_expense.py` — route and DB-helper tests

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only (`?` placeholders); never f-strings in SQL
- Passwords hashed with werkzeug (no auth changes in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles and no inline `<style>` tags
- Never return raw strings from the route — render the template or `abort()`
- Build every link and the form action with `url_for(...)` — never hardcode URLs
- DB logic lives in `database/db.py` / `database/queries.py`; the route only validates and delegates
- Reuse `_validate_expense_form`, `EXPENSE_CATEGORIES` and `MAX_DESCRIPTION_LENGTH`; do not duplicate validation rules
- Ownership is enforced in SQL (`WHERE id = ? AND user_id = ?`) for both the fetch and the UPDATE; `user_id` always comes from `session`, never the form
- `update_expense` must return whether a row was changed (`cursor.rowcount`); the route aborts 404 if not
- On validation failure re-render with HTTP 200, an error message and the submitted values preserved — never a 500
- Currency displays as ₹
- Vanilla JS only; none is required
- Do not implement the delete stub

## Definition of done
- [ ] Logged-out `GET` and `POST /expenses/<id>/edit` redirect to `/login`
- [ ] Each row on `/profile` has an Edit link that opens that expense's edit page (built with `url_for`)
- [ ] The edit form is pre-filled with the expense's current amount, category, date and description
- [ ] Submitting valid changes updates the expense, redirects to `/profile`, and the new values appear in the list
- [ ] Total spent and category breakdown on `/profile` reflect the edited amount/category
- [ ] Editing does not create a new expense (transaction count is unchanged)
- [ ] Description may be cleared and the expense still saves
- [ ] Missing, non-numeric, zero, negative, `nan` or `inf` amounts show an error, change nothing, and return HTTP 200
- [ ] An invalid date, a category outside the allowed list, or a description over 200 characters shows an error and changes nothing
- [ ] After a failed submit the form keeps the values the user entered
- [ ] Requesting another user's expense id (GET or POST) returns 404 and does not modify it
- [ ] Requesting a non-existent id returns 404
- [ ] A SQL-injection string in any field is stored/rejected as plain data and does not alter the database
- [ ] The form uses CSS variables only, has no inline styles, and is usable at mobile width
- [ ] `/expenses/<id>/delete` is unchanged

# Spec: Delete Expense

## Overview
Step 9 lets a logged-in user permanently remove one of their own expenses. It
replaces the `/expenses/<id>/delete` stub (currently a raw string) with a
confirmation page and a POST handler. Deleting is destructive, so it must never
happen from a plain link click: `GET` only shows a "Are you sure?" page that
describes the expense, and the actual deletion happens on `POST`. After deletion
the user returns to the profile page, where the list, stats and category
breakdown no longer include the expense. This completes the expense CRUD
roadmap (add in Step 7, edit in Step 8).

## Depends on
- Step 1: Database setup (`expenses` table)
- Step 3: Login / Logout (`session["user_id"]`)
- Step 5: Profile backend routes (transaction list the delete links live in)
- Step 8: Edit expense (`get_expense` ownership helper, per-row action column)

## Routes
- `GET /expenses/<int:id>/delete` — render a confirmation page showing the expense's amount, category, date and description — logged-in, owner only
- `POST /expenses/<int:id>/delete` — delete the expense, redirect to `url_for("profile")` — logged-in, owner only

Unauthenticated requests to either method redirect to `/login`. If the expense
does not exist or belongs to another user, `abort(404)`. `GET` must never delete
anything.

## Database changes
No database changes. Deleting removes a row from `expenses`; no other table
references it. (Verified against `database/db.py`.)

## Templates
- **Create:** `templates/delete_expense.html` — extends `base.html`; shows the
  expense details, a "Delete expense" submit button inside a `POST` form, and a
  Cancel link to the profile page. May reuse `static/css/add_expense.css`.
- **Modify:** `templates/profile.html` — add a "Delete" link per transaction row
  next to Edit (`url_for("delete_expense", id=t.id)`). The action cell may need
  both links; keep the header as the existing empty `<th>`.

## Files to change
- `app.py` — replace the `delete_expense(id)` stub with GET + POST handling, login guard, ownership check, redirect
- `database/db.py` — add `delete_expense(expense_id, user_id)` (returns True if a row was deleted)
- `templates/profile.html` — per-row Delete link
- `static/css/style.css` — `.txn-delete` link style (uses a CSS variable for a danger/accent colour); add a danger-styled submit button rule if needed
- `tests/test_add_expense.py` — remove `test_delete_stub_unchanged`, which expects the old "Step 9" string
- `CLAUDE.md` — mark the delete route as implemented in Step 9

## Files to create
- `templates/delete_expense.html`
- `tests/test_delete_expense.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only (`?` placeholders); never f-strings in SQL
- Passwords hashed with werkzeug (no auth changes in this step)
- Use CSS variables — never hardcode hex values; if no danger colour variable exists, add one to `:root` rather than hardcoding
- All templates extend `base.html`
- No inline styles and no inline `<style>` tags
- Never return raw strings from the route — render the template or `abort()`
- Build every link and the form action with `url_for(...)` — never hardcode URLs
- DB logic lives in `database/db.py`; the route only checks login, fetches, and delegates
- Ownership is enforced in SQL: `DELETE FROM expenses WHERE id = ? AND user_id = ?`; `user_id` always comes from `session`
- `db.delete_expense` returns `cursor.rowcount > 0`; the route aborts 404 if nothing was deleted
- Reuse `get_expense(id, user_id)` for the confirmation page; missing or foreign ids give 404 (same response, no existence leak)
- `GET` must be safe: it renders the confirmation and changes nothing
- Confirmation is a server-rendered page — no JS is required (vanilla JS only if any is added)
- Do not add soft-delete, undo, bulk delete or any schema change

## Definition of done
- [ ] Logged-out `GET` and `POST /expenses/<id>/delete` redirect to `/login`
- [ ] Each row on `/profile` has a Delete link next to Edit, built with `url_for`
- [ ] Clicking Delete opens a confirmation page showing that expense's amount, category, date and description; nothing is deleted yet
- [ ] A `GET /expenses/<id>/delete` never deletes the expense (row still present afterwards)
- [ ] Confirming (POST) deletes the expense and redirects to `/profile`
- [ ] After deletion the expense no longer appears in the list, the transaction count drops by one, and total spent and category breakdown reflect the removal
- [ ] Other expenses (including the user's others) are untouched
- [ ] Cancel returns to `/profile` without deleting
- [ ] Requesting another user's expense id (GET or POST) returns 404 and does not delete it
- [ ] Requesting a non-existent id returns 404; POSTing the same id a second time returns 404
- [ ] Deleting the user's last expense shows the empty state on `/profile` without errors
- [ ] The confirmation page and Delete link use CSS variables only, no inline styles, and are usable at mobile width
- [ ] `/expenses/<id>/edit` still works as before

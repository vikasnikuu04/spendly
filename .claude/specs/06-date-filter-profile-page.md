# Spec: Date Filter for Profile Page

## Overview
Step 6 adds a date-range filter to the profile page. Users pick a "from" and
"to" date (or a quick preset such as This month / Last 30 days / All time) and
the summary stats, transaction list, and category breakdown all update to cover
only expenses within that range. Step 5 wired the profile page to live data but
always shows every expense; this step lets users answer "how much did I spend
in a given period?" without any new tables or routes.

## Depends on
- Step 1: Database setup (`expenses.date` stored as ISO `YYYY-MM-DD` text)
- Step 3: Login / Logout (`session["user_id"]`)
- Step 4: Profile page static UI
- Step 5: Profile backend routes (`database/queries.py` helpers and the
  `/profile` view)

## Routes
No new routes. The existing `GET /profile` accepts two optional query-string
parameters (logged-in only, unchanged):
- `from` — start date, inclusive, `YYYY-MM-DD`
- `to` — end date, inclusive, `YYYY-MM-DD`

Filtering uses GET so filtered views are bookmarkable and need no CSRF handling.

## Database changes
No database changes. `expenses.date` is ISO text, so `date BETWEEN ? AND ?`
compares correctly. (Verified against `database/db.py`.)

## Templates
- **Create:** none
- **Modify:** `templates/profile.html`
  - Add a filter form (method GET, action `/profile`) above the stat grid with
    two `<input type="date">` fields (`from`, `to`), an "Apply" button, and a
    "Clear" link back to `/profile`.
  - Add preset links: "This month", "Last 30 days", "This year", "All time"
    (plain links with `from`/`to` query params computed in the view).
  - Pre-fill the date inputs with the active filter values.
  - Show an inline error message when the supplied dates are invalid.
  - Show the active range (e.g. "Showing 01 Dec 2026 – 25 Dec 2026") when a
    filter is applied.
  - Empty-state copy becomes "No expenses in this date range." when a filter
    is active.

## Files to change
- `app.py` — parse and validate `from`/`to` in `profile()`, pass them to the
  query helpers, build preset links, pass filter state to the template
- `database/queries.py` — add optional `date_from=None, date_to=None`
  parameters to `get_summary_stats`, `get_recent_transactions`, and
  `get_category_breakdown`
- `templates/profile.html` — filter form, presets, active-range label, empty
  states
- `static/css/style.css` — styles for the filter bar using existing CSS
  variables
- `tests/` — extend the profile tests (see Definition of done)

## Files to create
- `tests/test_date_filter.py` — unit tests for the filtered queries and route
  tests for `/profile?from=...&to=...`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — build the optional `AND date >= ? AND date <= ?`
  clauses from fixed strings and pass the dates as parameters; never
  string-format user input into SQL
- Passwords hashed with werkzeug (no auth changes in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- Currency must always display as ₹
- Validate dates in the view with `datetime.strptime(value, "%Y-%m-%d")`.
  If either date is malformed, ignore the filter, render unfiltered data, and
  show an error message — never return a 500.
- If `from` is later than `to`, treat it as invalid (same behaviour as above).
- Either bound may be supplied alone (open-ended range).
- Both bounds are inclusive.
- The new query parameters must default to `None` so existing callers and
  Step 5 tests keep working unchanged.
- Category `pct` must still sum to 100 within the filtered set.
- Filter applies to all three sections (stats, transactions, categories); the
  user card is never filtered.
- Presets are computed server-side from `date.today()`.
- Keep the recent-transactions `limit` of 10 when filtered.
- Build every link and the form action with `url_for("profile", ...)` — never
  hardcode `/profile` (CLAUDE.md).
- Query logic stays out of the route: the view only parses/validates params and
  calls the helpers in `database/queries.py` (CLAUDE.md: no DB logic in routes).
- Vanilla JS only, and none is required for this step.

## Definition of done
- [ ] `/profile` with no parameters behaves exactly as in Step 5 (₹6,214.74 total, 8 transactions for the seed user)
- [ ] The profile page shows a filter form with From and To date inputs, an Apply button, and a Clear link
- [ ] Submitting a range updates total spent, transaction count, top category, transaction list, and category breakdown to only that range
- [ ] Both bounds are inclusive: an expense dated exactly on `from` or `to` is included
- [ ] Supplying only `from`, or only `to`, filters one side only
- [ ] The date inputs stay pre-filled with the active range after submitting
- [ ] Each preset link (This month, Last 30 days, This year, All time) applies the correct range
- [ ] A range with no expenses shows ₹0.00, 0 transactions, "—" top category, and "No expenses in this date range." — no errors
- [ ] `?from=garbage` or `?from=2026-12-31&to=2026-12-01` shows an error message and unfiltered data, with HTTP 200
- [ ] Category percentages sum to 100 in a filtered view
- [ ] Clear returns to the unfiltered view
- [ ] Unauthenticated `GET /profile?from=2026-12-01` still redirects to `/login`
- [ ] A SQL-injection string in `from`/`to` (e.g. `' OR 1=1 --`) is rejected as an invalid date and does not change results
- [ ] Filter bar uses CSS variables only, with no inline styles, and is usable at mobile width

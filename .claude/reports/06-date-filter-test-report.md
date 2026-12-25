# Testing Pipeline Report — 06-date-filter-profile-page

Spec: `.claude/specs/06-date-filter-profile-page.md`
Branch: `feature/date-filter-profile-page`
Date: 2026-12-25

## Step 1 — Tests written
File: `tests/test_06-date-filter-profile-page.py` (52 tests)

Written by the spendly-test-writer subagent from the spec only; it read `app.py`
and `database/` for route and helper names, and did not read `tests/test_date_filter.py`.

| Test group | Spec requirement it checks |
|---|---|
| Auth guard | Unauthenticated `/profile` and `/profile?from=...` redirect to `/login`. |
| Unfiltered | With no parameters, the page shows ₹6,214.74 and all 8 seed amounts. |
| Filter form | GET form with `from` and `to` date inputs, an Apply button, a Clear link, and pre-filled values. |
| Filtered results | Both bounds inclusive; `from`-only, `to`-only and single-day ranges; "Showing" label; category percentages sum to 100. |
| Empty range | Shows ₹0.00, "—" and "No expenses in this date range." |
| Presets | This month, Last 30 days, This year and All time apply the right ranges. |
| Invalid input | 11 variants (garbage, bad dates, `from` after `to`, SQL-injection strings) return HTTP 200, an error and unfiltered data. |
| Isolation | Another user's expenses are never included. |
| Template styling | No inline styles or hex colours in `profile.html`; extends `base.html`. |

Test-writer assumptions the spec does not pin down (all held):
- Error text contains "invalid" or "error" (case-insensitive).
- Last 30 days starts 29 or 30 days before today.
- Filtered tests check amount strings, not DOM structure.

## Step 2 — Test results
Command: `venv/bin/python -m pytest "tests/test_06-date-filter-profile-page.py" -v`
(plain `python`/`pytest` on PATH uses the wrong interpreter and cannot import `app`)

| Metric | Count |
|---|---|
| Total | 52 |
| Passed | 52 |
| Failed | 0 |
| Errors | 0 |
| Skipped | 0 |

Duration: 6.93s. No warnings. No failures, so nothing to classify as a bug,
missing feature, or faulty test.

## Verdict
✅ Ready for code review — all tests pass.

## Other runs this session
- Full suite (`venv/bin/python -m pytest -q`): 70 passed (before the 52 tests above were added).
- `tests/test_date_filter.py` (18 tests, written during implementation) passes.
- No code or tests were changed during the `/test-feature` pipeline.

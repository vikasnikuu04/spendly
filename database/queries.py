"""Read-only query helpers for the profile page. No Flask imports."""
from datetime import datetime

from database.db import get_db


def _date_clause(date_from, date_to):
    """Return (sql_fragment, params) restricting `date` to an inclusive range.

    The fragment is built from fixed strings only; values go in params.
    """
    sql, params = "", []
    if date_from:
        sql += " AND date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND date <= ?"
        params.append(date_to)
    return sql, params


# ================================================================== #
# USER  (owned by the lead, not a subagent)                           #
# ================================================================== #

def get_user_by_id(user_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    created = datetime.strptime(row["created_at"][:10], "%Y-%m-%d")
    return {
        "name": row["name"],
        "email": row["email"],
        "member_since": created.strftime("%B %Y"),
    }


# ================================================================== #
# SUBAGENT 1 — TRANSACTION HISTORY                                    #
# ================================================================== #

def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return list of dicts: id, date, description, category, amount (float),
    newest first."""
    clause, extra = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            f"WHERE user_id = ?{clause} ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, *extra, limit),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "date": r["date"],
                "description": r["description"],
                "category": r["category"],
                "amount": float(r["amount"]),
            }
            for r in rows
        ]
    finally:
        conn.close()


# ================================================================== #
# SUBAGENT 2 — SUMMARY STATS                                          #
# ================================================================== #

def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return dict: total_spent (float), transaction_count (int),
    top_category (str)."""
    clause, extra = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM expenses "
            f"WHERE user_id = ?{clause}",
            (user_id, *extra),
        ).fetchone()
        count = row[1]
        if count == 0:
            return {"total_spent": 0, "transaction_count": 0, "top_category": "—"}
        top = conn.execute(
            f"SELECT category FROM expenses WHERE user_id = ?{clause} "
            "GROUP BY category ORDER BY SUM(amount) DESC, category ASC LIMIT 1",
            (user_id, *extra),
        ).fetchone()
        return {
            "total_spent": float(row[0]),
            "transaction_count": int(count),
            "top_category": top[0],
        }
    finally:
        conn.close()


# ================================================================== #
# SUBAGENT 3 — CATEGORY BREAKDOWN                                     #
# ================================================================== #

def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return list of dicts: name, amount (float), pct (int), ordered by
    amount desc (ties alphabetical). pct values sum to exactly 100."""
    clause, extra = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            f"WHERE user_id = ?{clause} GROUP BY category "
            "ORDER BY total DESC, category ASC",
            (user_id, *extra),
        ).fetchall()
    finally:
        conn.close()

    grand = sum(r["total"] for r in rows)
    if not rows or grand <= 0:
        return []
    result = [
        {
            "name": r["category"],
            "amount": float(r["total"]),
            "pct": int(round(r["total"] * 100 / grand)),
        }
        for r in rows
    ]
    result[0]["pct"] += 100 - sum(c["pct"] for c in result)
    return result

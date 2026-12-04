"""
Rank open notices so the highest-potential, most urgent ones appear first.
This is a simple heuristic to start with; tune the weights as you win and lose bids.
"""
import os
import sqlite3
import datetime as dt

DB_PATH = os.environ.get("BID_DB", "/opt/uk-bid-system/data/bids.db")


def score(row):
    _, title, buyer, value, deadline, stage, url, raw, kws, first_seen, status = row
    s = 0.0
    # Keyword strength: more distinct AI/data terms suggests a better fit.
    s += 10 * len(kws.split(",")) if kws else 0
    # Prefer mid-sized contracts; very large ones are harder for a small firm.
    if value:
        if 10_000 <= value <= 250_000:
            s += 20
        elif value <= 1_000_000:
            s += 10
    # Urgency: deadlines within 3 to 21 days get a boost.
    if deadline:
        try:
            d = dt.datetime.fromisoformat(deadline.replace("Z", "+00:00"))
            days = (d - dt.datetime.now(dt.timezone.utc)).days
            if days < 0:
                return -1
            if 3 <= days <= 21:
                s += 15
        except ValueError:
            pass
    return s


def main():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT * FROM notices WHERE status = 'new'"
    ).fetchall()
    ranked = sorted(((score(r), r) for r in rows), key=lambda x: x[0], reverse=True)
    for s, r in ranked[:20]:
        if s < 0:
            continue
        print(f"{s:5.1f}  {r[1]}  |  {r[2]}  |  deadline {r[4]}")
    conn.close()


if __name__ == "__main__":
    main()

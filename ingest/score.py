"""
Rank open notices so the highest-potential, most urgent ones appear first.
"""
import os
import sqlite3
import datetime as dt

DB_PATH = os.environ.get("BID_DB", os.path.expanduser("~/uk-bid-system/data/bids.db"))


def score(row):
    kws = row["matched_keywords"] or ""
    value = row["value_gbp"]
    deadline = row["deadline"]
    s = 0.0
    s += 10 * len([k for k in kws.split(",") if k])
    if value:
        if 10_000 <= value <= 250_000:
            s += 20
        elif value <= 1_000_000:
            s += 10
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
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM notices WHERE status = 'new'").fetchall()
    ranked = sorted(((score(r), r) for r in rows), key=lambda x: x[0], reverse=True)
    shown = 0
    for s, r in ranked:
        if s < 0:
            continue
        print(f"{s:5.1f}  {r['title'][:80]}  |  {r['buyer'][:40]}  |  deadline {r['deadline']}")
        shown += 1
        if shown == 20:
            break
    if shown == 0:
        print("No open notices found.")
    conn.close()


if __name__ == "__main__":
    main()

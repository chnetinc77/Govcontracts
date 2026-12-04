"""
Read-only notice API plus a status update endpoint, for the Vercel dashboard.
Runs on the Contabo server behind HTTPS (see README).
"""
import os
import sqlite3
import hmac
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

DB = os.environ.get("BID_DB", os.path.expanduser("~/uk-bid-system/data/bids.db"))
API_KEY = os.environ["BID_API_KEY"]
VALID_STATUSES = {"new", "bid", "no_bid", "submitted", "won", "lost"}

app = FastAPI(title="UK Bid System API")


def check_key(provided: str):
    if not hmac.compare_digest(provided or "", API_KEY):
        raise HTTPException(status_code=401, detail="invalid key")


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


class StatusIn(BaseModel):
    status: str


@app.get("/notices")
def list_notices(x_api_key: str = Header(default="")):
    check_key(x_api_key)
    conn = db()
    rows = conn.execute(
        """
        SELECT ocid, title, buyer, value_gbp, deadline, stage, url,
               matched_keywords, cpv_codes, first_seen, status
        FROM notices
        ORDER BY COALESCE(deadline, '9999') ASC, first_seen DESC
        LIMIT 200
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/notices/{ocid}/status")
def set_status(ocid: str, body: StatusIn, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    if body.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="invalid status")
    conn = db()
    cur = conn.execute("UPDATE notices SET status = ? WHERE ocid = ?", (body.status, ocid))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="notice not found")
    return {"ok": True}

"""
Pull UK public procurement notices from Find a Tender (OCDS), keep AI/data
related ones, and store them in SQLite.

Run daily via cron on the Contabo server:
    0 6 * * * cd /opt/uk-bid-system && .venv/bin/python ingest/ingest.py
"""
import os
import sqlite3
import datetime as dt
import requests

DB_PATH = os.environ.get("BID_DB", "/opt/uk-bid-system/data/bids.db")
# Verify this endpoint against the current Find a Tender developer docs before first run.
FTS_URL = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"

KEYWORDS = [
    "artificial intelligence", " ai ", "machine learning", "llm",
    "large language model", "data science", "generative ai", "nlp",
    "computer vision", "data analytics",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS notices (
    ocid TEXT PRIMARY KEY,
    title TEXT,
    buyer TEXT,
    value_gbp REAL,
    deadline TEXT,
    stage TEXT,
    url TEXT,
    raw_text TEXT,
    matched_keywords TEXT,
    first_seen TEXT,
    status TEXT DEFAULT 'new'   -- new | bid | no_bid | submitted | won | lost
);
"""


def fetch_releases(updated_from: str):
    """Yield OCDS releases updated since the given ISO date, following pagination."""
    params = {"updatedFrom": updated_from}
    url = FTS_URL
    while url:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        page = resp.json()
        for package in page.get("releases", []) or []:
            for release in package.get("releases", []):
                yield release
        url = page.get("links", {}).get("next")
        params = None  # next link already contains the query


def match_keywords(text: str):
    text = f" {text.lower()} "
    return [k.strip() for k in KEYWORDS if k in text]


def extract(release: dict):
    tender = release.get("tender", {}) or {}
    buyer = (release.get("buyer") or {}).get("name") or ""
    title = tender.get("title", "")
    description = tender.get("description", "")
    value = (tender.get("value") or {}).get("amount")
    deadline = (tender.get("tenderPeriod") or {}).get("endDate")
    stage = tender.get("status")
    url = (tender.get("documents") or [{}])[0].get("url", "")
    text = f"{title} {description}"
    return {
        "ocid": release.get("ocid"),
        "title": title,
        "buyer": buyer,
        "value_gbp": value,
        "deadline": deadline,
        "stage": stage,
        "url": url,
        "raw_text": text,
        "matched_keywords": ",".join(match_keywords(text)),
    }


def main():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)

    since = (dt.datetime.utcnow() - dt.timedelta(days=2)).strftime("%Y-%m-%dT00:00:00Z")
    kept = 0
    for release in fetch_releases(since):
        row = extract(release)
        if not row["ocid"] or not row["matched_keywords"]:
            continue
        conn.execute(
            """
            INSERT INTO notices (ocid, title, buyer, value_gbp, deadline, stage,
                                 url, raw_text, matched_keywords, first_seen)
            VALUES (:ocid, :title, :buyer, :value_gbp, :deadline, :stage,
                    :url, :raw_text, :matched_keywords, datetime('now'))
            ON CONFLICT(ocid) DO UPDATE SET
                title=excluded.title, deadline=excluded.deadline,
                stage=excluded.stage, matched_keywords=excluded.matched_keywords
            """,
            row,
        )
        kept += 1

    conn.commit()
    conn.close()
    print(f"Stored or updated {kept} AI/data-related notices.")


if __name__ == "__main__":
    main()

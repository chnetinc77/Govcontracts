"""
Pull UK public procurement notices from Find a Tender (OCDS), keep tenders
that are AI-related by keyword and in an IT/data procurement category,
and store them in SQLite. Newer updates never erase known values.
"""
import os
import re
import sqlite3
import time
import datetime as dt
import requests

DB_PATH = os.environ.get("BID_DB", os.path.expanduser("~/uk-bid-system/data/bids.db"))
FTS_URL = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"

KEYWORD_PATTERNS = {
    "artificial intelligence": r"artificial intelligence",
    "machine learning": r"machine learning",
    "generative ai": r"generative ai",
    "large language model": r"large language models?",
    "llm": r"\bllms?\b",
    "ai": r"\bai\b",
    "natural language processing": r"natural language processing",
    "computer vision": r"computer vision",
    "data science": r"data science",
    "deep learning": r"deep learning",
    "chatbot": r"chatbots?",
}
COMPILED = {k: re.compile(p, re.IGNORECASE) for k, p in KEYWORD_PATTERNS.items()}
CPV_PREFIXES = ("72", "48", "73")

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
    cpv_codes TEXT,
    first_seen TEXT,
    status TEXT DEFAULT 'new'
);
"""


def fetch_releases(updated_from):
    url = FTS_URL
    params = {"updatedFrom": updated_from, "limit": 100}
    while url:
        for attempt in range(5):
            resp = requests.get(url, params=params, timeout=30)
            if resp.status_code != 429:
                break
            time.sleep(30 * (attempt + 1))
        resp.raise_for_status()
        time.sleep(2)
        page = resp.json()
        for release in page.get("releases", []) or []:
            yield release
        url = (page.get("links") or {}).get("next")
        params = None


def match_keywords(text):
    return [k for k, rx in COMPILED.items() if rx.search(text)]


def cpv_codes(tender):
    codes = set()
    cls = (tender.get("classification") or {}).get("id")
    if cls:
        codes.add(str(cls))
    for item in tender.get("items") or []:
        c = (item.get("classification") or {}).get("id")
        if c:
            codes.add(str(c))
    return sorted(codes)


def extract(release):
    tender = release.get("tender") or {}
    buyer = (release.get("buyer") or {}).get("name")
    title = tender.get("title")
    description = tender.get("description") or ""
    value = (tender.get("value") or {}).get("amount")
    deadline = (tender.get("tenderPeriod") or {}).get("endDate")
    stage = tender.get("status")
    docs = tender.get("documents") or []
    url = docs[0].get("url") if docs else None
    text = f"{title or ''} {description}"
    codes = cpv_codes(tender)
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
        "cpv_codes": ",".join(codes),
        "_codes": codes,
    }


def main():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)

    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT00:00:00Z")
    seen = kept = 0
    for release in fetch_releases(since):
        seen += 1
        row = extract(release)
        if not row["ocid"] or not row["matched_keywords"]:
            continue
        if not any(c.startswith(CPV_PREFIXES) for c in row["_codes"]):
            continue
        row.pop("_codes")
        conn.execute(
            """
            INSERT INTO notices (ocid, title, buyer, value_gbp, deadline, stage,
                                 url, raw_text, matched_keywords, cpv_codes, first_seen)
            VALUES (:ocid, :title, :buyer, :value_gbp, :deadline, :stage,
                    :url, :raw_text, :matched_keywords, :cpv_codes, datetime('now'))
            ON CONFLICT(ocid) DO UPDATE SET
                title=COALESCE(excluded.title, notices.title),
                buyer=COALESCE(excluded.buyer, notices.buyer),
                value_gbp=COALESCE(excluded.value_gbp, notices.value_gbp),
                deadline=COALESCE(excluded.deadline, notices.deadline),
                stage=COALESCE(excluded.stage, notices.stage),
                url=COALESCE(excluded.url, notices.url),
                matched_keywords=excluded.matched_keywords,
                cpv_codes=COALESCE(NULLIF(excluded.cpv_codes, ''), notices.cpv_codes)
            """,
            row,
        )
        kept += 1

    conn.commit()
    conn.close()
    print(f"Checked {seen} notices, stored or updated {kept} AI/data-related tenders in IT/data categories.")


if __name__ == "__main__":
    main()

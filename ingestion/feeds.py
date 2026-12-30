from datetime import datetime
from pathlib import Path
from typing import Dict, List

import requests
from flask_sqlalchemy import SQLAlchemy

TEXT_FEED_URL = "https://raw.githubusercontent.com/bitwire-it/ipblocklist/refs/heads/main/inbound.txt"
LOCAL_FEED = Path(__file__).resolve().parent.parent / "feeds" / "domains.txt"
# The online list has millions of rows, so only the first few are read by default.
DEFAULT_LIMIT = 500


def _now():
    return datetime.utcnow()

def fetch_feed_json_ip_list(url: str, source_name: str) -> List[Dict]:
    """
    Example JSON feed: 
    [ 
      {"ip": "1.2.3.4", "score": 50, "tags": ["botnet"]},
      ...
      ]
      Normalize to a common format used by the app.
    """

    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    indicators: List[Dict] = []
    for item in data:
        ip = item.get("ip")
        if not ip:
            continue
        indicators.append(
            {
                "indicator": ip,
                "type": "ip",
                "source": source_name,
                "first_seen": _now(),
                "last_seen": _now(),
                "score": int(item.get("score", 50)),
                "tags": ",".join(item.get("tags", [])),
            }
        )
    return indicators

def parse_text_feed(lines, source_name: str, ind_type: str, limit=None) -> List[Dict]:
    """
    Example text feed:
      # comment
      bad-example.com
      8.8.8.8
    One indicator per line.
    """
    indicators: List[Dict] = []
    seen = set()
    for line in lines:
        value = line.strip()
        if not value or value.startswith("#") or value in seen:
            continue
        seen.add(value)
        indicators.append(
            {
                "indicator": value,
                "type": ind_type,
                "source": source_name,
                "first_seen": _now(),
                "last_seen": _now(),
                "score": 40,
                "tags": "",
            }
        )
        if limit and len(indicators) >= limit:
            break
    return indicators


def fetch_feed_text_indicator_list(
    url: str, source_name: str, ind_type: str, limit=None
) -> List[Dict]:
    """Stream a text feed so a huge list is never fully downloaded."""
    with requests.get(url, timeout=10, stream=True) as resp:
        resp.raise_for_status()
        resp.encoding = resp.encoding or "utf-8"
        return parse_text_feed(resp.iter_lines(decode_unicode=True), source_name, ind_type, limit)


def fetch_all_feeds(limit=DEFAULT_LIMIT) -> List[Dict]:
    try:
        return fetch_feed_text_indicator_list(
            TEXT_FEED_URL, source_name="BitwireInbound", ind_type="ip", limit=limit
        )
    except requests.RequestException as exc:
        print(f"[WARN] Failed to fetch text IP feed: {exc}")
        return []


def ingest_all_feeds_into_db(db: SQLAlchemy, limit=DEFAULT_LIMIT):
    """Fetch the online feeds and save them. Returns (added, updated)."""
    indicators = fetch_all_feeds(limit)
    print(f"[INFO] Fetched {len(indicators)} indicators from online feeds.")
    return save_indicators(db, indicators)


def ingest_local_feed(db: SQLAlchemy, path=LOCAL_FEED):
    """Load the bundled sample domain feed. Returns (added, updated)."""
    with open(path, encoding="utf-8") as handle:
        return save_indicators(db, parse_text_feed(handle, "LocalDomains", "domain"))


def save_indicators(db: SQLAlchemy, indicators: List[Dict]):
    """Insert new indicators and update known ones in a single transaction."""
    from models import ThreatIndicator

    sources = {item["source"] for item in indicators}
    existing = {
        (row.indicator, row.type, row.source): row
        for row in ThreatIndicator.query.filter(ThreatIndicator.source.in_(sources))
    }
    added = updated = 0
    for item in indicators:
        row = existing.get((item["indicator"], item["type"], item["source"]))
        if row:
            row.last_seen = _now()
            row.score = max(row.score, item["score"])
            tags = set(filter(None, (row.tags or "").split(",")))
            tags |= set(filter(None, (item.get("tags") or "").split(",")))
            row.tags = ",".join(sorted(tags))
            updated += 1
        else:
            row = ThreatIndicator(**item)
            existing[(row.indicator, row.type, row.source)] = row
            db.session.add(row)
            added += 1
    db.session.commit()
    return added, updated

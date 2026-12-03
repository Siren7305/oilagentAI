"""GDELT headlines: fetching them, and storing the new ones."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import InsightSource

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"


class GDELTError(RuntimeError):
    pass


class GDELTClient:
    def __init__(self, timeout: float = 30.0, transport=None):
        self.timeout = timeout
        self.transport = transport

    def fetch(self, query: str = "Brent crude oil", max_records: int = 10) -> list[dict]:
        start = datetime.now(timezone.utc) - timedelta(hours=72)
        params = {
            "query": query,
            "mode": "ArtList",
            "format": "json",
            "maxrecords": min(max_records, 10),
            "sort": "HybridRel",
            "startdatetime": start.strftime("%Y%m%d%H%M%S"),
        }
        with httpx.Client(timeout=self.timeout, follow_redirects=True, transport=self.transport) as client:
            response = client.get(GDELT_URL, params=params)
        try:
            response.raise_for_status()
            articles = response.json().get("articles", [])
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise GDELTError(f"GDELT request failed: {exc}") from exc
        result = []
        for article in articles[:10]:
            url = article.get("url")
            title = article.get("title")
            if not url or not title:
                continue
            published = article.get("seendate")
            published_at = None
            if published:
                try:
                    published_at = datetime.strptime(published, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
                except ValueError:
                    pass
            result.append(
                {
                    "headline": str(title),
                    "url": str(url),
                    "source": str(article.get("domain") or "GDELT"),
                    "published_at": published_at,
                }
            )
        return result



def ingest_news(session: Session, gdelt: GDELTClient, query: str, max_records: int = 10) -> dict:
    """Store the headlines this query returns, skipping URLs already on file."""

    articles = gdelt.fetch(query, max_records)
    inserted = 0
    for article in articles:
        known = session.scalar(select(InsightSource).where(InsightSource.url == article["url"]))
        if known is None:
            session.add(InsightSource(**article))
            inserted += 1
    session.commit()
    return {
        "status": "ingested" if inserted else "no_new_data",
        "new_rows": inserted,
        "total_rows": len(articles),
    }


def recent_headlines(session: Session, limit: int = 10) -> dict:
    """Newest stored headlines, capped at ten so a prompt stays small."""

    rows = list(
        session.scalars(
            select(InsightSource)
            .order_by(InsightSource.published_at.desc())
            .limit(max(1, min(limit, 10)))
        )
    )
    return {
        "status": "ok" if rows else "no_data",
        "sources": [
            {
                "headline": row.headline,
                "url": row.url,
                "source": row.source,
                "published_at": row.published_at.isoformat() if row.published_at else None,
            }
            for row in rows
        ],
    }

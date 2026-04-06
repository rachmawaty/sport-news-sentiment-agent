"""
Headline Fetcher
Fetches sports news from ESPN RSS and Google News RSS — no API keys required.
"""

import feedparser
import httpx
import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

TEAMS = {
    "patriots": {
        "name": "New England Patriots",
        "sport": "NFL",
        "emoji": "🏈",
        "espn_rss": "https://www.espn.com/espn/rss/nfl/news",
        "google_query": "New+England+Patriots",
        "keywords": ["patriots", "new england", "belichick", "gillette"],
    },
    "celtics": {
        "name": "Boston Celtics",
        "sport": "NBA",
        "emoji": "🏀",
        "espn_rss": "https://www.espn.com/espn/rss/nba/news",
        "google_query": "Boston+Celtics",
        "keywords": ["celtics", "boston celtics", "td garden"],
    },
    "bruins": {
        "name": "Boston Bruins",
        "sport": "NHL",
        "emoji": "🏒",
        "espn_rss": "https://www.espn.com/espn/rss/nhl/news",
        "google_query": "Boston+Bruins",
        "keywords": ["bruins", "boston bruins", "td garden"],
    },
    "redsox": {
        "name": "Boston Red Sox",
        "sport": "MLB",
        "emoji": "⚾",
        "espn_rss": "https://www.espn.com/espn/rss/mlb/news",
        "google_query": "Boston+Red+Sox",
        "keywords": ["red sox", "boston red sox", "fenway"],
    },
}


async def fetch_headlines(team_key: str, days: int = 3) -> list[dict]:
    """Fetch recent headlines for a team from ESPN RSS and Google News RSS."""
    if team_key not in TEAMS:
        return []

    team = TEAMS[team_key]
    headlines = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # ESPN RSS
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(team["espn_rss"],
                                    headers={"User-Agent": "Mozilla/5.0"})
            feed = feedparser.parse(resp.text)

        for entry in feed.entries:
            title = entry.get("title", "")
            summary = entry.get("summary", "")
            if any(kw in (title + summary).lower() for kw in team["keywords"]):
                headlines.append({
                    "source": "ESPN",
                    "title": title,
                    "summary": summary[:200] if summary else "",
                    "link": entry.get("link", ""),
                })
                if len(headlines) >= 5:
                    break
    except Exception as e:
        logger.warning(f"ESPN RSS failed for {team_key}: {e}")

    # Google News RSS
    try:
        google_url = (
            f"https://news.google.com/rss/search?q={team['google_query']}"
            f"+{team['sport']}&hl=en-US&gl=US&ceid=US:en"
        )
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(google_url,
                                    headers={"User-Agent": "Mozilla/5.0"})
            feed = feedparser.parse(resp.text)

        for entry in feed.entries[:8]:
            title = entry.get("title", "")
            if title and title not in [h["title"] for h in headlines]:
                headlines.append({
                    "source": "Google News",
                    "title": title,
                    "summary": "",
                    "link": entry.get("link", ""),
                })
    except Exception as e:
        logger.warning(f"Google News RSS failed for {team_key}: {e}")

    logger.info(f"📰 Fetched {len(headlines)} headlines for {team_key}")
    return headlines[:12]  # Cap at 12 headlines per team

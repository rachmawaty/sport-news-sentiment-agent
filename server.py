"""
Sport News Sentiment Agent
Fetches sports news headlines and analyzes sentiment using Claude Haiku.
Heartbeat: daily at 05:00 UTC (4 Claude calls/day max from scheduled runs).
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import cache
from fetcher import fetch_headlines, TEAMS
from sentiment import analyze_sentiment

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone="UTC")


# ============================================================================
# HEARTBEAT — runs daily at 05:00 UTC
# ============================================================================

async def refresh_sentiment_cache() -> None:
    """
    Heartbeat job: fetch headlines and run Claude sentiment for all 4 teams.
    Runs daily at 05:00 UTC. Max 4 Claude Haiku calls per day.
    """
    logger.info("💓 Heartbeat fired — refreshing sentiment cache")
    started_at = datetime.now(timezone.utc)

    for team_key, team in TEAMS.items():
        try:
            headlines = await fetch_headlines(team_key, days=3)
            sentiment = await analyze_sentiment(team["name"], headlines)
            cache.set(team_key, {
                "team": team["name"],
                "sport": team["sport"],
                "emoji": team["emoji"],
                "sentiment": sentiment,
                "headlines": headlines,
            })
            logger.info(f"  ✅ {team['name']}: {sentiment['sentiment']} ({sentiment['score']})")
        except Exception as e:
            logger.error(f"  ❌ Failed for {team_key}: {e}")

    elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
    logger.info(f"💓 Heartbeat complete in {elapsed:.1f}s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.add_job(
        refresh_sentiment_cache,
        trigger=CronTrigger(hour=5, minute=0, timezone="UTC"),
        id="daily_sentiment_refresh",
        name="Daily Sentiment Cache Refresh (Heartbeat)",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("💓 Heartbeat scheduler started — runs daily at 05:00 UTC")
    asyncio.create_task(refresh_sentiment_cache())
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)


# ============================================================================
# APP
# ============================================================================

app = FastAPI(
    title="Sport News Sentiment Agent",
    description="Fetches sports news and analyzes team sentiment using Claude Haiku",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# HELPERS
# ============================================================================

async def get_team_sentiment(team_key: str) -> dict:
    """Return sentiment from cache if fresh, else fetch live and cache."""
    cached = cache.get(team_key)
    if cached:
        logger.info(f"📦 Serving '{team_key}' from cache")
        return cached

    logger.info(f"🌐 Cache miss for '{team_key}' — fetching live")
    team = TEAMS[team_key]
    headlines = await fetch_headlines(team_key, days=3)
    sentiment = await analyze_sentiment(team["name"], headlines)
    result = {
        "team": team["name"],
        "sport": team["sport"],
        "emoji": team["emoji"],
        "sentiment": sentiment,
        "headlines": headlines,
    }
    cache.set(team_key, result)
    return result


# ============================================================================
# MCP ENDPOINT
# ============================================================================

class MCPDecideRequest(BaseModel):
    agent_id: str
    state: Dict[str, Any]


@app.post("/decide")
async def mcp_decide(request: MCPDecideRequest) -> Dict[str, Any]:
    """
    MCP /decide endpoint for agent-to-agent communication.

    Supported tasks via state.task:
    - "get_sentiment": requires state.team (e.g. "celtics")
    - "get_headlines": requires state.team — returns raw headlines only (no Claude)
    - "list_teams": returns supported teams
    - default: returns agent identity
    """
    task = request.state.get("task", "").lower()
    team_key = request.state.get("team", "").lower()
    logger.info(f"📰 /decide — task: '{task}' from: {request.agent_id}")

    if task == "get_sentiment":
        if team_key not in TEAMS:
            return {
                "agent_id": "sport-news-sentiment",
                "actions": [],
                "message": f"Unknown team '{team_key}'. Valid: {', '.join(TEAMS.keys())}",
                "metadata": {"error": True},
            }
        result = await get_team_sentiment(team_key)
        sent = result["sentiment"]
        message = (
            f"📰 {result['emoji']} {result['team']} sentiment: "
            f"{sent['sentiment'].upper()} (score: {sent['score']}) — {sent['summary']}"
        )
        return {
            "agent_id": "sport-news-sentiment",
            "actions": [],
            "message": message,
            "metadata": {
                "type": "sentiment",
                "team": team_key,
                "result": result,
                "cache": cache.get_meta(team_key),
                "last_updated": datetime.now(timezone.utc).isoformat(),
            },
        }

    if task == "get_headlines":
        if team_key not in TEAMS:
            return {
                "agent_id": "sport-news-sentiment",
                "actions": [],
                "message": f"Unknown team '{team_key}'",
                "metadata": {"error": True},
            }
        headlines = await fetch_headlines(team_key, days=3)
        return {
            "agent_id": "sport-news-sentiment",
            "actions": [],
            "message": f"📰 {len(headlines)} headlines for {TEAMS[team_key]['name']}",
            "metadata": {"type": "headlines", "team": team_key, "headlines": headlines},
        }

    if task == "list_teams":
        return {
            "agent_id": "sport-news-sentiment",
            "actions": [],
            "message": f"Supports {len(TEAMS)} teams: {', '.join(TEAMS.keys())}",
            "metadata": {"type": "team_list", "teams": list(TEAMS.keys())},
        }

    # Default identity
    return {
        "agent_id": "sport-news-sentiment",
        "actions": [],
        "message": "Sport News Sentiment Agent — I analyze sports news sentiment using Claude Haiku.",
        "metadata": {
            "type": "identity",
            "supported_tasks": ["get_sentiment", "get_headlines", "list_teams"],
            "teams": list(TEAMS.keys()),
            "hint": "Set state.task to 'get_sentiment' and state.team to get sentiment analysis",
        },
    }


# ============================================================================
# REST ENDPOINTS
# ============================================================================

@app.get("/")
def root():
    return {
        "app": "Sport News Sentiment Agent",
        "version": "1.0.0",
        "description": "Sports news sentiment analysis powered by Claude Haiku",
        "teams": list(TEAMS.keys()),
        "endpoints": {
            "GET /sentiment/{team}": "Get sentiment analysis for a team (cache-first)",
            "GET /headlines/{team}": "Get raw headlines for a team (no Claude)",
            "GET /heartbeat/status": "Scheduler and cache status",
            "POST /decide": "MCP agent-to-agent endpoint",
        },
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "app": "Sport News Sentiment Agent",
        "version": "1.0.0",
        "scheduler_running": scheduler.running,
    }


@app.get("/sentiment/{team}")
async def get_sentiment(team: str):
    """Get sentiment analysis for a team (served from cache when fresh)."""
    team = team.lower()
    if team not in TEAMS:
        return {
            "success": False,
            "error": f"Unknown team: {team}",
            "available": list(TEAMS.keys()),
        }
    result = await get_team_sentiment(team)
    meta = cache.get_meta(team)
    return {"success": True, "cache": meta, **result}


@app.get("/headlines/{team}")
async def get_headlines(team: str):
    """Get raw headlines for a team without running sentiment analysis."""
    team = team.lower()
    if team not in TEAMS:
        return {
            "success": False,
            "error": f"Unknown team: {team}",
            "available": list(TEAMS.keys()),
        }
    headlines = await fetch_headlines(team, days=3)
    return {
        "success": True,
        "team": TEAMS[team]["name"],
        "count": len(headlines),
        "headlines": headlines,
    }


@app.get("/heartbeat/status")
def heartbeat_status():
    """Show heartbeat scheduler and cache state."""
    jobs = scheduler.get_jobs()
    job_info = [
        {
            "id": job.id,
            "name": job.name,
            "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
        }
        for job in jobs
    ]
    cache_state = {
        team: cache.get_meta(team) or "empty"
        for team in TEAMS
    }
    return {
        "scheduler_running": scheduler.running,
        "jobs": job_info,
        "cache": cache_state,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)

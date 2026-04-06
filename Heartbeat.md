# Heartbeat.md — Sport News Sentiment Agent

This file defines the autonomous schedule for the Sport News Sentiment Agent.

---

## Heartbeat: `daily_sentiment_refresh`

**Interval:** Every 24 hours
**Runs at:** 05:00 UTC

**What it does:**
1. Fetch recent headlines (last 3 days) for all 4 Boston teams from ESPN RSS and Google News RSS
2. Run Claude Haiku sentiment analysis on each team's headlines
3. Store results in cache with 24h TTL
4. Results available via `GET /sentiment/{team}` until next refresh

**Claude usage:** Maximum 4 Haiku calls per day (one per team) — kept minimal to control costs.

**What it does NOT do:**
- Does not call Claude more than once per team per day
- Does not send notifications or alerts
- Does not trigger any other agents

> Sentiment is **cache-first** — on-demand requests serve from cache unless stale.
> A fresh Claude call only happens on cache miss (e.g. first request after startup).

---

## Notes

- If a news source is unreachable, the agent logs the failure and uses whatever headlines are available
- If Claude fails, sentiment defaults to neutral (0.0) — no crash
- Cache persists to `.sentiment_cache.json` and survives container restarts

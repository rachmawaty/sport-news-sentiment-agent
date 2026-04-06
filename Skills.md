# Skills.md — Sport News Sentiment Agent

This file defines the skills available in the Sport News Sentiment Agent.
Other agents or humans can invoke these skills via REST API or the MCP /decide endpoint.

---

## Skill: `get_sentiment`

**Description:** Fetch recent sports news headlines and analyze overall team sentiment
using Claude Haiku. Returns a bullish/neutral/bearish rating, score, key signals, and summary.
Results are served from cache when fresh (updated daily at 05:00 UTC).

**Trigger phrases:**
- "What's the sentiment around [team]?"
- "Is there any positive/negative news about [team]?"
- "How is [team] looking in the news?"

**Parameters:**
| Parameter | Type | Description |
|---|---|---|
| `team` | string | Team key: `patriots`, `celtics`, `bruins`, `redsox` |

**REST:** `GET /sentiment/{team}`
**Agent-to-agent:** `POST /decide` with `state: { "task": "get_sentiment", "team": "celtics" }`

**Output includes:**
- `sentiment` — bullish / neutral / bearish
- `score` — float from -1.0 to +1.0
- `key_signals` — list of key news themes
- `summary` — 2-3 sentence narrative
- `headlines` — raw headlines with sources

---

## Skill: `get_headlines`

**Description:** Fetch raw news headlines for a team without running AI analysis.
Useful when another agent wants to do its own reasoning over the news.

**Trigger phrases:**
- "Get me the latest news for [team]"
- "What are the recent headlines for [team]?"

**Parameters:**
| Parameter | Type | Description |
|---|---|---|
| `team` | string | Team key: `patriots`, `celtics`, `bruins`, `redsox` |

**REST:** `GET /headlines/{team}`
**Agent-to-agent:** `POST /decide` with `state: { "task": "get_headlines", "team": "celtics" }`

> ⚠️ This skill does **not** call Claude — headlines only, no AI analysis.

---

## Skill: `list_teams`

**Description:** List all supported Boston sports teams.

**REST:** `GET /`
**Agent-to-agent:** `POST /decide` with `state: { "task": "list_teams" }`

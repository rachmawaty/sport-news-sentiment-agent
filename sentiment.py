"""
Sentiment Engine
Uses Claude to analyze headlines and produce a structured sentiment report.
One Claude call per team — called only during heartbeat or cache miss.
"""

import anthropic
import json
import logging

logger = logging.getLogger(__name__)

client = anthropic.Anthropic()

SYSTEM_PROMPT = """You are a sports analyst specializing in news sentiment analysis.
You will receive a list of recent news headlines about a sports team.
Analyze the overall sentiment and key signals from the news.

Respond ONLY with a valid JSON object — no markdown, no extra text:
{
  "sentiment": "<bullish|neutral|bearish>",
  "score": <float from -1.0 (very bearish) to +1.0 (very bullish)>,
  "key_signals": ["<signal 1>", "<signal 2>", "<signal 3>"],
  "summary": "<2-3 sentence narrative summarizing the news and what it means for the team's upcoming performance>"
}

Scoring guide:
- bullish: team is in good form, positive news (wins, returns from injury, momentum)
- bearish: negative news (losses, injuries, internal issues, fatigue)
- neutral: mixed or no significant news
- score: precise float, e.g. 0.6 for mildly bullish, -0.4 for mildly bearish"""


async def analyze_sentiment(team_name: str, headlines: list[dict]) -> dict:
    """
    Call Claude to analyze sentiment from headlines.
    This is called once per team per day during the heartbeat.
    """
    if not headlines:
        return {
            "sentiment": "neutral",
            "score": 0.0,
            "key_signals": ["No recent news found"],
            "summary": f"No significant recent news found for {team_name}.",
        }

    headlines_text = "\n".join(
        f"- [{h['source']}] {h['title']}"
        + (f": {h['summary']}" if h.get("summary") else "")
        for h in headlines
    )

    user_prompt = f"""Analyze the sentiment of these recent news headlines for {team_name}:

{headlines_text}

Return the JSON sentiment analysis."""

    try:
        message = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )
        raw = message.content[0].text.strip()
        result = json.loads(raw)
        logger.info(f"🧠 Sentiment for {team_name}: {result['sentiment']} ({result['score']})")
        return result
    except json.JSONDecodeError as e:
        logger.error(f"Claude returned invalid JSON for {team_name}: {e}")
        return {
            "sentiment": "neutral",
            "score": 0.0,
            "key_signals": ["Analysis unavailable"],
            "summary": "Sentiment analysis could not be completed.",
        }
    except Exception as e:
        logger.error(f"Claude sentiment failed for {team_name}: {e}")
        return {
            "sentiment": "neutral",
            "score": 0.0,
            "key_signals": ["Analysis unavailable"],
            "summary": f"Sentiment analysis failed: {str(e)}",
        }

"""
Sentiment Cache
In-memory cache backed by JSON file. 24h TTL aligned with heartbeat.
"""

import json
import logging
import os
from datetime import datetime, timezone, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

CACHE_FILE = os.path.join(os.path.dirname(__file__), ".sentiment_cache.json")
CACHE_TTL_HOURS = 24

_cache: dict = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _load_from_disk() -> None:
    global _cache
    if not os.path.exists(CACHE_FILE):
        return
    try:
        with open(CACHE_FILE, "r") as f:
            _cache = json.load(f)
        logger.info(f"📦 Cache loaded from disk ({len(_cache)} entries)")
    except Exception as e:
        logger.warning(f"Could not load cache: {e}")
        _cache = {}


def _save_to_disk() -> None:
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump(_cache, f, indent=2)
    except Exception as e:
        logger.warning(f"Could not save cache: {e}")


def set(key: str, data: dict) -> None:
    entry = {
        "data": data,
        "last_updated": _now().isoformat(),
        "expires_at": (_now() + timedelta(hours=CACHE_TTL_HOURS)).isoformat(),
    }
    _cache[key] = entry
    _save_to_disk()
    logger.info(f"💾 Cache set: '{key}' (expires in {CACHE_TTL_HOURS}h)")


def get(key: str) -> Optional[dict]:
    entry = _cache.get(key)
    if not entry:
        return None
    try:
        expires_at = datetime.fromisoformat(entry["expires_at"])
        if _now() > expires_at:
            logger.info(f"⏰ Cache expired for '{key}'")
            return None
    except Exception:
        return None
    return entry["data"]


def get_meta(key: str) -> Optional[dict]:
    entry = _cache.get(key)
    if not entry:
        return None
    return {
        "last_updated": entry.get("last_updated"),
        "expires_at": entry.get("expires_at"),
    }


def is_stale(key: str) -> bool:
    return get(key) is None


_load_from_disk()

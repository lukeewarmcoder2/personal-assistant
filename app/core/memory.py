# app/core/memory.py
# Memory management for Jarvis (PRODUCTION OPTIMIZED)

import json
import os
import time
import asyncio
import threading
import atexit
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
import logging

from app.core.config import (
    DATA_DIR,
    MAX_SHORT_TERM_PER_SESSION,
    MAX_LONG_TERM_ENTRIES,
    AUTO_SAVE_INTERVAL,
)

logger = logging.getLogger(__name__)


# =========================================================
# PATHS (anchored to project root via config)
# =========================================================

MEMORY_DIR = str(DATA_DIR)
SHORT_TERM_FILE = os.path.join(MEMORY_DIR, "short_term.json")
LONG_TERM_FILE = os.path.join(MEMORY_DIR, "long_term.json")

MEMORY_LOCK = threading.Lock()


# =========================================================
# IN-MEMORY CACHE
# =========================================================

_short_term_cache: Dict[str, List[Dict[str, Any]]] = {}
_long_term_cache: Dict[str, Dict[str, Any]] = {}
_cache_dirty = False
_save_timer: Optional[threading.Timer] = None


# =========================================================
# UTILITIES
# =========================================================

def ensure_memory_dir():
    """Ensure memory directory exists."""
    try:
        os.makedirs(MEMORY_DIR, exist_ok=True)
    except OSError as e:
        logger.error(f"Failed to create memory directory: {e}")


def _load_cache():
    """Load memory files into cache."""
    global _short_term_cache, _long_term_cache

    ensure_memory_dir()

    try:
        if os.path.exists(SHORT_TERM_FILE):
            with open(SHORT_TERM_FILE, 'r', encoding='utf-8') as f:
                _short_term_cache = json.load(f)
        else:
            _short_term_cache = {}
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Failed to load short-term memory: {e}")
        _short_term_cache = {}

    try:
        if os.path.exists(LONG_TERM_FILE):
            with open(LONG_TERM_FILE, 'r', encoding='utf-8') as f:
                _long_term_cache = json.load(f)
        else:
            _long_term_cache = {}
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Failed to load long-term memory: {e}")
        _long_term_cache = {}


def _schedule_auto_save():
    """Schedule automatic save of dirty cache."""
    global _save_timer
    if _save_timer:
        _save_timer.cancel()

    _save_timer = threading.Timer(AUTO_SAVE_INTERVAL, _auto_save)
    _save_timer.daemon = True
    _save_timer.start()


def _auto_save():
    """Automatically save cache if dirty."""
    if _cache_dirty:
        _save_cache()


def _save_cache():
    """Save cache to disk."""
    global _cache_dirty

    with MEMORY_LOCK:
        ensure_memory_dir()

        try:
            with open(SHORT_TERM_FILE, 'w', encoding='utf-8') as f:
                json.dump(_short_term_cache, f, indent=2, ensure_ascii=False)
        except OSError as e:
            logger.error(f"Failed to save short-term memory: {e}")

        try:
            with open(LONG_TERM_FILE, 'w', encoding='utf-8') as f:
                json.dump(_long_term_cache, f, indent=2, ensure_ascii=False)
        except OSError as e:
            logger.error(f"Failed to save long-term memory: {e}")

        _cache_dirty = False
        logger.debug("Memory cache saved")


def _mark_dirty():
    """Mark cache as dirty and schedule save."""
    global _cache_dirty
    _cache_dirty = True
    _schedule_auto_save()


# Initialize cache on import
_load_cache()
atexit.register(_save_cache)


# =========================================================
# SHORT-TERM MEMORY
# =========================================================

def add_short_term(session_id: str, user: str, assistant: str):
    """
    Add conversation to short-term memory (cached for performance).
    """
    with MEMORY_LOCK:
        if session_id not in _short_term_cache:
            _short_term_cache[session_id] = []

        _short_term_cache[session_id].append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "user": user,
            "assistant": assistant
        })

        # Keep only recent messages
        if len(_short_term_cache[session_id]) > MAX_SHORT_TERM_PER_SESSION:
            _short_term_cache[session_id] = _short_term_cache[session_id][-MAX_SHORT_TERM_PER_SESSION:]

        _mark_dirty()


def get_short_term(session_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Get recent short-term memory for session (from cache)."""
    with MEMORY_LOCK:
        return _short_term_cache.get(session_id, [])[-limit:]


# =========================================================
# LONG-TERM MEMORY
# =========================================================

def add_long_term(key: str, value: Any):
    """Add information to long-term memory (cached)."""
    with MEMORY_LOCK:
        _long_term_cache[key] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "value": value
        }

        # Limit total entries (LRU eviction)
        if len(_long_term_cache) > MAX_LONG_TERM_ENTRIES:
            sorted_keys = sorted(
                _long_term_cache.keys(),
                key=lambda k: _long_term_cache[k]["timestamp"]
            )
            for old_key in sorted_keys[:len(_long_term_cache) - MAX_LONG_TERM_ENTRIES]:
                del _long_term_cache[old_key]

        _mark_dirty()


def get_long_term(key: str) -> Optional[Any]:
    """Get information from long-term memory (from cache)."""
    with MEMORY_LOCK:
        entry = _long_term_cache.get(key)
        return entry["value"] if entry else None


def search_long_term(query: str) -> List[Dict[str, Any]]:
    """Search long-term memory for relevant information."""
    with MEMORY_LOCK:
        results = []
        query_lower = query.lower()

        for key, entry in _long_term_cache.items():
            if (query_lower in key.lower() or
                query_lower in str(entry["value"]).lower()):
                results.append({
                    "key": key,
                    **entry
                })

        return results


# =========================================================
# ASYNC WRAPPERS
# =========================================================

async def add_short_term_async(session_id: str, user: str, assistant: str):
    """Async wrapper for add_short_term."""
    await asyncio.get_running_loop().run_in_executor(None, add_short_term, session_id, user, assistant)


async def get_short_term_async(session_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Async wrapper for get_short_term."""
    return await asyncio.get_running_loop().run_in_executor(None, get_short_term, session_id, limit)


async def add_long_term_async(key: str, value: Any):
    """Async wrapper for add_long_term."""
    await asyncio.get_running_loop().run_in_executor(None, add_long_term, key, value)


async def get_long_term_async(key: str) -> Optional[Any]:
    """Async wrapper for get_long_term."""
    return await asyncio.get_running_loop().run_in_executor(None, get_long_term, key)


async def search_long_term_async(query: str) -> List[Dict[str, Any]]:
    """Async wrapper for search_long_term."""
    return await asyncio.get_running_loop().run_in_executor(None, search_long_term, query)

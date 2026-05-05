"""Disk-based cache keyed on input text hash."""

import hashlib
import json
import logging
import os
from typing import Any

import diskcache

logger = logging.getLogger(__name__)

_cache: diskcache.Cache | None = None


def _get_cache() -> diskcache.Cache:
    global _cache
    if _cache is None:
        cache_dir = os.getenv("CACHE_DIR", ".cache")
        _cache = diskcache.Cache(cache_dir)
    return _cache


def cache_key(text: str) -> str:
    return hashlib.sha256(text.strip().lower().encode()).hexdigest()


def get_cached(text: str) -> dict[str, Any] | None:
    key = cache_key(text)
    result = _get_cache().get(key)
    if result:
        logger.info("Cache HIT for key %s", key[:12])
    return result


def set_cached(text: str, value: dict[str, Any]) -> None:
    key = cache_key(text)
    _get_cache().set(key, value, expire=60 * 60 * 24 * 7)  # 7-day TTL
    logger.info("Cached result for key %s", key[:12])

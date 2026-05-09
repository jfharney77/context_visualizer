import hashlib
import threading
from cachetools import TTLCache

_cache: TTLCache = TTLCache(maxsize=500, ttl=300)
_lock = threading.Lock()


def cache_key(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()


def get_cached(content: str) -> int | None:
    with _lock:
        return _cache.get(cache_key(content))


def set_cached(content: str, count: int) -> None:
    with _lock:
        _cache[cache_key(content)] = count

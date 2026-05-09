import asyncio
import os

from .cache import get_cached, set_cached

_client = None
_initialized = False


def _init_client():
    global _client, _initialized
    if _initialized:
        return
    _initialized = True
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if api_key:
        try:
            import anthropic
            _client = anthropic.Anthropic(api_key=api_key)
        except Exception:
            pass


def _count_sync(text: str) -> tuple[int, str]:
    _init_client()

    # Only API results are cached; estimates are not, so adding a key later auto-upgrades
    cached = get_cached(text)
    if cached is not None:
        return cached, "anthropic_api"

    if _client:
        try:
            result = _client.messages.count_tokens(
                model="claude-sonnet-4-5",
                messages=[{"role": "user", "content": text}],
            )
            count = result.input_tokens
            set_cached(text, count)
            return count, "anthropic_api"
        except Exception:
            pass

    return len(text) // 4, "estimate"


async def count_tokens(text: str) -> tuple[int, str]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _count_sync, text)


async def count_many(texts: list[str]) -> list[tuple[int, str]]:
    return list(await asyncio.gather(*[count_tokens(t) for t in texts]))

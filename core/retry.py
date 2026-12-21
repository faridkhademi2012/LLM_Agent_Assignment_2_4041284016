from __future__ import annotations

import asyncio
import random
from typing import Any, Awaitable, Callable

MAX_RATE_LIMIT_ATTEMPTS = 4
BASE_RETRY_DELAY_SECONDS = 1.0
MAX_RETRY_DELAY_SECONDS = 30.0

TRANSIENT_ERROR_NAMES = {
    "RateLimitError", "APITimeoutError", "APIConnectionError", "InternalServerError",
    "TimeoutError", "ConnectTimeout", "ReadTimeout", "ConnectError", "RemoteProtocolError",
}


def is_rate_limit_error(error: Exception) -> bool:
    status = getattr(error, "status_code", None)
    if status == 429 or (isinstance(status, int) and 500 <= status < 600):
        return True
    return (
        error.__class__.__name__ in TRANSIENT_ERROR_NAMES
        or isinstance(error, (asyncio.TimeoutError, ConnectionError))
    )


def retry_after_seconds(error: Exception) -> float | None:
    headers = getattr(error, "headers", None) or {}
    try:
        value = headers.get("retry-after") or headers.get("Retry-After")
    except AttributeError:
        return None
    try:
        return max(0.0, float(value)) if value is not None else None
    except (TypeError, ValueError):
        return None


async def run_agent_with_retry(
    agent,
    task: str,
    *,
    max_attempts: int = MAX_RATE_LIMIT_ATTEMPTS,
    sleep_func: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    random_func: Callable[[], float] = random.random,
):
    for attempt in range(max_attempts):
        try:
            return await agent.run(task=task)
        except Exception as error:
            if not is_rate_limit_error(error) or attempt == max_attempts - 1:
                raise
            retry_after = retry_after_seconds(error)
            exponential = min(MAX_RETRY_DELAY_SECONDS, BASE_RETRY_DELAY_SECONDS * (2 ** attempt))
            delay = retry_after if retry_after is not None else exponential * (0.75 + 0.5 * random_func())
            await sleep_func(min(MAX_RETRY_DELAY_SECONDS, delay))
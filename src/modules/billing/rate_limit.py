"""Rate limiting dependency and WebSocket limiter using Redis with deliberate in-memory fallback."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import HTTPException, Request, Response, status
from redis.asyncio import RedisError

from src.core.config.settings import settings
from src.core.logging.logger import logger
from src.core.security.jwt import InvalidTokenError, decode_token
from src.infrastructure.redis.connection import get_redis_client


@dataclass(frozen=True)
class RateLimitResult:
    """Outcome of a single rate limit check."""

    allowed: bool
    limit: int
    remaining: int
    retry_after: int
    backend: Literal["redis", "memory"]


class _InMemoryRateLimitStore:
    """Thread-safe fixed-window fallback store used when Redis is unavailable."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[int, float]] = {}

    def incr(self, key: str, window: int) -> int:
        now = time.time()
        with self._lock:
            count, expires_at = self._buckets.get(key, (0, now + window))
            if now >= expires_at:
                count = 0
                expires_at = now + window
            count += 1
            self._buckets[key] = (count, expires_at)
            # Prune stale keys opportunistically
            if len(self._buckets) > 4096:
                stale = [k for k, (_, exp) in self._buckets.items() if now >= exp]
                for k in stale:
                    self._buckets.pop(k, None)
            return count

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()


_memory_store = _InMemoryRateLimitStore()


def reset_rate_limit_memory() -> None:
    """Clear in-memory fallback rate-limit buckets (for isolated tests)."""
    _memory_store.clear()


async def check_rate_limit_key(
    bucket_key: str,
    requests: int,
    window: int,
) -> RateLimitResult:
    """Check and increment a fixed-window rate-limit counter in Redis or fallback memory."""
    current_window = int(time.time() // window)
    retry_after = max(1, window - int(time.time() % window))
    full_key = f"dsa:rate_limit:{bucket_key}:{current_window}"

    redis = get_redis_client()
    if redis is not None:
        try:
            pipe = redis.pipeline()
            pipe.incr(full_key)
            pipe.expire(full_key, window)
            results = await pipe.execute()
            current_requests = int(results[0])
            remaining = max(0, requests - current_requests)
            return RateLimitResult(
                allowed=current_requests <= requests,
                limit=requests,
                remaining=remaining,
                retry_after=retry_after,
                backend="redis",
            )
        except (RedisError, OSError, Exception) as exc:
            logger.warning(
                "Redis rate limiter unavailable; falling back to local memory window.",
                key=bucket_key,
                error=str(exc),
            )

    current_requests = _memory_store.incr(full_key, window)
    remaining = max(0, requests - current_requests)
    return RateLimitResult(
        allowed=current_requests <= requests,
        limit=requests,
        remaining=remaining,
        retry_after=retry_after,
        backend="memory",
    )


def _extract_subject_from_header(request: Request) -> str | None:
    """Best-effort extraction of authenticated user ID from Bearer header without raising."""
    auth_header = request.headers.get("authorization") or ""
    if not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        payload = decode_token(token)
        if payload.get("type") == "access" and payload.get("sub"):
            return str(payload["sub"])
    except InvalidTokenError:
        return None
    return None


def _get_client_ip(request: Request) -> str:
    """Resolve client IP honoring X-Forwarded-For when behind ingress/proxy."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown_ip"


def rate_limit(
    requests: int,
    window: int,
    policy: Literal["ip", "user_or_ip"] = "user_or_ip",
    scope: str | None = None,
) -> Callable[..., Any]:
    """FastAPI dependency factory enforcing fixed-window rate limits distinct from daily quotas."""

    async def _rate_limit_dependency(
        request: Request,
        response: Response,
    ) -> None:
        if not settings.rate_limit_enabled:
            return

        if policy == "ip":
            subject = f"ip:{_get_client_ip(request)}"
        else:
            user_id = _extract_subject_from_header(request)
            subject = f"user:{user_id}" if user_id else f"ip:{_get_client_ip(request)}"

        route_scope = scope or request.url.path
        result = await check_rate_limit_key(f"{route_scope}:{subject}", requests=requests, window=window)

        headers = {
            "X-RateLimit-Limit": str(result.limit),
            "X-RateLimit-Remaining": str(result.remaining),
            "X-RateLimit-Backend": result.backend,
        }
        request.state.rate_limit_headers = headers
        for k, v in headers.items():
            response.headers[k] = v

        if not result.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please retry later.",
                headers={
                    **headers,
                    "Retry-After": str(result.retry_after),
                },
            )

    return _rate_limit_dependency

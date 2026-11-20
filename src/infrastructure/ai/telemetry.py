"""AI Gateway Telemetry, Token & Cost Monitoring."""

from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any

from prometheus_client import Counter, Histogram

from src.core.logging.logger import logger
from src.infrastructure.ai.pricing import ModelPricingCatalog
from src.infrastructure.ai.schemas import LLMResponse
from src.infrastructure.telemetry.tracer import get_current_trace_id

LLM_REQUEST_COUNT = Counter(
    "dsa_llm_requests_total",
    "Total LLM generation requests count",
    ["provider", "model", "status"],
)

LLM_TOKEN_COUNT = Counter(
    "dsa_llm_tokens_total",
    "Total LLM tokens consumed",
    ["provider", "model", "type"],
)

LLM_LATENCY = Histogram(
    "dsa_llm_request_duration_seconds",
    "LLM request duration latency in seconds",
    ["provider", "model"],
)

LLM_ESTIMATED_COST_USD = Counter(
    "dsa_llm_cost_usd_total",
    "Total estimated LLM monetary cost in USD",
    ["provider", "model"],
)


@dataclass
class UsageRecord:
    """Individual AI generation usage record."""

    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    cost_usd: float | None
    currency: str
    task_type: str | None
    user_id: str | None
    is_estimated: bool


class AIUsageTracker:
    """Thread-safe in-memory usage and cost aggregator."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[UsageRecord] = []
        self._user_aggregates: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "requests_count": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost_usd": 0.0,
                "models_used": set(),
            }
        )

    def record_usage(
        self,
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float = 0.0,
        task_type: str | None = None,
        user_id: str | None = None,
        is_estimated: bool = False,
    ) -> UsageRecord:
        """Record an LLM usage event, compute exact monetary cost, and update metrics."""
        total_tokens = prompt_tokens + completion_tokens
        cost = ModelPricingCatalog.calculate_cost(model, prompt_tokens, completion_tokens)

        record = UsageRecord(
            provider=provider,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            cost_usd=cost,
            currency="USD",
            task_type=task_type,
            user_id=user_id,
            is_estimated=is_estimated,
        )

        with self._lock:
            self._records.append(record)
            if user_id:
                agg = self._user_aggregates[user_id]
                agg["requests_count"] += 1
                agg["prompt_tokens"] += prompt_tokens
                agg["completion_tokens"] += completion_tokens
                agg["total_tokens"] += total_tokens
                if cost is not None:
                    agg["total_cost_usd"] = round(agg["total_cost_usd"] + cost, 6)
                agg["models_used"].add(model)

        return record

    def get_summary(self, user_id: str | None = None) -> dict[str, Any]:
        """Return usage summary filtered by user or system-wide, separating embeddings from generation."""
        with self._lock:
            user_records = [r for r in self._records if r.user_id == user_id] if user_id else self._records
            exact_count = sum(1 for r in user_records if not r.is_estimated)
            est_count = sum(1 for r in user_records if r.is_estimated)

            embedding_records = [r for r in user_records if r.task_type == "EMBEDDING"]
            generation_records = [r for r in user_records if r.task_type != "EMBEDDING"]

            emb_tokens = sum(r.total_tokens for r in embedding_records)
            emb_cost = sum(r.cost_usd for r in embedding_records if r.cost_usd is not None)
            gen_tokens = sum(r.total_tokens for r in generation_records)
            gen_cost = sum(r.cost_usd for r in generation_records if r.cost_usd is not None)

            total_reqs = len(user_records)
            prompt_toks = sum(r.prompt_tokens for r in user_records)
            comp_toks = sum(r.completion_tokens for r in user_records)
            total_cost = sum(r.cost_usd for r in user_records if r.cost_usd is not None)
            models = sorted(list({r.model for r in user_records}))

            return {
                "user_id": user_id,
                "requests_count": total_reqs,
                "exact_requests_count": exact_count,
                "estimated_requests_count": est_count,
                "prompt_tokens": prompt_toks,
                "completion_tokens": comp_toks,
                "total_tokens": prompt_toks + comp_toks,
                "embedding_tokens": emb_tokens,
                "embedding_cost_usd": round(emb_cost, 6),
                "generation_tokens": gen_tokens,
                "generation_cost_usd": round(gen_cost, 6),
                "total_cost_usd": round(total_cost, 6),
                "currency": "USD",
                "billing_basis": "estimated_catalog_rates",
                "models_used": models,
            }

    def reset_for_tests(self) -> None:
        """Clear usage records for test isolation."""
        with self._lock:
            self._records.clear()
            self._user_aggregates.clear()


usage_tracker = AIUsageTracker()


def record_llm_telemetry(response: Any, user_id: str | None = None, task_type: str | None = None) -> None:
    """Record LLM generation telemetry metrics across Prometheus, OpenTelemetry, and UsageTracker."""
    if not hasattr(response, "provider_name") or not hasattr(response, "model_name"):
        return

    trace_id = get_current_trace_id()

    # Increment Prometheus metrics
    LLM_REQUEST_COUNT.labels(
        provider=response.provider_name,
        model=response.model_name,
        status="success",
    ).inc()

    LLM_TOKEN_COUNT.labels(
        provider=response.provider_name,
        model=response.model_name,
        type="prompt",
    ).inc(response.prompt_tokens)

    LLM_TOKEN_COUNT.labels(
        provider=response.provider_name,
        model=response.model_name,
        type="completion",
    ).inc(response.completion_tokens)

    LLM_LATENCY.labels(
        provider=response.provider_name,
        model=response.model_name,
    ).observe(response.latency_ms / 1000.0)

    # Cost Calculation
    cost = ModelPricingCatalog.calculate_cost(response.model_name, response.prompt_tokens, response.completion_tokens)
    if cost is not None:
        LLM_ESTIMATED_COST_USD.labels(
            provider=response.provider_name,
            model=response.model_name,
        ).inc(cost)

    # In-memory usage recording
    usage_tracker.record_usage(
        provider=response.provider_name,
        model=response.model_name,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        latency_ms=response.latency_ms,
        task_type=task_type,
        user_id=user_id,
        is_estimated=False,
    )

    logger.info(
        "LLM Generation Completed: Provider={}, Model={}, Tokens={}, Latency={}ms, Cost=${}",
        response.provider_name,
        response.model_name,
        response.total_tokens,
        response.latency_ms,
        cost if cost is not None else "unknown",
        trace_id=trace_id,
    )

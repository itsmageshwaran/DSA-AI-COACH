"""Model Pricing and Cost Calculation Module.

Provides dated, per-model pricing rates with explicit currency (USD).
Calculates exact estimated monetary cost for LLM calls.
Unknown models are explicitly marked as None (not assumed to be free).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class ModelPriceRate:
    """Pricing rate per million tokens (USD) as of November 2026."""

    model_name: str
    input_cost_per_1m: float
    output_cost_per_1m: float
    effective_date: str = "2026-11-01"
    currency: str = "USD"


class ModelPricingCatalog:
    """Catalog of known model pricing rates."""

    _RATES: ClassVar[dict[str, ModelPriceRate]] = {
        # OpenAI models
        "gpt-4o": ModelPriceRate("gpt-4o", input_cost_per_1m=2.50, output_cost_per_1m=10.00),
        "gpt-4o-mini": ModelPriceRate("gpt-4o-mini", input_cost_per_1m=0.15, output_cost_per_1m=0.60),
        "text-embedding-3-small": ModelPriceRate(
            "text-embedding-3-small", input_cost_per_1m=0.02, output_cost_per_1m=0.00
        ),
        # Nvidia NIM / Hosted models
        "nvidia/nemotron-3-super-120b-a12b": ModelPriceRate(
            "nvidia/nemotron-3-super-120b-a12b", input_cost_per_1m=0.80, output_cost_per_1m=2.40
        ),
        "meta/llama-3.3-70b-instruct": ModelPriceRate(
            "meta/llama-3.3-70b-instruct", input_cost_per_1m=0.60, output_cost_per_1m=1.80
        ),
        # Deterministic mock models for local testing
        "mock-gpt-4o": ModelPriceRate("mock-gpt-4o", input_cost_per_1m=2.50, output_cost_per_1m=10.00),
        "mock-claude-3-5-sonnet": ModelPriceRate(
            "mock-claude-3-5-sonnet", input_cost_per_1m=3.00, output_cost_per_1m=15.00
        ),
    }

    @classmethod
    def get_rate(cls, model_name: str) -> ModelPriceRate | None:
        """Retrieve the pricing rate for a model. Returns None if model rate is unknown."""
        # Check exact or lower-cased match
        key = model_name.strip()
        if key in cls._RATES:
            return cls._RATES[key]
        return cls._RATES.get(key.lower())

    @classmethod
    def calculate_cost(
        cls,
        model_name: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> float | None:
        """Calculate estimated cost in USD. Returns None if model is unknown."""
        rate = cls.get_rate(model_name)
        if rate is None:
            return None

        cost_input = (prompt_tokens / 1_000_000.0) * rate.input_cost_per_1m
        cost_output = (completion_tokens / 1_000_000.0) * rate.output_cost_per_1m
        return round(cost_input + cost_output, 6)

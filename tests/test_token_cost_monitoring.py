"""Tests for Token & Cost Monitoring, Pricing Catalog, and Usage Analytics."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from src.infrastructure.ai.pricing import ModelPricingCatalog
from src.infrastructure.ai.telemetry import usage_tracker


def test_model_pricing_catalog_known_models() -> None:
    """Verify known model rates are returned with correct USD pricing."""
    rate_gpt4o = ModelPricingCatalog.get_rate("gpt-4o")
    assert rate_gpt4o is not None
    assert rate_gpt4o.currency == "USD"
    assert rate_gpt4o.input_cost_per_1m == 2.50
    assert rate_gpt4o.output_cost_per_1m == 10.00

    rate_nim = ModelPricingCatalog.get_rate("nvidia/nemotron-3-super-120b-a12b")
    assert rate_nim is not None
    assert rate_nim.input_cost_per_1m == 0.80


def test_model_pricing_unknown_model_marked_none() -> None:
    """Verify unknown models return None rather than silently assuming zero cost."""
    rate_unknown = ModelPricingCatalog.get_rate("unsupported-custom-llm-v99")
    assert rate_unknown is None

    cost_unknown = ModelPricingCatalog.calculate_cost("unsupported-custom-llm-v99", 1000, 500)
    assert cost_unknown is None


def test_calculate_model_cost_accuracy() -> None:
    """Verify cost calculation: 1,000,000 prompt tokens + 1,000,000 completion tokens of gpt-4o = $12.50."""
    cost = ModelPricingCatalog.calculate_cost("gpt-4o", prompt_tokens=1_000_000, completion_tokens=1_000_000)
    assert cost == 12.50

    # 10,000 prompt tokens + 2,000 completion tokens:
    # 0.01M * 2.50 = 0.025; 0.002M * 10.00 = 0.02; total = 0.045
    cost_small = ModelPricingCatalog.calculate_cost("gpt-4o", prompt_tokens=10_000, completion_tokens=2_000)
    assert cost_small == 0.045


def test_ai_usage_tracker_aggregation() -> None:
    """Verify AIUsageTracker records and aggregates user tokens and costs."""
    usage_tracker.reset_for_tests()

    user_id = "test_user_usage_1"
    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=5000,
        completion_tokens=1000,
        latency_ms=350.0,
        task_type="SOCRATIC_TUTOR",
        user_id=user_id,
    )

    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=2000,
        completion_tokens=500,
        latency_ms=210.0,
        task_type="CODE_REVIEW",
        user_id=user_id,
    )

    summary = usage_tracker.get_summary(user_id=user_id)
    assert summary["requests_count"] == 2
    assert summary["prompt_tokens"] == 7000
    assert summary["completion_tokens"] == 1500
    assert summary["total_tokens"] == 8500
    assert summary["total_cost_usd"] > 0.0
    assert summary["currency"] == "USD"
    assert "gpt-4o" in summary["models_used"]


@pytest.mark.anyio
async def test_api_ai_usage_endpoint(auth_client: AsyncClient) -> None:
    """Verify GET /api/v1/ai/usage returns authenticated usage and cost summary."""
    response = await auth_client.get("/api/v1/ai/usage")
    assert response.status_code == 200

    data = response.json()
    assert "total_tokens" in data
    assert "total_cost_usd" in data
    assert data["currency"] == "USD"
    assert "requests_count" in data
    assert "billing_basis" in data
    assert data["billing_basis"] == "estimated_catalog_rates"


def test_ai_usage_tracker_exact_vs_estimated() -> None:
    """Verify tracker accurately distinguishes exact provider tokens from streaming estimates."""
    usage_tracker.reset_for_tests()
    uid = "user_exact_vs_est"

    # 1. Exact request from generate()
    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=120.0,
        user_id=uid,
        is_estimated=False,
    )

    # 2. Estimated request from generate_stream()
    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=80,
        completion_tokens=40,
        latency_ms=250.0,
        user_id=uid,
        is_estimated=True,
    )

    summary = usage_tracker.get_summary(user_id=uid)
    assert summary["requests_count"] == 2
    assert summary["exact_requests_count"] == 1
    assert summary["estimated_requests_count"] == 1
    assert summary["billing_basis"] == "estimated_catalog_rates"


def test_ai_usage_tracker_embedding_attribution() -> None:
    """Verify tracker records embedding costs and tokens separately from generation."""
    usage_tracker.reset_for_tests()
    uid = "user_emb_test"

    # Generation call
    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=1000,
        completion_tokens=500,
        task_type="SOCRATIC_TUTOR",
        user_id=uid,
    )

    # Embedding call (text-embedding-3-small: $0.02 per 1M tokens)
    usage_tracker.record_usage(
        provider="openai",
        model="text-embedding-3-small",
        prompt_tokens=50000,
        completion_tokens=0,
        task_type="EMBEDDING",
        user_id=uid,
    )

    summary = usage_tracker.get_summary(user_id=uid)
    assert summary["requests_count"] == 2
    assert summary["generation_tokens"] == 1500
    assert summary["embedding_tokens"] == 50000
    assert summary["embedding_cost_usd"] == 0.001
    assert summary["total_tokens"] == 51500


@pytest.mark.anyio
async def test_failed_validation_records_tokens_and_fails_coaching() -> None:
    """Verify provider calls failing JSON validation still record consumed tokens while coaching fails."""
    from unittest.mock import AsyncMock, patch
    from src.infrastructure.agents.tutor_service import tutor_service
    from src.infrastructure.ai.schemas import LLMResponse
    from src.infrastructure.ai.structured_output import StructuredOutputValidationError

    usage_tracker.reset_for_tests()
    uid = "user_json_fail_test"
    sess_id = "sess_json_fail_test"

    # Simulate gateway returning non-JSON response with 150 prompt tokens, 50 completion tokens
    fake_resp = LLMResponse(
        content="I am an LLM but I refused to output valid JSON matching the schema.",
        model_name="mock-gpt-4o",
        provider_name="mock",
        prompt_tokens=150,
        completion_tokens=50,
        total_tokens=200,
        latency_ms=45.0,
        finish_reason="stop",
    )

    with patch.object(tutor_service.gateway, "generate", new_callable=AsyncMock) as mock_gen:
        # Both attempt 1 and attempt 2 return non-JSON
        async def side_effect(*args, **kwargs):
            from src.infrastructure.ai.telemetry import record_llm_telemetry
            record_llm_telemetry(fake_resp, user_id=uid, task_type="SOCRATIC_TUTOR")
            return fake_resp

        mock_gen.side_effect = side_effect

        with pytest.raises(StructuredOutputValidationError) as exc_info:
            await tutor_service.socratic_guide_structured(
                session_id=sess_id,
                user_id=uid,
                code="def two_sum(nums, target): pass",
            )

        assert "Failed to decode JSON" in str(exc_info.value) or "failed to produce valid" in str(exc_info.value)

    # 1. Tokens were consumed and recorded for both attempts (200 * 2 = 400)
    summary = usage_tracker.get_summary(user_id=uid)
    assert summary["requests_count"] == 2
    assert summary["total_tokens"] == 400
    assert summary["exact_requests_count"] == 2

    # 2. Verify no assistant coaching turn was saved to the session
    from src.infrastructure.database.session import AsyncSessionFactory
    from src.domain.learning.models import TutorSession
    from sqlalchemy import select
    import json
    async with AsyncSessionFactory() as db:
        stmt = select(TutorSession).where(TutorSession.id == sess_id)
        res = await db.execute(stmt)
        session_obj = res.scalars().first()
        if session_obj:
            messages = json.loads(session_obj.messages_json)
            # Must not contain any assistant turn
            assistant_turns = [m for m in messages if m.get("role") == "assistant"]
            assert len(assistant_turns) == 0, "Fake coaching must not be persisted on validation failure"


@pytest.mark.anyio
async def test_student_usage_isolation(auth_client: AsyncClient) -> None:
    """Verify non-admin students cannot view system-wide or other users' usage."""
    usage_tracker.reset_for_tests()

    # Record usage for student A (current auth user)
    # GET /api/v1/ai/usage to find auth user ID
    initial_resp = await auth_client.get("/api/v1/ai/usage")
    assert initial_resp.status_code == 200
    my_uid = initial_resp.json()["user_id"]

    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=100,
        completion_tokens=50,
        user_id=my_uid,
    )

    # Record usage for a different student B
    usage_tracker.record_usage(
        provider="openai",
        model="gpt-4o",
        prompt_tokens=9999,
        completion_tokens=9999,
        user_id="other_student_id",
    )

    # Student requests other user or all_users
    resp = await auth_client.get("/api/v1/ai/usage?user_id=other_student_id&all_users=true")
    assert resp.status_code == 200
    data = resp.json()

    # Must be strictly isolated to my_uid!
    assert data["user_id"] == my_uid
    assert data["total_tokens"] == 150
    assert data["requests_count"] == 1

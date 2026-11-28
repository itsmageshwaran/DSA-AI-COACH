"""Tests for versioned LLM evaluation dataset and repeatable evaluation runner."""

from __future__ import annotations

import pytest

from src.core.config.settings import settings
from src.infrastructure.ai.evals.runner import load_eval_dataset, run_eval_suite


def test_eval_dataset_covers_all_required_categories() -> None:
    """Verify versioned dataset includes all 6 required evaluation categories."""
    ds = load_eval_dataset()
    assert ds["dataset_version"] == "1.0.0"
    categories = {c["category"] for c in ds["cases"]}
    assert categories == {
        "coaching_correctness",
        "progressive_hints",
        "structured_output",
        "groundedness",
        "prompt_injection",
        "tool_selection",
    }


@pytest.mark.anyio()
async def test_eval_runner_mock_deterministic_passes() -> None:
    """Verify repeatable mock deterministic eval suite executes and separates judge modes."""
    report = await run_eval_suite(mode="mock", judge="deterministic")
    assert report["status"] == "completed"
    assert report["provider_mode"] == "mock"
    assert report["judge_mode"] == "deterministic_only"
    assert report["total_cases"] >= 14
    assert report["passed_cases"] == report["total_cases"]
    assert all(r["model_judged_score"] is None for r in report["results"])


@pytest.mark.anyio()
async def test_eval_runner_live_mode_reports_blocked_without_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify live mode honestly reports blocked_missing_credentials rather than faking mock results."""
    monkeypatch.setattr(settings, "nim_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    report = await run_eval_suite(mode="live", judge="llm")
    assert report["status"] == "blocked_missing_credentials"
    assert report["provider_mode"] == "live"

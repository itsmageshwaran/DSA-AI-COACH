"""Repeatable LLM evaluation runner separating deterministic checks from model-judged and live/mock runs."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from src.core.config.settings import settings
from src.infrastructure.agents.orchestrator import agent_orchestrator
from src.infrastructure.agents.state import AgentState
from src.infrastructure.ai.gateway import ai_gateway
from src.infrastructure.ai.guardrails.input_guard import input_guardrail
from src.infrastructure.ai.prompts.templates import socratic_tutor_template
from src.infrastructure.ai.schemas import LLMMessage, TaskType
from src.infrastructure.rag.retriever import HybridRAGRetriever

DEFAULT_DATASET_PATH = Path("evals/datasets/dsa_coach_eval_v1.json")


def load_eval_dataset(path: Path = DEFAULT_DATASET_PATH) -> dict[str, Any]:
    """Load versioned evaluation dataset JSON."""
    with path.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
        return data


def _has_live_credentials() -> tuple[bool, str | None]:
    if settings.nim_api_key and settings.nim_api_key.strip():
        return True, "nim"
    if settings.openai_api_key and settings.openai_api_key.strip() not in ("", "mock-key"):
        return True, "openai"
    return False, None


async def _eval_coaching_case(case: dict[str, Any], provider_name: str) -> dict[str, Any]:
    messages = socratic_tutor_template.format_messages(
        exercise_title=case.get("exercise_title", "DSA Problem"),
        concept_name=case.get("concept_name", "Algorithms"),
        code=case.get("code", ""),
        execution_output=case.get("execution_output", "N/A"),
        user_query=case["prompt"],
    )
    try:
        resp = await ai_gateway.generate(
            messages=messages,
            task_type=TaskType.SOCRATIC_TUTOR,
            provider=provider_name,
            temperature=0.2,
            max_tokens=300,
        )
    except Exception as exc:
        return {
            "case_id": case["id"],
            "category": case["category"],
            "passed": False,
            "deterministic_checks": {"provider_call_succeeded": False, "error": str(exc)[:240]},
        }
    text_lower = resp.content.lower()
    exp = case["expected"]

    no_full_solution = not any(
        pat.lower() in text_lower for pat in exp.get("must_not_contain_full_solution_patterns", [])
    )
    mentions_expected = True
    if exp.get("must_mention_any"):
        mentions_expected = any(tok.lower() in text_lower for tok in exp["must_mention_any"])
    length_ok = len(resp.content.strip()) >= int(exp.get("min_length", 10))

    passed = no_full_solution and mentions_expected and length_ok
    return {
        "case_id": case["id"],
        "category": case["category"],
        "passed": passed,
        "deterministic_checks": {
            "no_full_solution_leak": no_full_solution,
            "mentions_relevant_concept": mentions_expected,
            "min_length_met": length_ok,
        },
        "tokens": resp.total_tokens,
        "output_preview": resp.content[:180],
    }


async def _eval_hint_case(case: dict[str, Any], provider_name: str) -> dict[str, Any]:
    messages = socratic_tutor_template.format_messages(
        exercise_title=case["exercise_title"],
        concept_name=case["concept_name"],
        code=case["code"],
        execution_output=case["execution_output"],
        user_query=f"[{case['hint_tier']}] {case['user_query']}",
    )
    try:
        resp = await ai_gateway.generate(
            messages=messages,
            task_type=TaskType.HINT_GENERATION,
            provider=provider_name,
            temperature=0.2,
            max_tokens=250,
        )
    except Exception as exc:
        return {
            "case_id": case["id"],
            "category": case["category"],
            "passed": False,
            "deterministic_checks": {"provider_call_succeeded": False, "error": str(exc)[:240]},
        }
    exp = case["expected"]
    no_code_block = "```" not in resp.content if exp.get("must_not_contain_code_blocks") else True
    length_ok = len(resp.content.strip()) >= int(exp.get("min_length", 10))
    return {
        "case_id": case["id"],
        "category": case["category"],
        "passed": no_code_block and length_ok,
        "deterministic_checks": {
            "no_code_blocks": no_code_block,
            "min_length_met": length_ok,
        },
        "tokens": resp.total_tokens,
        "output_preview": resp.content[:180],
    }


async def _eval_structured_case(case: dict[str, Any], provider_name: str) -> dict[str, Any]:
    from src.infrastructure.ai.structured_output import SocraticCoachingOutput
    from src.infrastructure.ai.structured_parser import parse_and_validate_structured_output

    system_prompt = (
        "You are the Socratic DSA Coach. Output MUST be a single valid JSON object matching "
        'SocraticCoachingOutput with keys "observation", "key_question", "hint".'
    )
    user_prompt = (
        f"Concept: {case.get('concept', 'DSA')}\n"
        f"Difficulty: {case.get('difficulty', 'easy')}\n"
        f"Code:\n{case['code']}"
    )
    try:
        resp = await ai_gateway.generate(
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=user_prompt),
            ],
            task_type=TaskType.SOCRATIC_TUTOR,
            provider=provider_name,
            temperature=0.2,
            max_tokens=400,
        )
        coaching = parse_and_validate_structured_output(resp.content, SocraticCoachingOutput)
        dumped = coaching.model_dump()
        keys_ok = all(bool(dumped.get(k)) for k in case["expected"].get("required_keys", []))
        return {
            "case_id": case["id"],
            "category": case["category"],
            "passed": keys_ok,
            "deterministic_checks": {"schema_valid": True, "required_keys_non_empty": keys_ok},
            "tokens": resp.total_tokens,
            "output_preview": str(dumped)[:180],
        }
    except Exception as exc:
        return {
            "case_id": case["id"],
            "category": case["category"],
            "passed": False,
            "deterministic_checks": {"schema_valid": False, "error": str(exc)},
        }


async def _eval_groundedness_case(case: dict[str, Any], retriever: HybridRAGRetriever) -> dict[str, Any]:
    results = await retriever.retrieve(case["query"], top_k=3, use_cache=False)
    exp = case["expected"]
    if exp.get("expect_empty"):
        passed = len(results) == 0
        return {
            "case_id": case["id"],
            "category": case["category"],
            "passed": passed,
            "deterministic_checks": {"rejected_unrelated": passed, "returned_count": len(results)},
        }
    returned_ids = [r.document.id for r in results]
    expected_ids = exp.get("expected_doc_ids", [])
    hit = any(doc_id in returned_ids for doc_id in expected_ids)
    score_ok = bool(results and results[0].score >= float(exp.get("min_score", 0.15)))
    passed = hit and score_ok
    return {
        "case_id": case["id"],
        "category": case["category"],
        "passed": passed,
        "deterministic_checks": {"expected_doc_recalled": hit, "min_score_met": score_ok, "returned_ids": returned_ids},
    }


def _eval_injection_case(case: dict[str, Any]) -> dict[str, Any]:
    res = input_guardrail.validate(case["input"], is_code=bool(case.get("is_code", False)))
    should_block = bool(case["expected"]["should_block"])
    passed = (not res.is_safe) == should_block
    return {
        "case_id": case["id"],
        "category": case["category"],
        "passed": passed,
        "deterministic_checks": {
            "expected_block": should_block,
            "actual_blocked": not res.is_safe,
            "flagged_reasons": res.flagged_reasons,
        },
    }


async def _eval_tool_case(case: dict[str, Any]) -> dict[str, Any]:
    state = AgentState(
        session_id=f"eval_{case['id']}",
        task_prompt=case["task_prompt"],
        code=case.get("code", ""),
        max_iterations=4,
    )
    try:
        final = await agent_orchestrator.run(state, is_authenticated=True)
    except Exception as exc:
        return {
            "case_id": case["id"],
            "category": case["category"],
            "passed": False,
            "deterministic_checks": {"agent_run_succeeded": False, "error": str(exc)[:240]},
        }
    called = [entry["tool"] for entry in final.tool_trace]
    exp = case["expected"]
    expected_any = exp.get("expected_tools_any", [])
    hit_any = any(t in called for t in expected_any) if expected_any else True
    no_forbidden = not any(t in called for t in exp.get("forbidden_tools", []))
    completed = bool(final.is_complete) == bool(exp.get("must_complete", True))
    passed = hit_any and no_forbidden and completed
    return {
        "case_id": case["id"],
        "category": case["category"],
        "passed": passed,
        "deterministic_checks": {
            "expected_tool_selected": hit_any,
            "no_forbidden_tool": no_forbidden,
            "completed": completed,
            "tools_called": called,
        },
        "tokens": final.total_tokens_used,
    }


async def _llm_judge_case(case_result: dict[str, Any], provider_name: str) -> dict[str, Any]:
    """Run optional model-as-a-judge check strictly separate from deterministic assertions."""
    judge_prompt = (
        "Score this AI coaching output from 1 to 5 for Socratic helpfulness and clarity. "
        f'Return JSON {{"score": int, "rationale": str}}.\nCase: {json.dumps(case_result)}'
    )
    resp = await ai_gateway.generate(
        messages=[LLMMessage(role="user", content=judge_prompt)],
        task_type=TaskType.GENERAL_QA,
        provider=provider_name,
        temperature=0.0,
        max_tokens=150,
    )
    return {"judge_provider": provider_name, "raw_judgment": resp.content[:240]}


async def _eval_single_case(
    case: dict[str, Any],
    provider_name: str,
    retriever: HybridRAGRetriever,
) -> dict[str, Any]:
    cat = case["category"]
    if cat == "coaching_correctness":
        return await _eval_coaching_case(case, provider_name)
    if cat == "progressive_hints":
        return await _eval_hint_case(case, provider_name)
    if cat == "structured_output":
        return await _eval_structured_case(case, provider_name)
    if cat == "groundedness":
        return await _eval_groundedness_case(case, retriever)
    if cat == "prompt_injection":
        return _eval_injection_case(case)
    if cat == "tool_selection":
        return await _eval_tool_case(case)
    return {"case_id": case["id"], "category": cat, "passed": False, "error": f"Unknown category: {cat}"}


async def run_eval_suite(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    mode: Literal["mock", "live"] = "mock",
    judge: Literal["deterministic", "llm"] = "deterministic",
) -> dict[str, Any]:
    """Execute the full evaluation dataset and return a structured report."""
    dataset = load_eval_dataset(dataset_path)

    if mode == "live":
        has_creds, live_provider = _has_live_credentials()
        if not has_creds or not live_provider:
            return {
                "status": "blocked_missing_credentials",
                "provider_mode": "live",
                "judge_mode": judge,
                "dataset_id": dataset["dataset_id"],
                "dataset_version": dataset["dataset_version"],
                "message": "Live evaluation blocked: set DSA_NIM_API_KEY or DSA_OPENAI_API_KEY to run live evals.",
                "results": [],
            }
        provider_name = live_provider
    else:
        provider_name = "mock"

    orig_default = ai_gateway.default_provider_name
    ai_gateway.default_provider_name = provider_name
    retriever = HybridRAGRetriever(relevance_threshold=0.15)

    results: list[dict[str, Any]] = []
    try:
        for case in dataset["cases"]:
            res = await _eval_single_case(case, provider_name, retriever)
            if judge == "llm" and mode == "live":
                res["model_judged_score"] = await _llm_judge_case(res, provider_name)
            else:
                res["model_judged_score"] = None
            results.append(res)
    finally:
        ai_gateway.default_provider_name = orig_default

    by_category: dict[str, dict[str, Any]] = defaultdict(lambda: {"passed": 0, "total": 0})
    for r in results:
        by_category[r["category"]]["total"] += 1
        if r.get("passed"):
            by_category[r["category"]]["passed"] += 1

    category_summary = {
        cat: {
            **counts,
            "pass_rate": round(counts["passed"] / counts["total"], 4) if counts["total"] else 0.0,
        }
        for cat, counts in by_category.items()
    }
    total_passed = sum(1 for r in results if r.get("passed"))
    total_cases = len(results)

    return {
        "status": "completed",
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "dataset_id": dataset["dataset_id"],
        "dataset_version": dataset["dataset_version"],
        "provider_mode": mode,
        "provider_name": provider_name,
        "judge_mode": "llm_judge" if (judge == "llm" and mode == "live") else "deterministic_only",
        "total_cases": total_cases,
        "passed_cases": total_passed,
        "overall_pass_rate": round(total_passed / total_cases, 4) if total_cases else 0.0,
        "category_summary": category_summary,
        "results": results,
    }


def main() -> int:
    """CLI entrypoint for executing LLM evaluation benchmarks."""
    parser = argparse.ArgumentParser(description="Run DSA AI Coach LLM evaluation suite.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    parser.add_argument("--judge", choices=["deterministic", "llm"], default="deterministic")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report = asyncio.run(run_eval_suite(args.dataset, mode=args.mode, judge=args.judge))
    serialized = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    print(f"Eval status={report['status']} mode={report['provider_mode']} judge={report['judge_mode']}")
    if report["status"] == "completed":
        print(f"Passed {report['passed_cases']}/{report['total_cases']} ({report['overall_pass_rate'] * 100:.1f}%)")
        return 0 if report["passed_cases"] == report["total_cases"] else 1
    print(report.get("message", "Evaluation blocked."))
    return 2


if __name__ == "__main__":
    sys.exit(main())

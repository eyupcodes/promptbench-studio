import asyncio
from typing import Any
from uuid import uuid4

import pytest

from promptbench_studio.domain.schemas import (
    EvaluationConfig,
    RunResult,
    RunStatus,
    UsageMetrics,
)
from promptbench_studio.services.evaluation_service import evaluate_results


def make_result() -> RunResult:
    return RunResult(
        test_id=uuid4(),
        model_id=uuid4(),
        model_key="synthetic/model",
        output_text="The answer is 42",
        metrics=UsageMetrics(latency_ms=1),
        status=RunStatus.SUCCESS,
    )


async def test_evaluate_results_runs_rules_and_judge() -> None:
    async def completion(**_kwargs: Any) -> dict[str, Any]:
        return {"choices": [{"message": {"content": '{"score": 0.9, "explanation": "Accurate"}'}}]}

    evaluations = await evaluate_results(
        [make_result()],
        EvaluationConfig(
            required_phrases=("42",),
            judge_model="synthetic/judge",
            judge_criterion="Accuracy",
        ),
        completion,
    )

    assert [evaluation.evaluator_type for evaluation in evaluations] == [
        "required_phrase",
        "llm_judge",
    ]
    assert evaluations[-1].score == 0.9


async def test_evaluate_results_accepts_empty_configuration() -> None:
    assert await evaluate_results([make_result()], EvaluationConfig()) == []


async def test_evaluate_results_skips_failed_runs() -> None:
    failed = make_result().model_copy(update={"status": RunStatus.ERROR})

    assert await evaluate_results([failed], EvaluationConfig(required_phrases=("42",))) == []


def test_evaluate_results_sync_runs_without_active_event_loop() -> None:
    from promptbench_studio.services.evaluation_service import evaluate_results_sync

    evaluations = evaluate_results_sync([make_result()], EvaluationConfig(required_phrases=("42",)))

    assert evaluations[0].score == 1


async def test_evaluate_results_records_a_failed_judge_call_and_continues() -> None:
    calls = 0

    async def completion(**_kwargs: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("429 rate limit api_key=sk-abcdefabcdefabcdefabcdef")
        return {"choices": [{"message": {"content": '{"score": 0.8, "explanation": "ok"}'}}]}

    evaluations = await evaluate_results(
        [make_result(), make_result()],
        EvaluationConfig(judge_model="synthetic/judge", judge_criterion="Accuracy"),
        completion,
    )

    assert [evaluation.score for evaluation in evaluations] == [None, 0.8]
    failed = evaluations[0]
    assert failed.evaluator_type == "llm_judge"
    assert failed.criterion == "Accuracy"
    assert failed.explanation.startswith("Judge call failed: 429 rate limit")
    assert "sk-abcdef" not in failed.explanation


async def test_evaluate_results_names_an_error_without_a_message() -> None:
    async def completion(**_kwargs: Any) -> dict[str, Any]:
        raise TimeoutError

    evaluations = await evaluate_results(
        [make_result()],
        EvaluationConfig(judge_model="synthetic/judge", judge_criterion="Accuracy"),
        completion,
    )

    assert evaluations[0].explanation == "Judge call failed: TimeoutError"


async def test_evaluate_results_does_not_swallow_cancellation() -> None:
    async def completion(**_kwargs: Any) -> dict[str, Any]:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await evaluate_results(
            [make_result()],
            EvaluationConfig(judge_model="synthetic/judge", judge_criterion="Accuracy"),
            completion,
        )

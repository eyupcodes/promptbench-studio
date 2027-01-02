from decimal import Decimal
from uuid import uuid4

from promptbench_studio.domain.schemas import EvaluationResult, RunResult, RunStatus, UsageMetrics
from promptbench_studio.services.report_service import (
    build_comparison,
    model_quality_scores,
    run_quality_scores,
    select_best_model,
)


def make_result(model: str, latency: int, cost: str | None) -> RunResult:
    return RunResult(
        test_id=uuid4(),
        model_id=uuid4(),
        model_key=model,
        output_text="42",
        metrics=UsageMetrics(
            latency_ms=latency,
            input_tokens=2,
            output_tokens=1,
            total_tokens=3,
            estimated_cost_usd=Decimal(cost) if cost else None,
            characters=2,
            words=1,
        ),
        status=RunStatus.SUCCESS,
    )


def test_build_comparison_preserves_unknown_cost() -> None:
    frame = build_comparison([make_result("a", 10, None)])

    assert frame.loc[0, "estimated_cost_usd"] is None


def test_select_best_model_returns_none_without_success() -> None:
    failed = make_result("failed", 1, None).model_copy(update={"status": RunStatus.ERROR})

    assert select_best_model([failed], {}) is None


def test_select_best_model_uses_score_then_latency() -> None:
    results = [make_result("slow", 50, "0.1"), make_result("fast", 10, "0.2")]

    winner = select_best_model(results, {"slow": 0.9, "fast": 0.9})

    assert winner == "fast"


def test_select_best_model_requires_quality_evidence() -> None:
    results = [make_result("fast", 10, "0.2")]

    assert select_best_model(results, {}) is None


def test_select_best_model_ignores_unscored_models() -> None:
    results = [make_result("unscored", 1, "0.001"), make_result("scored", 50, "0.2")]

    assert select_best_model(results, {"scored": 0.8}) == "scored"


def make_evaluation(run: RunResult, score: float | None) -> EvaluationResult:
    return EvaluationResult(
        run_id=run.id, evaluator_type="test", criterion="c", score=score, explanation="e"
    )


def test_run_quality_scores_average_each_run_and_skip_unscored() -> None:
    first, second, unscored = (make_result("a", 1, None) for _ in range(3))
    evaluations = [
        make_evaluation(first, 1.0),
        make_evaluation(first, 0.5),
        make_evaluation(second, 0.0),
        make_evaluation(unscored, None),
    ]

    assert run_quality_scores(evaluations) == {first.id: 0.75, second.id: 0.0}


def test_model_quality_scores_average_repeated_runs_of_a_model() -> None:
    first, second, other = (
        make_result("a", 1, None),
        make_result("a", 1, None),
        make_result("b", 1, None),
    )
    evaluations = [
        make_evaluation(first, 1.0),
        make_evaluation(second, 0.5),
        make_evaluation(other, 0.6),
    ]

    scores = model_quality_scores([first, second, other], evaluations)

    assert scores == {"a": 0.75, "b": 0.6}
    assert select_best_model([first, second, other], scores) == "a"

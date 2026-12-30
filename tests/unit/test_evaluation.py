import json
import time
from uuid import uuid4

import pytest

from promptbench_studio.domain.schemas import (
    EvaluationConfig,
    RunResult,
    RunStatus,
    UsageMetrics,
)
from promptbench_studio.evaluation.engine import evaluate_deterministic
from promptbench_studio.evaluation.rules import evaluate_rules
from promptbench_studio.evaluation.schema_validator import evaluate_json_schema


def test_rule_evaluation_scores_each_criterion() -> None:
    config = EvaluationConfig(
        required_phrases=("answer",),
        forbidden_phrases=("secret",),
        regex_patterns=(r"\b42\b",),
        min_words=2,
        max_words=5,
    )

    results = evaluate_rules(uuid4(), "The answer is 42", config)

    assert results
    assert all(result.score == 1 for result in results)


def test_regex_unicode_properties_are_accepted_and_evaluated() -> None:
    config = EvaluationConfig(regex_patterns=(r"^\p{L}+$",))

    results = evaluate_rules(uuid4(), "İstanbul", config)

    assert [result.score for result in results] == [1.0]


def test_regex_evaluation_times_out_catastrophic_backtracking() -> None:
    config = EvaluationConfig(regex_patterns=(r"(a+)+$",))
    started = time.perf_counter()

    results = evaluate_rules(uuid4(), "a" * 100_000 + "b", config)

    assert time.perf_counter() - started < 1
    assert results[0].score == 0
    assert "timed out" in results[0].explanation.lower()


def test_json_schema_evaluation_rejects_invalid_payload() -> None:
    result = evaluate_json_schema(
        uuid4(),
        '{"answer": "wrong type"}',
        {
            "type": "object",
            "properties": {"answer": {"type": "integer"}},
            "required": ["answer"],
        },
    )

    assert result.score == 0
    assert "not of type" in result.explanation


def test_deterministic_engine_includes_successful_schema_check() -> None:
    run = RunResult(
        test_id=uuid4(),
        model_id=uuid4(),
        model_key="synthetic/model",
        output_text='{"answer": 42}',
        metrics=UsageMetrics(latency_ms=1),
        status=RunStatus.SUCCESS,
    )
    config = EvaluationConfig(
        required_phrases=("answer",),
        json_schema={
            "type": "object",
            "properties": {"answer": {"type": "integer"}},
            "required": ["answer"],
        },
    )

    results = evaluate_deterministic(run, config)

    assert len(results) == 2
    assert all(result.score == 1 for result in results)


def test_phrase_rules_match_equivalent_unicode_spellings() -> None:
    decomposed = "cafe" + chr(0x0301)  # "e" + combining acute accent
    fullwidth = "".join(chr(0xFF41 + offset) for offset in range(3))  # fullwidth "abc"
    config = EvaluationConfig(required_phrases=("caf\u00e9", "ABC"))

    results = evaluate_rules(uuid4(), f"Ein {decomposed} und {fullwidth}", config)

    assert [result.score for result in results] == [1.0, 1.0]


def test_forbidden_phrase_is_caught_in_a_different_unicode_spelling() -> None:
    config = EvaluationConfig(forbidden_phrases=("caf\u00e9",))

    results = evaluate_rules(uuid4(), "Visit the cafe" + chr(0x0301) + " today", config)

    assert [result.score for result in results] == [0.0]


def test_json_schema_explanation_names_the_path_and_omits_schema_and_output() -> None:
    long_text = "x" * 5_000
    result = evaluate_json_schema(
        uuid4(),
        json.dumps({"items": [{"id": 1}, {"id": long_text}]}),
        {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {"properties": {"id": {"type": "integer"}}},
                }
            },
            "x-marker": "SCHEMA-DUMP-MARKER",
        },
    )

    assert result.score == 0
    assert result.explanation.startswith("$.items[1].id: ")
    assert "is not of type 'integer'" in result.explanation
    assert "SCHEMA-DUMP-MARKER" not in result.explanation
    assert len(result.explanation) <= 300
    assert "..." in result.explanation


def test_json_schema_explanation_for_a_root_level_error() -> None:
    result = evaluate_json_schema(uuid4(), "{}", {"type": "object", "required": ["answer"]})

    assert result.explanation == "$: 'answer' is a required property"


def test_json_schema_explanation_for_invalid_json() -> None:
    result = evaluate_json_schema(uuid4(), '{"answer": ', {"type": "object"})

    assert result.score == 0
    assert result.explanation.startswith("Invalid JSON: ")
    assert "line 1, column" in result.explanation


def test_phrase_rules_treat_turkish_dotted_capital_i_as_i() -> None:
    for output, phrase in (
        ("İstanbul güzel", "istanbul"),
        ("istanbul güzel", "İstanbul"),
        ("İSTANBUL GÜZEL", "İstanbul"),
    ):
        required = evaluate_rules(uuid4(), output, EvaluationConfig(required_phrases=(phrase,)))
        assert [r.score for r in required] == [1]
        forbidden = evaluate_rules(uuid4(), output, EvaluationConfig(forbidden_phrases=(phrase,)))
        assert [r.score for r in forbidden] == [0]


def test_phrase_rules_treat_turkish_dotless_i_as_i() -> None:
    for output, phrase in (
        ("ISPARTA gülü", "\u0131sparta"),
        ("\u0131sparta gülü", "ISPARTA"),
    ):
        required = evaluate_rules(uuid4(), output, EvaluationConfig(required_phrases=(phrase,)))
        assert [r.score for r in required] == [1]
        forbidden = evaluate_rules(uuid4(), output, EvaluationConfig(forbidden_phrases=(phrase,)))
        assert [r.score for r in forbidden] == [0]


@pytest.mark.parametrize(
    "schema",
    [
        {"$ref": "#/definitions/missing"},
        {"$ref": "https://example.invalid/schema.json"},
    ],
)
def test_json_schema_with_unresolvable_reference_fails_instead_of_raising(
    schema: dict[str, object],
) -> None:
    result = evaluate_json_schema(uuid4(), "{}", schema)

    assert result.score == 0
    assert result.evaluator_type == "json_schema"
    assert result.explanation.startswith("Schema reference could not be resolved: ")


def test_json_schema_resolves_local_references() -> None:
    schema = {
        "type": "object",
        "properties": {"id": {"$ref": "#/$defs/id"}},
        "$defs": {"id": {"type": "integer"}},
    }

    assert evaluate_json_schema(uuid4(), '{"id": 1}', schema).score == 1
    assert evaluate_json_schema(uuid4(), '{"id": "x"}', schema).score == 0


@pytest.mark.parametrize("output", ["NaN", "Infinity", "-Infinity", '{"score": NaN}'])
def test_json_schema_rejects_non_standard_json_constants(output: str) -> None:
    result = evaluate_json_schema(uuid4(), output, {})

    assert result.score == 0
    assert result.explanation.startswith("Invalid JSON: ")

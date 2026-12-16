from decimal import Decimal

import pytest
from pydantic import ValidationError

from promptbench_studio.domain.schemas import BenchmarkParameters, EvaluationConfig, ModelTarget


def test_benchmark_parameters_are_immutable() -> None:
    parameters = BenchmarkParameters()

    with pytest.raises(ValidationError):
        parameters.temperature = 1  # type: ignore[misc]


def test_model_rejects_negative_price() -> None:
    with pytest.raises(ValidationError):
        ModelTarget(
            provider="test",
            model_key="test/model",
            display_name="Test",
            input_price_per_million=Decimal("-1"),
        )


def test_evaluation_rejects_inverted_word_range() -> None:
    with pytest.raises(ValidationError):
        EvaluationConfig(min_words=10, max_words=5)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("regex_patterns", ("[",)),
        ("json_schema", {"type": "not-a-json-schema-type"}),
    ],
)
def test_evaluation_rejects_invalid_patterns_and_schemas(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        EvaluationConfig.model_validate({field: value})


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("required_phrases", ("Paris", ""), "Phrases must not be blank"),
        ("forbidden_phrases", ("  \t",), "Phrases must not be blank"),
        ("regex_patterns", ("",), "Regular expressions must not be empty"),
    ],
)
def test_evaluation_rejects_blank_rules(field: str, value: tuple[str, ...], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        EvaluationConfig.model_validate({field: value})


def test_evaluation_accepts_a_whitespace_regex() -> None:
    config = EvaluationConfig(regex_patterns=(r"\s",), required_phrases=("a b",))

    assert config.regex_patterns == (r"\s",)


@pytest.mark.parametrize(
    "fields",
    [
        {"judge_model": "synthetic/judge"},
        {"judge_criterion": "Accuracy"},
    ],
)
def test_evaluation_rejects_half_configured_judge(fields: dict[str, str]) -> None:
    with pytest.raises(ValidationError, match="judge_model and judge_criterion"):
        EvaluationConfig.model_validate(fields)


def test_evaluation_accepts_a_complete_or_absent_judge() -> None:
    config = EvaluationConfig(judge_model="synthetic/judge", judge_criterion="Accuracy")

    assert config.judge_model == "synthetic/judge"
    assert EvaluationConfig().judge_model is None

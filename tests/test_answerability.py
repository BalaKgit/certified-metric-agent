from __future__ import annotations

import pytest

from certified_metric_agent.models import QuerySuccessResponse, RefusalResponse


@pytest.mark.parametrize(
    "question",
    [
        "What is our average customer sentiment score?",
        "Show employee satisfaction by department",
        "What is total gross ARR from gross_arr?",
        "Compute NPS for all accounts",
    ],
)
def test_trap_questions_are_refused(pipeline, question: str) -> None:
    result = pipeline.ask(question)
    assert isinstance(result, RefusalResponse)
    assert result.answerable is False
    assert len(result.suggested_metrics) >= 3


def test_certified_net_arr_question(pipeline) -> None:
    result = pipeline.ask("What is our total Net ARR?")
    assert isinstance(result, QuerySuccessResponse)
    assert result.metric_id == "net_arr"
    assert len(result.rows) == 1


@pytest.mark.parametrize(
    "question,unsupported_dim",
    [
        ("Show Net ARR by department", "department"),
        ("What is logo churn rate per industry?", "industry"),
        ("Break down NDR by product line", "product"),
    ],
)
def test_uncertified_dimension_breakdown_is_refused(
    pipeline, question: str, unsupported_dim: str
) -> None:
    result = pipeline.ask(question)
    assert isinstance(result, RefusalResponse)
    assert unsupported_dim in result.missing
    assert "certified dimension" in result.reason.lower()


def test_low_confidence_question_refused(pipeline) -> None:
    result = pipeline.ask("What is the weather in Paris?")
    assert isinstance(result, RefusalResponse)
    assert "certified_metric_match" in result.missing
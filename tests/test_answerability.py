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


@pytest.mark.parametrize("question", ["", "   ", "\n\t"])
def test_blank_questions_are_refused(pipeline, question: str) -> None:
    result = pipeline.ask(question)
    assert isinstance(result, RefusalResponse)
    assert "empty_question" in result.missing


def test_question_whitespace_is_normalized(pipeline) -> None:
    result = pipeline.ask("  What is our total Net ARR?  ")
    assert isinstance(result, QuerySuccessResponse)
    assert result.metric_id == "net_arr"
    assert result.question == "What is our total Net ARR?"


def test_unrelated_question_low_confidence_refusal(pipeline) -> None:
    result = pipeline.ask("What is the weather in Paris tomorrow?")
    assert isinstance(result, RefusalResponse)
    assert "certified_metric_match" in result.missing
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


def test_whitespace_only_question_refused_via_pipeline(pipeline) -> None:
    result = pipeline.ask("   ")
    assert isinstance(result, RefusalResponse)
    assert "empty_question" in result.missing
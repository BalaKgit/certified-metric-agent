"""Unit tests for AnswerabilityGuard (no DuckDB execution)."""

from __future__ import annotations

import pytest

from certified_metric_agent.answerability import AnswerabilityGuard
from certified_metric_agent.ontology_compiler import OntologyCompiler


@pytest.fixture
def guard(project_root) -> AnswerabilityGuard:
    compiler = OntologyCompiler(project_root / "ontology" / "certified_metrics.yaml")
    compiler.load()
    return AnswerabilityGuard(compiler)


@pytest.mark.parametrize("question", ["", "   ", "\t\n"])
def test_empty_or_whitespace_questions_are_refused(
    guard: AnswerabilityGuard, question: str
) -> None:
    metric, dimensions, refusal = guard.evaluate(question)
    assert metric is None
    assert dimensions == []
    assert refusal is not None
    assert "empty_question" in refusal.missing
    assert refusal.suggested_metrics


def test_low_confidence_question_refused(guard: AnswerabilityGuard) -> None:
    metric, dimensions, refusal = guard.evaluate("What is the weather in Boston?")
    assert metric is None
    assert dimensions == []
    assert refusal is not None
    assert "certified_metric_match" in refusal.missing


def test_net_arr_by_region_detects_dimension(guard: AnswerabilityGuard) -> None:
    metric, dimensions, refusal = guard.evaluate("Show Net ARR by region")
    assert refusal is None
    assert metric is not None
    assert metric.id == "net_arr"
    assert "region" in dimensions


def test_churn_question_maps_to_logo_churn_metric(guard: AnswerabilityGuard) -> None:
    metric, _dimensions, refusal = guard.evaluate("What is our customer churn rate?")
    assert refusal is None
    assert metric is not None
    assert metric.id == "logo_churn_rate"
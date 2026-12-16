from __future__ import annotations

import pytest

from certified_metric_agent.models import QuerySuccessResponse
from certified_metric_agent.ontology_compiler import OntologyCompiler
from certified_metric_agent.seed_db import seed_database


def test_ontology_validates_against_seed(project_root, messy_db) -> None:
    import duckdb

    conn = duckdb.connect(str(messy_db))
    compiler = OntologyCompiler(project_root / "ontology" / "certified_metrics.yaml")
    compiler.load()
    compiler.validate_against_duckdb(conn)
    conn.close()


def test_offline_in_memory_execution() -> None:
    conn = seed_database(in_memory=True)
    compiler = OntologyCompiler()
    compiler.load()
    compiler.validate_against_duckdb(conn)
    conn.close()


@pytest.mark.parametrize(
    "question,metric_id",
    [
        ("logo churn rate for the portfolio", "logo_churn_rate"),
        ("What is NDR?", "net_dollar_retention"),
        ("How many active customers?", "active_logo_count"),
        ("Net ARR by segment", "net_arr"),
    ],
)
def test_end_to_end_metrics(pipeline, question: str, metric_id: str) -> None:
    result = pipeline.ask(question)
    assert isinstance(result, QuerySuccessResponse)
    assert result.metric_id == metric_id
    assert result.lineage.generated_sql.strip().endswith(";")
    assert len(result.columns) >= 1
"""Deterministic query pipeline: guard → SQL → execute → lineage."""

from __future__ import annotations

from pathlib import Path

import duckdb

from certified_metric_agent.answerability import AnswerabilityGuard
from certified_metric_agent.models import PipelineResponse, QuerySuccessResponse
from certified_metric_agent.ontology_compiler import OntologyCompiler
from certified_metric_agent.seed_db import default_db_path, seed_database
from certified_metric_agent.sql_generator import (
    CertifiedSQLGenerator,
    generate_naive_sql_hint,
)


class MetricAgentPipeline:
    """Orchestrates answerability, certified SQL, DuckDB execution, and lineage."""

    def __init__(
        self,
        db_path: Path | None = None,
        ontology_path: Path | None = None,
        *,
        auto_seed: bool = True,
    ) -> None:
        self.db_path = db_path or default_db_path()
        self.compiler = OntologyCompiler(ontology_path)
        self.compiler.load()
        self.guard = AnswerabilityGuard(self.compiler)
        self.sql_gen = CertifiedSQLGenerator(self.compiler)
        self._conn: duckdb.DuckDBPyConnection | None = None
        self._auto_seed = auto_seed

    def connect(self) -> duckdb.DuckDBPyConnection:
        if self._conn is not None:
            return self._conn
        if self._auto_seed and not self.db_path.exists():
            seed_database(self.db_path)
        self._conn = duckdb.connect(str(self.db_path))
        self.compiler.validate_against_duckdb(self._conn)
        return self._conn

    def validate_ontology(self) -> None:
        conn = self.connect()
        self.compiler.validate_against_duckdb(conn)

    def ask(self, question: str, *, use_llm: bool = False) -> PipelineResponse:
        question = question.strip()
        metric, dimensions, refusal = self.guard.evaluate(question)
        if refusal is not None:
            return refusal

        assert metric is not None
        lineage = self.sql_gen.generate(question, metric, dimensions, use_llm=use_llm)
        conn = self.connect()
        cursor = conn.execute(lineage.generated_sql)
        rows = [list(r) for r in cursor.fetchall()]
        columns = [col[0] for col in cursor.description] if cursor.description else []

        return QuerySuccessResponse(
            question=question,
            metric_id=metric.id,
            metric_display_name=metric.display_name,
            sql=lineage.generated_sql,
            columns=columns,
            rows=rows,
            lineage=lineage,
            naive_sql_hint=generate_naive_sql_hint(metric),
        )

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


def run_ask(question: str, db_path: Path | None = None) -> PipelineResponse:
    pipeline = MetricAgentPipeline(db_path=db_path)
    try:
        return pipeline.ask(question)
    finally:
        pipeline.close()
"""Parse certified_metrics.yaml and validate alignment with DuckDB schema."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import yaml

from certified_metric_agent.models import (
    CertifiedMetric,
    ColumnSpec,
    GlobalFilter,
    JoinPath,
    OntologyDocument,
    TableSpec,
)


class OntologyValidationError(Exception):
    """Raised when ontology YAML is invalid or misaligned with the database."""


def default_ontology_path() -> Path:
    return Path(__file__).resolve().parents[2] / "ontology" / "certified_metrics.yaml"


class OntologyCompiler:
    """Loads ontology YAML and validates table/column references against DuckDB."""

    def __init__(self, ontology_path: Path | None = None) -> None:
        self.ontology_path = ontology_path or default_ontology_path()
        self.document: OntologyDocument | None = None
        self._filters_by_id: dict[str, GlobalFilter] = {}
        self._joins_by_name: dict[str, JoinPath] = {}
        self._metrics_by_id: dict[str, CertifiedMetric] = {}

    def load(self) -> OntologyDocument:
        if not self.ontology_path.is_file():
            raise OntologyValidationError(f"Ontology not found: {self.ontology_path}")

        raw: dict[str, Any] = yaml.safe_load(self.ontology_path.read_text(encoding="utf-8"))
        tables_parsed: dict[str, TableSpec] = {}
        for name, spec in raw.get("tables", {}).items():
            cols = {
                cname: ColumnSpec(**cval) if isinstance(cval, dict) else ColumnSpec(type=str(cval))
                for cname, cval in spec.get("columns", {}).items()
            }
            tables_parsed[name] = TableSpec(
                primary_key=spec["primary_key"],
                description=spec.get("description", ""),
                columns=cols,
            )

        metrics = [CertifiedMetric(**m) for m in raw.get("metrics", [])]
        joins = [JoinPath(**j) for j in raw.get("join_paths", [])]
        filters = [GlobalFilter(**f) for f in raw.get("global_filters", [])]

        doc = OntologyDocument(
            version=str(raw.get("version", "1.0")),
            schema_version=int(raw.get("schema_version", 1)),
            global_filters=filters,
            tables=tables_parsed,
            join_paths=joins,
            metrics=metrics,
        )
        self.document = doc
        self._filters_by_id = {f.id: f for f in doc.global_filters}
        self._joins_by_name = {j.name: j for j in doc.join_paths}
        self._metrics_by_id = {m.id: m for m in doc.metrics}
        return doc

    def validate_against_duckdb(self, conn: duckdb.DuckDBPyConnection) -> None:
        doc = self.document or self.load()

        for table_name, table_spec in doc.tables.items():
            try:
                info = conn.execute(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'main' AND table_name = ?
                    """,
                    [table_name],
                ).fetchall()
            except duckdb.Error as exc:
                raise OntologyValidationError(
                    f"Failed to introspect table '{table_name}': {exc}"
                ) from exc

            if not info:
                raise OntologyValidationError(
                    f"Ontology table '{table_name}' not found in DuckDB database"
                )

            db_cols = {row[0].lower() for row in info}
            for col_name in table_spec.columns:
                if col_name.lower() not in db_cols:
                    raise OntologyValidationError(
                        f"Column '{table_name}.{col_name}' in ontology missing from DuckDB"
                    )

        for metric in doc.metrics:
            if metric.base_table not in doc.tables:
                raise OntologyValidationError(
                    f"Metric '{metric.id}' base_table '{metric.base_table}' undefined"
                )
            for join_name in metric.required_joins:
                if join_name not in self._joins_by_name:
                    raise OntologyValidationError(
                        f"Metric '{metric.id}' references unknown join '{join_name}'"
                    )
            for filter_id in metric.required_filters:
                if filter_id not in self._filters_by_id:
                    raise OntologyValidationError(
                        f"Metric '{metric.id}' references unknown filter '{filter_id}'"
                    )

    @property
    def metrics(self) -> list[CertifiedMetric]:
        if not self.document:
            self.load()
        assert self.document is not None
        return self.document.metrics

    def get_metric(self, metric_id: str) -> CertifiedMetric | None:
        if not self.document:
            self.load()
        return self._metrics_by_id.get(metric_id)

    def get_filter(self, filter_id: str) -> GlobalFilter | None:
        if not self.document:
            self.load()
        return self._filters_by_id.get(filter_id)

    def get_join(self, name: str) -> JoinPath | None:
        if not self.document:
            self.load()
        return self._joins_by_name.get(name)

    def certified_metric_catalog(self) -> list[str]:
        return [m.display_name for m in self.metrics]
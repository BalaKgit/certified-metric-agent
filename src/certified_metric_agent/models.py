"""Pydantic models for ontology, pipeline responses, and lineage."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class GlobalFilter(BaseModel):
    id: str
    sql: str
    description: str = ""


class ColumnSpec(BaseModel):
    type: str
    dimension: bool = False
    uncertified: bool = False


class TableSpec(BaseModel):
    primary_key: str
    description: str = ""
    columns: dict[str, ColumnSpec]


class JoinPath(BaseModel):
    name: str
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    join_type: str = "INNER"


class CertifiedMetric(BaseModel):
    id: str
    display_name: str
    description: str = ""
    grain: str
    formula_sql: str
    base_table: str
    required_joins: list[str] = Field(default_factory=list)
    required_filters: list[str] = Field(default_factory=list)
    allowed_dimensions: list[str] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)


class OntologyDocument(BaseModel):
    version: str
    schema_version: int = 1
    global_filters: list[GlobalFilter]
    tables: dict[str, TableSpec]
    join_paths: list[JoinPath]
    metrics: list[CertifiedMetric]


class RefusalResponse(BaseModel):
    """Structured refusal when a question is not answerable from the ontology."""

    answerable: bool = False
    reason: str
    missing: list[str] = Field(default_factory=list)
    suggested_metrics: list[str] = Field(default_factory=list)
    certified_metric_ids: list[str] = Field(default_factory=list)


class MetricLineage(BaseModel):
    metric_id: str
    metric_display_name: str
    certified_formula: str
    filters_applied: list[str]
    filter_sql_fragments: list[str]
    tables_touched: list[str]
    joins_used: list[str]
    dimensions: list[str]
    generated_sql: str
    provider: str = "rule"


class QuerySuccessResponse(BaseModel):
    answerable: bool = True
    question: str
    metric_id: str
    metric_display_name: str
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    lineage: MetricLineage
    naive_sql_hint: str | None = None


PipelineResponse = RefusalResponse | QuerySuccessResponse
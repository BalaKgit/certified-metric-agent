"""Step 2: Certified SQL generation (rule-based + optional LLM providers)."""

from __future__ import annotations

import os
import re

from certified_metric_agent.models import CertifiedMetric, MetricLineage
from certified_metric_agent.ontology_compiler import OntologyCompiler


def _build_from_clause(
    compiler: OntologyCompiler,
    metric: CertifiedMetric,
) -> tuple[str, list[str]]:
    joins_used: list[str] = []
    base = metric.base_table
    # Always anchor on accounts when joins require it for filters.
    tables = {base}
    join_sql_parts: list[str] = []

    alias_map = {"accounts": "accounts", "subscriptions": "subscriptions"}

    for join_name in metric.required_joins:
        jp = compiler.get_join(join_name)
        if not jp:
            continue
        joins_used.append(join_name)
        tables.add(jp.from_table)
        tables.add(jp.to_table)
        join_sql_parts.append(
            f"{jp.join_type} JOIN {jp.to_table} AS {alias_map[jp.to_table]} "
            f"ON {jp.from_table}.{jp.from_column} = {jp.to_table}.{jp.to_column}"
        )

    join_accounts_subs = (
        "accounts.account_id = subscriptions.account_id"
    )
    if base == "subscriptions" and "accounts" in tables:
        from_clause = f"subscriptions\nINNER JOIN accounts ON {join_accounts_subs}"
    elif base == "accounts" and "subscriptions" in tables:
        from_clause = f"accounts\nINNER JOIN subscriptions ON {join_accounts_subs}"
    else:
        from_clause = base
        for part in join_sql_parts:
            from_clause += f"\n{part}"

    return from_clause, joins_used


def generate_certified_sql(
    compiler: OntologyCompiler,
    metric: CertifiedMetric,
    dimensions: list[str],
) -> MetricLineage:
    """Deterministic SQL from ontology formulas — no LLM required."""
    from_clause, joins_used = _build_from_clause(compiler, metric)

    filter_fragments: list[str] = []
    filter_ids: list[str] = []
    for fid in metric.required_filters:
        gf = compiler.get_filter(fid)
        if gf:
            filter_fragments.append(gf.sql)
            filter_ids.append(gf.description or fid)

    where_sql = " AND ".join(f"({f})" for f in filter_fragments) if filter_fragments else "TRUE"

    select_dims: list[str] = []
    group_by: list[str] = []
    for dim in dimensions:
        if dim not in metric.allowed_dimensions:
            continue
        col = f"accounts.{dim}"
        select_dims.append(f"{col} AS {dim}")
        group_by.append(col)

    select_metric = f"{metric.formula_sql} AS \"{metric.display_name}\""
    select_list = ", ".join([*select_dims, select_metric]) if select_dims else select_metric

    sql = f"""SELECT
  {select_list}
FROM {from_clause}
WHERE {where_sql}"""

    if group_by:
        sql += f"\nGROUP BY {', '.join(group_by)}"
    sql += ";"

    tables_touched = sorted({metric.base_table, "accounts", "subscriptions"})

    return MetricLineage(
        metric_id=metric.id,
        metric_display_name=metric.display_name,
        certified_formula=metric.formula_sql.strip(),
        filters_applied=filter_ids,
        filter_sql_fragments=filter_fragments,
        tables_touched=tables_touched,
        joins_used=joins_used,
        dimensions=dimensions,
        generated_sql=sql,
        provider="rule",
    )


def generate_naive_sql_hint(metric: CertifiedMetric) -> str:
    """Illustrates what a naive Text-to-SQL model might emit (wrong columns, no filters)."""
    if metric.id == "net_arr":
        return (
            "SELECT SUM(gross_arr) AS arr FROM subscriptions;  -- WRONG: ignores test accounts, "
            "uses gross_arr"
        )
    if metric.id == "logo_churn_rate":
        return (
            "SELECT AVG(CASE WHEN trial_churn_flag OR paid_churn_flag THEN 1.0 ELSE 0.0 END) "
            "FROM subscriptions;  -- WRONG: includes trials, no test filter"
        )
    if metric.id == "net_dollar_retention":
        return "SELECT SUM(raw_bookings) / SUM(gross_arr) FROM subscriptions;  -- WRONG columns"
    return "SELECT * FROM subscriptions LIMIT 100;  -- unconstrained"


class CertifiedSQLGenerator:
    """Public facade; uses rule mode unless LLM env is set and use_llm=True."""

    def __init__(self, compiler: OntologyCompiler) -> None:
        self.compiler = compiler

    def generate(
        self,
        question: str,
        metric: CertifiedMetric,
        dimensions: list[str],
        *,
        use_llm: bool = False,
    ) -> MetricLineage:
        _ = question
        provider = os.environ.get("METRIC_AGENT_LLM_PROVIDER", "rule").lower()
        if use_llm and provider in ("openai", "anthropic", "ollama"):
            # Placeholder: production deployments can plug SDK calls here.
            # Offline default always uses certified rule SQL.
            lineage = generate_certified_sql(self.compiler, metric, dimensions)
            lineage.provider = f"{provider}+rule_fallback"
            return lineage
        return generate_certified_sql(self.compiler, metric, dimensions)


def enforce_filters_in_sql(sql: str, required_fragments: list[str]) -> bool:
    """Test helper: verify required filter SQL appears in generated query."""
    sql_norm = re.sub(r"\s+", " ", sql.lower())
    return all(re.sub(r"\s+", " ", frag.lower()) in sql_norm for frag in required_fragments)
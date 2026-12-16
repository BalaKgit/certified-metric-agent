from __future__ import annotations

from certified_metric_agent.models import QuerySuccessResponse
from certified_metric_agent.sql_generator import enforce_filters_in_sql


def test_test_account_filter_always_in_sql(pipeline) -> None:
    result = pipeline.ask("What is our total Net ARR?")
    assert isinstance(result, QuerySuccessResponse)
    sql = result.sql.lower()
    assert "is_test_account" in sql
    assert "false" in sql
    assert enforce_filters_in_sql(
        result.sql,
        ["accounts.is_test_account = FALSE"],
    )


def test_net_arr_excludes_test_account_inflation(pipeline) -> None:
    """Seeded test accounts carry ~1.3M ARR that must not appear in Net ARR."""
    result = pipeline.ask("What is our total Net ARR?")
    assert isinstance(result, QuerySuccessResponse)
    value = float(result.rows[0][-1])
    # Paying non-test subs sum net_recognized_arr for active/past_due only.
    assert value < 500_000
    assert value > 350_000
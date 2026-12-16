"""Typer + Rich CLI for certified metric queries."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from certified_metric_agent.models import QuerySuccessResponse, RefusalResponse
from certified_metric_agent.pipeline import MetricAgentPipeline
from certified_metric_agent.seed_db import main as seed_main

app = typer.Typer(
    name="metric-agent",
    help="Certified ontology-grounded metric agent (zero API key offline mode).",
    no_args_is_help=True,
)
console = Console()


@app.command()
def ask(
    question: Annotated[str, typer.Argument(help="Natural-language business question.")],
    db: Annotated[Path | None, typer.Option("--db", help="Path to DuckDB file.")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON response.")] = False,
) -> None:
    """Run the full pipeline: answerability guard → certified SQL → results."""
    pipeline = MetricAgentPipeline(db_path=db)
    try:
        result = pipeline.ask(question)
    finally:
        pipeline.close()

    if json_out:
        console.print(json.dumps(result.model_dump(), indent=2, default=str))
        raise typer.Exit(0)

    if isinstance(result, RefusalResponse):
        console.print(Panel(result.reason, title="[red]Not answerable[/red]", border_style="red"))
        if result.suggested_metrics:
            console.print("\n[bold]Certified metrics you can ask about:[/bold]")
            for name in result.suggested_metrics:
                console.print(f"  • {name}")
        raise typer.Exit(1)

    assert isinstance(result, QuerySuccessResponse)
    console.print(
        Panel(
            f"[green]Metric:[/green] {result.metric_display_name}\n"
            f"[green]Rows:[/green] {len(result.rows)}",
            title="Certified answer",
            border_style="green",
        )
    )
    table = Table(show_header=True, header_style="bold")
    for col in result.columns:
        table.add_column(col)
    for row in result.rows:
        table.add_row(*[str(c) for c in row])
    console.print(table)

    console.print("\n[bold]Certified SQL[/bold]")
    console.print(Syntax(result.sql, "sql", theme="monokai", line_numbers=True))

    if result.naive_sql_hint:
        console.print("\n[bold yellow]Naive Text-to-SQL (trap)[/bold yellow]")
        console.print(Syntax(result.naive_sql_hint, "sql", theme="monokai"))


@app.command("validate-ontology")
def validate_ontology(
    db: Annotated[Path | None, typer.Option("--db", help="Path to DuckDB file.")] = None,
) -> None:
    """Validate certified_metrics.yaml against the DuckDB schema."""
    pipeline = MetricAgentPipeline(db_path=db)
    try:
        pipeline.validate_ontology()
    finally:
        pipeline.close()
    console.print("[green]Ontology validated successfully against DuckDB.[/green]")


@app.command()
def seed(
    db: Annotated[Path | None, typer.Option("--db", help="Output DuckDB path.")] = None,
) -> None:
    """Generate the messy SaaS DuckDB seed database."""
    if db is None:
        seed_main()
    else:
        from certified_metric_agent.seed_db import seed_database

        seed_database(db)
        console.print(f"[green]Seeded database at {db}[/green]")


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Bind host.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Bind port.")] = 8765,
    reload: Annotated[bool, typer.Option(help="Auto-reload (dev).")] = False,
) -> None:
    """Start the FastAPI demo UI."""
    import uvicorn

    uvicorn.run(
        "certified_metric_agent.web.app:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    app()
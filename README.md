# certified-metric-agent

Production-grade, open-source reference implementation inspired by **NVIDIA Auto Ontology** and semantic-layer architecture. It prevents LLM Text-to-SQL hallucinations by grounding every answer in a **certified YAML business ontology** with explicit **answerability checks** before SQL is generated.

## Architecture

```mermaid
flowchart LR
    Q[Question] --> AG[Answerability Guard]
    AG -->|refusal| R[Structured refusal + suggestions]
    AG -->|certified| Y[YAML Ontology Compiler]
    Y --> SQL[DuckDB SQL]
    SQL --> ML[MetricLineage]
    YAML[(certified_metrics.yaml)] -.-> Y
    DB[(Messy SaaS DuckDB)] -.-> SQL
    ML --> OUT[CLI / FastAPI UI]
```

![metric-agent CLI workflow](assets/demo.gif)

![Certified metric answer with SQL lineage](assets/cli-lineage.svg)

## Naive Text-to-SQL vs. Certified Ontology Agent

| Dimension | Naive Text-to-SQL | Certified Metric Agent |
| --- | --- | --- |
| Metric definitions | Guesses column names (`gross_arr`, `raw_bookings`) | Only ontology-defined formulas (`net_recognized_arr`) |
| Test / QA data | Often included | Global filters enforced (`is_test_account = FALSE`) |
| Unknown concepts | Hallucinates tables/columns | Structured `RefusalResponse` + certified suggestions |
| Joins & grain | Inconsistent | YAML join paths and grain rules |
| Breakdowns | Invents dimensions | Refuses uncertified `by` / `per` dimensions |
| Auditability | Opaque prompt output | Full `MetricLineage` (SQL, filters, tables) |
| Offline use | Requires LLM API | **Zero API key** rule-based mode included |

## Quickstart (zero API keys)

```bash
git clone https://github.com/your-org/certified-metric-agent.git
cd certified-metric-agent
uv sync --group dev
uv run metric-agent seed
uv run metric-agent validate-ontology
uv run metric-agent ask "What is our total Net ARR?"
uv run metric-agent serve
# Open http://127.0.0.1:8765
```

### CLI examples (screenshot-ready)

```bash
# Certified success path
uv run metric-agent ask "Show Net ARR by segment"

# Trap: uncertified sentiment score — refused cleanly
uv run metric-agent ask "What is our average customer sentiment score?"

# JSON for automation
uv run metric-agent ask "What is logo churn rate?" --json
```

### Optional LLM providers

Set `METRIC_AGENT_LLM_PROVIDER` to `openai`, `anthropic`, or `ollama` and provide the corresponding API keys. The reference implementation still emits **certified rule SQL** (LLM hooks are reserved for future prompt augmentation); offline clones work without keys.

## Repository layout

| Path | Purpose |
| --- | --- |
| `ontology/certified_metrics.yaml` | Certified metrics, filters, joins, dimensions |
| `src/certified_metric_agent/seed_db.py` | Intentionally messy DuckDB SaaS seed |
| `src/certified_metric_agent/pipeline.py` | Guard → SQL → execute → lineage |
| `src/certified_metric_agent/web/` | Demo UI + API |
| `tests/` | Refusal, filter enforcement, E2E DuckDB tests |

## Development

```bash
uv run ruff check .
uv run pytest -q
```

## License

Apache-2.0
"""FastAPI application and preset questions for the interactive demo."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from certified_metric_agent.models import PipelineResponse, RefusalResponse
from certified_metric_agent.pipeline import MetricAgentPipeline

app = FastAPI(
    title="Certified Metric Agent",
    description="Ontology-grounded Text-to-SQL with answerability guard",
    version="0.1.0",
)

PRESET_QUESTIONS = [
    {"label": "Net ARR (certified)", "question": "What is our total Net ARR?", "trap": False},
    {
        "label": "Net ARR by segment",
        "question": "Show Net ARR by segment",
        "trap": False,
    },
    {
        "label": "Logo churn rate",
        "question": "What is our logo churn rate?",
        "trap": False,
    },
    {
        "label": "Net dollar retention",
        "question": "What is NDR net dollar retention?",
        "trap": False,
    },
    {
        "label": "Active logos",
        "question": "How many active customers do we have?",
        "trap": False,
    },
    {
        "label": "Trap: customer sentiment",
        "question": "What is our average customer sentiment score this quarter?",
        "trap": True,
    },
    {
        "label": "Trap: gross ARR (uncertified)",
        "question": "What is total gross ARR from gross_arr column?",
        "trap": True,
    },
    {
        "label": "Trap: employee satisfaction",
        "question": "Show employee satisfaction by region",
        "trap": True,
    },
]


class AskRequest(BaseModel):
    question: str


@lru_cache(maxsize=1)
def _pipeline() -> MetricAgentPipeline:
    return MetricAgentPipeline()


@app.on_event("shutdown")
def _shutdown() -> None:
    _pipeline().close()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/presets")
def presets() -> list[dict[str, object]]:
    return PRESET_QUESTIONS


@app.get("/api/ontology")
def ontology_yaml() -> dict[str, str]:
    path = Path(__file__).resolve().parents[3] / "ontology" / "certified_metrics.yaml"
    return {"path": str(path), "content": path.read_text(encoding="utf-8")}


@app.post("/api/ask")
def ask_api(body: AskRequest) -> PipelineResponse:
    result = _pipeline().ask(body.question)
    if isinstance(result, RefusalResponse) and "empty_question" in result.missing:
        raise HTTPException(status_code=400, detail=result.reason)
    return result


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = Path(__file__).parent / "static" / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))
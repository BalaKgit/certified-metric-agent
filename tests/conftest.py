from __future__ import annotations

from pathlib import Path

import pytest

from certified_metric_agent.pipeline import MetricAgentPipeline
from certified_metric_agent.seed_db import seed_database


@pytest.fixture
def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def messy_db(tmp_path: Path) -> Path:
    db = tmp_path / "test.duckdb"
    seed_database(db)
    return db


@pytest.fixture
def pipeline(messy_db: Path, project_root: Path) -> MetricAgentPipeline:
    ontology = project_root / "ontology" / "certified_metrics.yaml"
    agent = MetricAgentPipeline(db_path=messy_db, ontology_path=ontology, auto_seed=False)
    yield agent
    agent.close()
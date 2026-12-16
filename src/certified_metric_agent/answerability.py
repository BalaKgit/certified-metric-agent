"""Step 1: Answerability guard — refuse uncertified metric requests."""

from __future__ import annotations

import re

from certified_metric_agent.models import CertifiedMetric, RefusalResponse
from certified_metric_agent.ontology_compiler import OntologyCompiler

# Phrases that indicate out-of-ontology concepts (trap questions).
_UNCERTIFIED_PATTERNS = [
    re.compile(r"customer\s+sentiment", re.I),
    re.compile(r"employee\s+satisfaction", re.I),
    re.compile(r"nps\b", re.I),
    re.compile(r"net\s+promoter", re.I),
    re.compile(r"twitter\s+mentions", re.I),
    re.compile(r"support\s+ticket\s+sentiment", re.I),
    re.compile(r"happiness\s+score", re.I),
    re.compile(r"gross_arr\b", re.I),
    re.compile(r"raw_bookings", re.I),
    re.compile(r"\bgross\s+arr\b", re.I),
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def _score_metric(question: str, metric: CertifiedMetric) -> float:
    q = _normalize(question)
    score = 0.0
    tokens = set(re.findall(r"[a-z0-9]+", q))

    for syn in metric.synonyms + [metric.display_name.lower(), metric.id.replace("_", " ")]:
        syn_norm = _normalize(syn)
        if syn_norm in q:
            score += 10.0
        syn_tokens = set(re.findall(r"[a-z0-9]+", syn_norm))
        overlap = len(tokens & syn_tokens)
        score += overlap * 1.5

    if (
        metric.id == "net_arr"
        and re.search(r"\barr\b", q)
        and "churn" not in q
        and "retention" not in q
    ):
        score += 3.0
    if metric.id == "logo_churn_rate" and "churn" in tokens:
        score += 4.0
    if metric.id == "net_dollar_retention" and ("retention" in tokens or "ndr" in tokens):
        score += 4.0
    if (
        metric.id == "active_logo_count"
        and ("active" in tokens or "logo" in tokens)
        and "churn" not in q
    ):
        score += 2.0

    return score


_BREAKDOWN_DIMENSION_RE = re.compile(
    r"\b(?:by|per|grouped\s+by|breakdown\s+by|break\s+down\s+by)\s+([a-z][a-z0-9_]*)\b",
    re.I,
)


def _requested_breakdown_dimensions(question: str) -> list[str]:
    """Dimensions explicitly named in by/per/grouped-by phrasing."""
    q = _normalize(question)
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _BREAKDOWN_DIMENSION_RE.finditer(q):
        dim = match.group(1).lower().replace("-", "_")
        if dim not in seen:
            seen.add(dim)
            ordered.append(dim)
    return ordered


def _detect_dimensions(question: str, metric: CertifiedMetric) -> list[str]:
    q = _normalize(question)
    found: list[str] = []
    for dim in metric.allowed_dimensions:
        if dim.replace("_", " ") in q or dim in q:
            found.append(dim)
    if ("by segment" in q or "per segment" in q) and (
        "segment" not in found and "segment" in metric.allowed_dimensions
    ):
        found.append("segment")
    if ("by region" in q or "per region" in q) and (
        "region" not in found and "region" in metric.allowed_dimensions
    ):
        found.append("region")
    return found


class AnswerabilityGuard:
    """Evaluates NL questions against the certified metric catalog."""

    def __init__(self, compiler: OntologyCompiler) -> None:
        self.compiler = compiler

    def evaluate(
        self, question: str
    ) -> tuple[CertifiedMetric | None, list[str], RefusalResponse | None]:
        doc = self.compiler.document or self.compiler.load()
        catalog = [m.display_name for m in doc.metrics]
        catalog_ids = [m.id for m in doc.metrics]

        for pattern in _UNCERTIFIED_PATTERNS:
            if pattern.search(question):
                return (
                    None,
                    [],
                    RefusalResponse(
                        reason=(
                            "The question references metrics or columns that are not in the "
                            "certified ontology. Uncertified fields (e.g. gross_arr, raw_bookings) "
                            "and subjective scores cannot be queried."
                        ),
                        missing=[pattern.pattern],
                        suggested_metrics=catalog,
                        certified_metric_ids=catalog_ids,
                    ),
                )

        scores = [(m, _score_metric(question, m)) for m in doc.metrics]
        scores.sort(key=lambda x: x[1], reverse=True)
        best_metric, best_score = scores[0]

        if best_score < 4.0:
            return (
                None,
                [],
                RefusalResponse(
                    reason=(
                        "No certified metric matched this question with sufficient confidence. "
                        "Only ontology-defined metrics can be answered."
                    ),
                    missing=["certified_metric_match"],
                    suggested_metrics=catalog,
                    certified_metric_ids=catalog_ids,
                ),
            )

        requested_dims = _requested_breakdown_dimensions(question)
        unsupported = [d for d in requested_dims if d not in best_metric.allowed_dimensions]
        if unsupported:
            allowed = best_metric.allowed_dimensions
            allowed_label = ", ".join(allowed) if allowed else "(none for this metric)"
            return (
                None,
                [],
                RefusalResponse(
                    reason=(
                        f"The question asks for a breakdown by {', '.join(unsupported)}, which is "
                        f"not a certified dimension for '{best_metric.display_name}'. "
                        f"Certified dimensions: {allowed_label}."
                    ),
                    missing=unsupported,
                    suggested_metrics=catalog,
                    certified_metric_ids=catalog_ids,
                ),
            )

        dimensions = _detect_dimensions(question, best_metric)
        return best_metric, dimensions, None
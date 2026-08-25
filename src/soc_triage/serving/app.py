"""FastAPI triage service. Endpoints: /health, /triage."""

from __future__ import annotations

from fastapi import FastAPI

from soc_triage.agent.graph import build_graph
from soc_triage.schemas import Alert, TriageDecision
from soc_triage.utils.logger import get_logger
from soc_triage.utils.tracing import Trace

logger = get_logger("webapp")
app = FastAPI(title="Agentic SOC Triage API", version="0.1.0")
_GRAPH = build_graph()


@app.get("/health")
def health() -> dict:
    """Liveness probe (used by the Docker HEALTHCHECK and k8s)."""
    return {"status": "ok"}


@app.post("/triage", response_model=TriageDecision)
def triage(alert: Alert) -> TriageDecision:
    """Run an alert through the agentic triage pipeline."""
    trace = Trace()
    logger.info("trace=%s triage alert=%s", trace.trace_id, alert.alert_id)
    with trace.stage("graph"):
        result = _GRAPH.invoke({"alert": alert, "iterations": 0})
    decision: TriageDecision = result["decision"]
    decision.trace_id = trace.trace_id
    return decision

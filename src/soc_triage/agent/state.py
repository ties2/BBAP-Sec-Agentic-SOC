"""Agent state for the LangGraph triage loop."""

from __future__ import annotations

from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages

from soc_triage.schemas import Alert, TriageDecision


class TriageState(TypedDict, total=False):
    alert: Alert
    messages: Annotated[list, add_messages]
    injection_flagged: bool
    enrichment: dict
    decision: TriageDecision
    iterations: int

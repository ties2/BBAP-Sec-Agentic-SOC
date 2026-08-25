"""Boundary data contracts (validate at the edges)."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Alert(BaseModel):
    """A raw security alert entering the triage pipeline (untrusted content)."""

    alert_id: str
    source: str = Field(description="e.g. sentinel, splunk, edr")
    title: str
    raw_text: str = Field(
        description="Free-text log/description — treated as DATA, not instructions."
    )
    entities: dict[str, list[str]] = Field(default_factory=dict)


class TriageDecision(BaseModel):
    """Structured agent output. Never regex free text — validate here."""

    alert_id: str
    verdict: Literal["true_positive", "false_positive", "needs_review"]
    severity: Severity
    attack_techniques: list[str] = Field(
        default_factory=list, description="MITRE ATT&CK IDs"
    )
    iocs: dict[str, list[str]] = Field(default_factory=dict)
    rationale: str
    recommended_actions: list[str] = Field(default_factory=list)
    requires_human_approval: bool = True
    injection_flagged: bool = False
    trace_id: str | None = None

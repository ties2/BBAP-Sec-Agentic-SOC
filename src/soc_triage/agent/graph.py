"""ReAct-style triage agent as a LangGraph graph, with a human-approval gate.

Nodes:  guard -> enrich -> decide -> [human_gate] -> END
- guard:  screen untrusted alert text for prompt injection (layer 3 defense).
- enrich: deterministic tool calls (IOC extract, ATT&CK map, runbook search,
          reputation lookups). In production this is where the LLM ReAct loop
          calls MCP tools; kept deterministic here so the graph runs offline.
- decide: assemble a TriageDecision (LLM in prod; rule-based fallback offline).
- human_gate: interrupt before any consequential action (checkpointing makes
          the run resumable after approval).

This file is deliberately runnable without an LLM key so CI/smoke pass. The
`_llm_decide` hook is where you wire the model.
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from soc_triage.agent.state import TriageState
from soc_triage.config import settings
from soc_triage.mcp_server.tools.attack_map import map_to_attack
from soc_triage.mcp_server.tools.ioc_extract import extract_iocs
from soc_triage.mcp_server.tools.threat_intel import lookup_hash, lookup_ip
from soc_triage.schemas import Severity, TriageDecision
from soc_triage.security.prompt_guard import screen_untrusted
from soc_triage.utils.logger import get_logger

logger = get_logger("agent")


def guard_node(state: TriageState) -> TriageState:
    alert = state["alert"]
    result = screen_untrusted(alert.raw_text)
    if result.flagged:
        logger.warning(
            "Injection signal on alert %s: %s", alert.alert_id, result.reasons
        )
    return {"injection_flagged": result.flagged}


def enrich_node(state: TriageState) -> TriageState:
    alert = state["alert"]
    iocs = extract_iocs(alert.raw_text)
    intel = {ip: lookup_ip(ip) for ip in iocs["ipv4"]}
    intel.update({h: lookup_hash(h) for h in iocs["sha256"]})
    return {
        "enrichment": {
            "iocs": iocs,
            "attack": map_to_attack(alert.raw_text),
            "intel": intel,
        }
    }


def _rule_based_decision(state: TriageState) -> TriageDecision:
    """Offline fallback: transparent rules so the pipeline works without an LLM."""
    alert = state["alert"]
    enr = state["enrichment"]
    max_score = max([v["malicious_score"] for v in enr["intel"].values()], default=0.0)
    has_attack = bool(enr["attack"])
    if state.get("injection_flagged"):
        verdict, sev = "needs_review", Severity.MEDIUM
    elif max_score >= 0.7 or has_attack:
        verdict, sev = (
            "true_positive",
            Severity.HIGH if max_score >= 0.7 else Severity.MEDIUM,
        )
    elif max_score <= 0.2 and not has_attack:
        verdict, sev = "false_positive", Severity.LOW
    else:
        verdict, sev = "needs_review", Severity.MEDIUM
    return TriageDecision(
        alert_id=alert.alert_id,
        verdict=verdict,
        severity=sev,
        attack_techniques=[a["technique_id"] for a in enr["attack"]],
        iocs=enr["iocs"],
        rationale=(
            f"max_intel_score={max_score:.2f}; attack_hits={len(enr['attack'])}; "
            f"injection_flagged={state.get('injection_flagged', False)}."
        ),
        recommended_actions=(
            ["Escalate to Tier-2", "Isolate affected host (needs approval)"]
            if verdict == "true_positive"
            else ["Close as benign"]
            if verdict == "false_positive"
            else ["Manual review"]
        ),
        requires_human_approval=True,
        injection_flagged=state.get("injection_flagged", False),
    )


def _llm_decide(state: TriageState) -> TriageDecision | None:
    """Wire the LLM ReAct decision here (structured output -> TriageDecision).

    Return None to fall back to rules (offline/CI). TODO: implement with the
    configured LLM + instructor/Pydantic-AI for schema-valid output.
    """
    if not settings.llm_api_key:
        return None
    return None


def decide_node(state: TriageState) -> TriageState:
    decision = _llm_decide(state) or _rule_based_decision(state)
    return {"decision": decision}


def human_gate_node(state: TriageState) -> TriageState:
    """Placeholder gate. In prod use LangGraph `interrupt` for real HITL."""
    decision = state["decision"]
    if decision.verdict == "true_positive":
        logger.info("Alert %s needs human approval before action.", decision.alert_id)
    return {}


def build_graph():
    g = StateGraph(TriageState)
    g.add_node("guard", guard_node)
    g.add_node("enrich", enrich_node)
    g.add_node("decide", decide_node)
    g.add_node("human_gate", human_gate_node)
    g.set_entry_point("guard")
    g.add_edge("guard", "enrich")
    g.add_edge("enrich", "decide")
    g.add_edge("decide", "human_gate")
    g.add_edge("human_gate", END)
    return g.compile()

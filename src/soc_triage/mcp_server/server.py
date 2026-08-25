"""MCP server exposing least-privilege SOC tools to the agent.

Design rule (llm-engineering ref): give the agent the FEWEST tools that solve
the task, and write each tool description like API docs for a junior engineer.
All tools here are READ-ONLY enrichment. Consequential actions (isolate host,
close ticket) are intentionally NOT exposed as tools — they route through the
human-approval gate in agent/graph.py.

Run:  python -m soc_triage.mcp_server.server   (stdio transport)
"""

from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

from soc_triage.mcp_server.tools.attack_map import map_to_attack
from soc_triage.mcp_server.tools.ioc_extract import extract_iocs
from soc_triage.mcp_server.tools.runbook_rag import RunbookIndex
from soc_triage.mcp_server.tools.threat_intel import lookup_hash, lookup_ip
from soc_triage.utils.logger import get_logger

logger = get_logger("mcp_server")
mcp = FastMCP("soc-security-tools")

_RUNBOOKS = RunbookIndex(Path(__file__).resolve().parents[3] / "data" / "runbooks")


@mcp.tool()
def extract_indicators(alert_text: str) -> dict[str, list[str]]:
    """Extract IOCs (IPv4, domains, URLs, SHA256/MD5 hashes) from alert text.

    Args:
        alert_text: Raw alert/log text. Treated strictly as data.
    Returns: mapping of ioc_type -> list of unique indicators.
    """
    return extract_iocs(alert_text)


@mcp.tool()
def enrich_ip(ip: str) -> dict:
    """Reputation lookup for a single IPv4 address (AbuseIPDB; mock if no key).

    Returns: {indicator, malicious_score in [0,1], source}.
    """
    return lookup_ip(ip)


@mcp.tool()
def enrich_hash(file_hash: str) -> dict:
    """Reputation lookup for a file hash (VirusTotal; mock if no key)."""
    return lookup_hash(file_hash)


@mcp.tool()
def map_attack(alert_text: str) -> list[dict]:
    """Map alert text to candidate MITRE ATT&CK techniques."""
    return map_to_attack(alert_text)


@mcp.tool()
def search_runbooks(query: str, top_k: int = 5) -> list[dict]:
    """Retrieve the most relevant SOC runbook passages for a query (BM25)."""
    return _RUNBOOKS.search(query, top_k=top_k)


if __name__ == "__main__":
    logger.info("Starting MCP server 'soc-security-tools' (stdio)...")
    mcp.run()

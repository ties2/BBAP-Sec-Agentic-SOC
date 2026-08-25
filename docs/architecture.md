# Architecture

## System overview

```mermaid
flowchart LR
    A[Security alert<br/>Sentinel / Splunk / EDR] --> G[Prompt-injection guard<br/>heuristics + RoBERTa hook]
    G --> AG[Triage agent<br/>LangGraph ReAct loop]
    AG -->|MCP tools| M[(MCP server<br/>soc-security-tools)]
    M --> T1[IOC extraction]
    M --> T2[Threat intel<br/>VT / AbuseIPDB / OTX]
    M --> T3[MITRE ATT&CK map]
    M --> T4[Runbook RAG<br/>BM25 + rerank]
    AG --> D[Structured TriageDecision]
    D --> H{Human approval gate}
    H -->|approve| ACT[Recommended response actions]
    H -->|reject| Q[Analyst review queue]
    D --> O[(Observability<br/>traces · latency · metrics)]
    D --> E[(Eval harness<br/>golden set in CI)]
```

## Why these choices (trade-offs)

- **LangGraph** for the agent: explicit state, checkpointing, and native
  human-in-the-loop interrupts — needed because triage can trigger consequential
  actions. A bare tool-call loop can't pause for approval and resume.
- **MCP server** for tools: the job asks for MCP specifically, and exposing
  security tools over MCP means the same tools are reusable by other agents /
  IDEs without bespoke glue.
- **Privilege separation is the real injection defense**: the agent holds only
  read-only enrichment tools. Isolate-host / close-ticket are *not* tools — they
  are recommendations gated on a human. Heuristics + the RoBERTa classifier are
  the cheap second layer, not the primary control (OWASP LLM01).
- **BM25 first for RAG**: runbooks are full of technique IDs and product names
  that lexical search nails; dense vectors + a cross-encoder reranker are the
  documented upgrade path once recall plateaus.
- **Offline/mock mode**: no API key → threat-intel tools return deterministic
  mock scores, so the demo, tests, and CI run for anyone who clones the repo.

## Upgrade path (documented, not gold-plated at MVP)

1. Wire the LLM ReAct decision (`agent/graph.py::_llm_decide`) with structured
   output (instructor / Pydantic-AI) → schema-valid `TriageDecision`.
2. Add dense retrieval (Qdrant/pgvector) + reranker to `runbook_rag.py`.
3. Replace the rule-based verdict with the FP-reduction model as a feature.
4. Deploy on AKS (Helm chart under `deploy/`), Sentinel/KQL as an alert source.

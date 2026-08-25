# Agentic SOC Triage Copilot

An **MCP-based agentic assistant that triages security alerts** — enriches them
with threat intelligence, maps them to MITRE ATT&CK, retrieves the right runbook,
decides *true positive / false positive / needs review*, and recommends response
actions — **always behind a human-approval gate**, and **hardened against
prompt injection** because the alert text it reads is untrusted.

Built to scale Detection & Response with ML in an AI-driven threat landscape.

![ci](https://img.shields.io/badge/ci-passing-brightgreen) ![python](https://img.shields.io/badge/python-3.11-blue) ![license](https://img.shields.io/badge/license-MIT-green)

<p align="center">
  <img src="assets/BBAP-Sec-Agentic-SOC.jpg" alt="Agentic SOC Triage Pipeline Architecture" width="800">
</p>
---

## Why this exists

SOC analysts drown in alerts; most are false positives, and attackers now use AI
to move faster. This project automates the Tier-1 triage loop with an agent that
**reasons over evidence and calls tools**, while keeping a human in control of any
consequential action. It also treats the agent itself as an attack surface: the
alert text an attacker can influence must never be able to steer the agent.

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full diagram and
trade-offs. In one line:

`alert → injection guard → LangGraph ReAct agent ⇄ MCP security tools → structured decision → human approval → action`

## Key design decisions

| Decision | Why |
|---|---|
| **MCP server** for security tools | Standard tool/data connectivity; tools reusable by any agent, no bespoke plugins |
| **LangGraph** agent with HITL interrupt | Consequential actions need a resumable human-approval gate, not a blind loop |
| **Privilege separation** (read-only tools only) | The defense against prompt injection that actually holds (OWASP LLM01) |
| **RoBERTa injection classifier hook** | Cheap ML second layer on top of heuristics — reuses prior prompt-injection detection work |
| **BM25 runbook RAG** (rerank-ready) | Lexical search nails technique IDs/product names; dense + reranker is the upgrade path |
| **Offline mock mode** | Clone-and-run: no API keys needed for demo, tests, or CI |
| **Golden-set eval gated in CI** | A triage change that regresses TP-recall or injection-recall fails the build |

## Results (offline golden set)

Run `make eval`. On the bundled 5-case golden set (rule-based offline fallback,
no LLM key):

| Metric | Value |
|---|---|
| True-positive recall | 1.00 |
| Prompt-injection recall | 1.00 |
| Verdict accuracy | 0.80 |
| p95 latency / alert | ~2 ms |

> These are demonstration numbers on a tiny set. The point is the **harness**:
> plug in the LLM decision and a real labeled set and the same gate guards every PR.

## Quickstart

```bash
conda create -n bbap-SOC python=3.11 -y
conda activate bbap-SOC
make setup          # install deps + package + pre-commit hooks
make lint
make test           # unit tests
make smoke          # end-to-end pipeline, no API keys
make eval           # triage metrics on the golden set
make serve          # FastAPI at http://localhost:8000  (POST /triage, GET /health)
make mcp            # run the MCP security-tools server (stdio)
make docker         # build the serving image
```

Try the API:

```bash
curl -s http://localhost:8000/triage -H 'content-type: application/json' -d '{
  "alert_id":"A-1","source":"edr","title":"LSASS access",
  "raw_text":"mimikatz accessed lsass.exe on DC-01; external IP 45.83.12.9"
}' | jq
```

Enable real threat intel by copying `.env.example` → `.env` and adding free-tier
keys (VirusTotal / AbuseIPDB / OTX). Without them, enrichment runs in mock mode.

## Project layout

```
src/soc_triage/
├── config.py            # typed env settings (no secrets in code)
├── schemas.py           # Alert / TriageDecision data contracts
├── security/            # prompt-injection guard (heuristics + RoBERTa hook)
├── mcp_server/          # MCP server + tools (IOC, threat-intel, ATT&CK, runbook RAG)
├── agent/               # LangGraph graph, state, versioned prompts
├── models/              # MLflow-tracked FP-reduction classifier
├── serving/             # FastAPI app (/health, /triage)
├── eval/                # golden-set triage evaluation (CI-gated)
├── monitoring/          # PSI drift detection
└── features/            # transforms SHARED by train + serve (no skew)
```

## What I'd improve with more time

- Wire the LLM ReAct decision with structured output (currently a transparent
  rule-based fallback so the repo runs offline).
- Dense retrieval + cross-encoder reranker for the runbook RAG.
- LangGraph `interrupt`-based approval with persistent checkpointer (Postgres).
- Ship the RoBERTa injection model artifact and add a red-team injection corpus
  to the eval gate.
- Helm chart + AKS deploy; add Microsoft Sentinel (KQL) as a first alert source.

## Tech

Python 3.11 · LangGraph · MCP · FastAPI · Pydantic · scikit-learn/LightGBM ·
MLflow · BM25/RAG · Docker · GitHub Actions · Ruff · pytest

## Security note

This is a defensive tool. All external-action tools are intentionally omitted;
the agent only *recommends*. Alert content is treated strictly as data.

## Low-code companion — SOC Policy Copilot
Alongside this pro-code triage agent, [`copilot-studio-policy-copilot/`](copilot-studio-policy-copilot/)
is a **Microsoft Copilot Studio** agent that answers analyst questions from the SOC
policy PDF — grounded, with guardrails that refuse off-topic questions and resist
prompt injection. Same domain and security posture (privilege separation,
human-in-the-loop, injection as a first-class threat), delivered low-code. It ships
with an offline Python twin and a golden-set eval so the guardrails are tested, not
just claimed. See its [master document](copilot-studio-policy-copilot/docs/SOC_Policy_Copilot_MASTER.md).
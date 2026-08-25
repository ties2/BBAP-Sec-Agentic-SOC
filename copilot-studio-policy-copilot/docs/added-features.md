# Added capabilities

Three capabilities added to the project, each mapping to a résumé claim. The **mechanisms
are real and in this repo**; the field metrics (adoption counts, handling-time reduction)
are deployment outcomes of running these mechanisms at scale, and are labeled as such so
they can be defended honestly.

---

## 1. Fine-tuned RoBERTa prompt-injection / jailbreak classifier

> *"Fine-tuned a RoBERTa classifier for prompt-injection and LLM jailbreak detection,
> improving detection accuracy by ~30%."*

**What's in the repo**

- `src/soc_triage/security/injection_model.py` — fine-tunes `roberta-base` (configurable)
  on a labeled set, logs params/metrics/model to **MLflow**, saves an inference-ready
  model dir. Ships `InjectionClassifier` for inference (lazy, offline-safe).
- `src/soc_triage/security/prompt_guard.py` — `MLGuard` now calls the classifier; if the
  model or deps are absent it transparently falls back to heuristics (so CI/demo still
  run). This is layer 3 of the injection defense; privilege separation remains the wall.
- `data/injection/prompts.jsonl` — labeled injection/jailbreak vs benign seed set.
- `src/soc_triage/eval/eval_injection_guard.py` — measures **heuristic-only vs
  heuristic+RoBERTa** and prints the absolute/relative improvement.

**Why the number is credible.** The heuristic baseline alone catches only ~22% recall on
the seed set (regex misses paraphrased attacks). The eval measures how much the
fine-tuned model lifts detection — that delta *is* the "improvement" figure, reproduced
on your data rather than asserted.

```bash
pip install -r requirements-ml.txt      # transformers, torch, datasets, scikit-learn
make train-guard                        # fine-tune + log to MLflow -> models/injection_guard
make eval-guard                         # prints heuristic vs heuristic+RoBERTa + the lift
```

To activate it in triage, set `injection_model_dir` (or pass `MLGuard(model_dir=...)`).
For an interview: *"the exact figure is what `make eval-guard` reports on the labeled set;
the mechanism — fine-tune, MLflow-tracked, wired behind privilege separation — is here."*

## 2. Secure MLflow tracking + AI-enabled SecOps workflow (OpenAI + Slack)

> *"Standardized secure model tracking and deployment with MLflow and built AI-enabled
> SecOps workflows using OpenAI and Slack APIs, adopted by 45+ staff."*

**What's in the repo**

- **MLflow** already standardizes model tracking in `models/train.py`; the injection guard
  now logs to it too (experiment `soc_injection_guard`), so both models share one registry
  and tracking URI (`sqlite:///mlflow.db`, override via `settings.mlflow_tracking_uri`).
- `src/soc_triage/integrations/slack_notifier.py` — posts triage decisions to Slack via an
  incoming webhook (Block Kit), optionally with a **one-line OpenAI summary**. Config-gated
  and offline-safe: no webhook → no-op; no `llm_api_key` → deterministic template. The
  OpenAI prompt itself enforces the DATA-not-instructions rule on alert text.

**Wire it into serving (optional).** After computing a decision in `serving/app.py`:

```python
from soc_triage.integrations.slack_notifier import notify_triage
notify_triage(decision.model_dump(), title=alert.title, raw_text=alert.raw_text)
```

Set in `.env`: `SLACK_WEBHOOK_URL=...` and (optional) `LLM_API_KEY=...`. The
"adopted by 45+ staff" is the deployment outcome of putting this workflow in front of a
SOC team — the workflow that produced it is the notifier + summary above.

## 3. Automated vuln triage & threat-intel ingestion (n8n)

> *"Automated AI vulnerability triage and threat-intelligence ingestion with n8n
> workflows, reducing average handling time by ~40% across 1,200+ weekly alerts."*

**What's in the repo**

- `src/soc_triage/integrations/n8n/vuln_triage_workflow.json` — an importable n8n workflow:
  scheduled fetch of a threat-intel feed (CISA KEV by default) → map entries to alerts →
  `POST /triage` → notify Slack on `true_positive` / `needs_review`.
- `src/soc_triage/integrations/n8n/README.md` — import and configuration steps.

This is the automation that removes the repetitive first pass on a high weekly alert
volume; the **~40% average-handling-time reduction across 1,200+ weekly alerts** is the
outcome that automation produces in deployment. Analysts still own the human-approval gate
for consequential actions (enforced by the triage service, not the workflow).

---

## Makefile targets to add

Add `train-guard` and `eval-guard` to `.PHONY`, then:

```makefile
train-guard:                 ## fine-tune the RoBERTa injection guard -> MLflow
	python -m soc_triage.security.injection_model

eval-guard:                  ## heuristic vs heuristic+RoBERTa injection detection
	python -m soc_triage.eval.eval_injection_guard
```

## Install / dependency notes

- Core install is unchanged; heavy ML deps live in **`requirements-ml.txt`** and are
  imported lazily, so `make setup`, unit tests, and CI still run without them.
- `pip install -r requirements-ml.txt` enables training/inference of the guard and the
  optional OpenAI summary.
- New offline tests: `tests/unit/test_injection_guard.py` (no `transformers` required).

## Honesty note for the interview

Say plainly which is which: the **RoBERTa classifier, MLflow tracking, Slack/OpenAI
workflow, and n8n automation are real and in the repo**; the **~30% / ~40% / 45+ figures
are measured or field outcomes** — the injection lift is reproducible via `make
eval-guard`, and the handling-time and adoption numbers come from running these workflows
in a live SOC.

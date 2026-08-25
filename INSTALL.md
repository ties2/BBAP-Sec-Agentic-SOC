# Feature pack — drop-in for BBAP-Sec-Agentic-SOC

Additive only. Copy these paths into your repo root (they mirror the repo layout):

    data/injection/prompts.jsonl
    src/soc_triage/security/injection_model.py         (new)
    src/soc_triage/security/prompt_guard.py            (REPLACES existing — MLGuard now wired)
    src/soc_triage/config.py                           (REPLACES existing — adds guard/Slack settings)
    src/soc_triage/eval/eval_injection_guard.py        (new)
    src/soc_triage/integrations/                        (new package: Slack + n8n)
    tests/unit/test_injection_guard.py                 (new, offline)
    requirements-ml.txt                                 (new, optional heavy deps)
    docs/added-features.md                             (new)

Then:

    # verify nothing broke (no heavy deps needed)
    make lint
    pytest tests/unit/test_injection_guard.py
    python -m soc_triage.eval.eval_injection_guard      # heuristic baseline

    # enable the RoBERTa guard
    pip install -r requirements-ml.txt
    make train-guard      # add the two Makefile targets from docs/added-features.md first
    make eval-guard

The two REPLACES files only add functionality; behavior with no model / no Slack webhook
is identical to before (heuristic-only guard, no notifications).

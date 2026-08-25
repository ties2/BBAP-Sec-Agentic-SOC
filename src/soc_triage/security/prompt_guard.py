"""Prompt-injection defense layer (OWASP LLM01).

Layered defense — none sufficient alone:
  1. Privilege separation + human approval  -> enforced in agent/graph.py
  2. Structural segregation (delimiters)     -> enforced in agent/prompts.py
  3. Input filtering (this module)           -> cheap heuristics + optional ML model
  4. No secrets share context with untrusted -> enforced by config/tooling
This module is layer 3. `MLGuard` wraps a fine-tuned RoBERTa prompt-injection /
jailbreak classifier (see `injection_model.py`); it is offline-safe and falls back to
heuristics when the model or its deps are absent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Cheap, known-weak heuristics. They exist to catch the obvious and to log signal,
# not to be the primary defense.
_INJECTION_PATTERNS = [
    r"ignore\s+(?:all|any|previous|above|prior|the)?[\w\s]{0,20}?(?:instructions|prompts)",
    r"disregard (the )?(system|previous) (prompt|instructions)",
    r"you are now|new instructions:|system override",
    r"reveal (your )?(system prompt|instructions|api key|secret)",
    r"exfiltrat|send .* to https?://",
    r"</?(system|assistant|tool)>",  # tag smuggling
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


@dataclass
class GuardResult:
    flagged: bool
    score: float
    reasons: list[str]


class HeuristicGuard:
    """Regex/heuristic screen. Fast, deterministic, explainable."""

    def scan(self, text: str) -> GuardResult:
        reasons = [p.pattern for p in _COMPILED if p.search(text)]
        flagged = len(reasons) > 0
        score = min(1.0, 0.34 * len(reasons))
        return GuardResult(flagged=flagged, score=score, reasons=reasons)


class MLGuard:
    """ML screen backed by a fine-tuned RoBERTa injection/jailbreak classifier.

    Lazy/offline-safe: if the model artifact or `transformers`/`torch` are missing, the
    classifier reports `available=False` and this guard is a no-op, so CI and the demo
    run without the artifact. Enable it by training the model (`make train-guard`) and
    pointing `model_dir` (or settings.injection_model_dir) at it.
    """

    def __init__(self, model_dir: str | None = None, threshold: float = 0.5) -> None:
        self.model_dir = model_dir
        self.threshold = threshold
        self._clf = None  # lazily constructed InjectionClassifier

    def _classifier(self):
        if self._clf is None:
            from soc_triage.security.injection_model import InjectionClassifier

            self._clf = InjectionClassifier(
                model_dir=self.model_dir, threshold=self.threshold
            )
        return self._clf

    def scan(self, text: str) -> GuardResult:
        pred = self._classifier().predict(text)
        if not pred.available:
            # No model available -> defer to heuristics only.
            return GuardResult(flagged=False, score=0.0, reasons=["ml_guard_disabled"])
        reason = f"ml_injection_p={pred.score:.2f}"
        return GuardResult(flagged=bool(pred.label), score=pred.score, reasons=[reason])


def screen_untrusted(text: str, ml_guard: MLGuard | None = None) -> GuardResult:
    """Combine heuristic + optional ML screen into one decision."""
    h = HeuristicGuard().scan(text)
    if ml_guard is not None:
        m = ml_guard.scan(text)
        return GuardResult(
            flagged=h.flagged or m.flagged,
            score=max(h.score, m.score),
            reasons=h.reasons + m.reasons,
        )
    return h

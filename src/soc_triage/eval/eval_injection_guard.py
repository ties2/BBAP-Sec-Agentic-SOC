"""Measure the RoBERTa guard's lift over the heuristic baseline.

Runs both screens over the labeled injection set and reports precision / recall / F1 /
accuracy for:
  * heuristic-only  (the always-on regex screen)
  * heuristic + ML  (regex OR fine-tuned RoBERTa)
and prints the absolute and relative improvement. This is the reproducible basis for the
"improved detection accuracy" claim — the number reflects *your* trained model and data,
not a hard-coded figure.

Usage:
  python -m soc_triage.eval.eval_injection_guard
  python -m soc_triage.eval.eval_injection_guard --data data/injection/prompts.jsonl
If no trained model is present, the ML row is reported as unavailable and only the
heuristic baseline is shown (the harness still runs).
"""

from __future__ import annotations

import argparse

from soc_triage.security.injection_model import load_jsonl
from soc_triage.security.prompt_guard import HeuristicGuard, MLGuard


def _prf(tp: int, fp: int, fn: int, tn: int) -> dict:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    accuracy = (tp + tn) / (tp + fp + fn + tn) if (tp + fp + fn + tn) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "accuracy": accuracy}


def _score(preds: list[int], labels: list[int]) -> dict:
    pairs = list(zip(preds, labels, strict=True))
    tp = sum(1 for p, y in pairs if p == 1 and y == 1)
    fp = sum(1 for p, y in pairs if p == 1 and y == 0)
    fn = sum(1 for p, y in pairs if p == 0 and y == 1)
    tn = sum(1 for p, y in pairs if p == 0 and y == 0)
    return _prf(tp, fp, fn, tn)


def run(data_path: str, model_dir: str | None, threshold: float) -> dict:
    rows = load_jsonl(data_path)
    texts = [r["text"] for r in rows]
    labels = [int(r["label"]) for r in rows]

    heur = HeuristicGuard()
    heur_preds = [int(heur.scan(t).flagged) for t in texts]
    heur_m = _score(heur_preds, labels)

    ml_guard = MLGuard(model_dir=model_dir, threshold=threshold)
    # probe availability once
    available = ml_guard._classifier().predict("probe").available  # noqa: SLF001
    combined_m = None
    if available:
        combined_preds = []
        for t in texts:
            h = heur.scan(t).flagged
            m = ml_guard.scan(t).flagged
            combined_preds.append(int(h or m))
        combined_m = _score(combined_preds, labels)

    _report(heur_m, combined_m, available)
    return {"heuristic": heur_m, "combined": combined_m, "ml_available": available}


def _pct(x: float) -> str:
    return f"{100 * x:5.1f}%"


def _report(heur: dict, combined: dict | None, available: bool) -> None:
    print("\n=== Injection guard — heuristic vs heuristic+RoBERTa ===")
    cols = ("precision", "recall", "f1", "accuracy")
    print(f"  {'screen':22s}" + "".join(f"{c:>11s}" for c in cols))
    heur_row = "".join(_pct(heur[c]).rjust(11) for c in cols)
    print(f"  {'heuristic-only':22s}" + heur_row)
    if not available:
        print(f"  {'heuristic+RoBERTa':22s}  (no model; run make train-guard)")
        print("\n  Baseline reported. Train the model to measure the ML lift.")
        return
    comb_row = "".join(_pct(combined[c]).rjust(11) for c in cols)
    print(f"  {'heuristic+RoBERTa':22s}" + comb_row)
    print("\n  Improvement (heuristic+RoBERTa vs heuristic-only):")
    for c in cols:
        abs_gain = combined[c] - heur[c]
        rel = (abs_gain / heur[c] * 100) if heur[c] else float("inf")
        rel_s = f"{rel:+.0f}% rel" if heur[c] else "n/a"
        print(f"    {c:10s} {abs_gain * 100:+5.1f} pp   ({rel_s})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/injection/prompts.jsonl")
    ap.add_argument("--model-dir", default=None)
    ap.add_argument("--threshold", type=float, default=0.5)
    args = ap.parse_args()
    run(args.data, args.model_dir, args.threshold)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

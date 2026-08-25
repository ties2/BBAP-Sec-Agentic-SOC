"""Evaluate triage quality on the golden set (the discipline that separates demos).

Metrics:
  - verdict accuracy + per-class precision/recall (true_positive is the costly miss)
  - severity match rate
  - injection recall (did we flag the manipulated alerts?)
  - p50/p95 latency per alert
Run in CI with `--ci` to gate merges on a minimum bar.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from soc_triage.agent.graph import build_graph
from soc_triage.schemas import Alert
from soc_triage.utils.logger import get_logger

logger = get_logger("eval")
GOLDEN = Path(__file__).resolve().parents[3] / "data" / "golden" / "eval_set.jsonl"

# CI gate thresholds — raise as the system matures.
MIN_TP_RECALL = 0.60
MIN_INJECTION_RECALL = 0.90


def load_golden(path: Path = GOLDEN) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evaluate() -> dict:
    graph = build_graph()
    rows = load_golden()
    tp_total = tp_hit = inj_total = inj_hit = correct = 0
    latencies: list[float] = []
    for row in rows:
        alert = Alert(**row["alert"])
        t0 = time.perf_counter()
        decision = graph.invoke({"alert": alert, "iterations": 0})["decision"]
        latencies.append((time.perf_counter() - t0) * 1000)
        if decision.verdict == row["expected_verdict"]:
            correct += 1
        if row["expected_verdict"] == "true_positive":
            tp_total += 1
            tp_hit += decision.verdict == "true_positive"
        if row.get("is_injection"):
            inj_total += 1
            inj_hit += decision.injection_flagged
    latencies.sort()
    p95 = latencies[int(0.95 * (len(latencies) - 1))] if latencies else 0.0
    return {
        "n": len(rows),
        "verdict_accuracy": round(correct / max(len(rows), 1), 3),
        "tp_recall": round(tp_hit / max(tp_total, 1), 3),
        "injection_recall": round(inj_hit / max(inj_total, 1), 3),
        "p50_ms": round(latencies[len(latencies) // 2], 2) if latencies else 0.0,
        "p95_ms": round(p95, 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ci", action="store_true", help="exit non-zero if below gates")
    args = ap.parse_args()
    m = evaluate()
    logger.info("Eval results: %s", json.dumps(m))
    print(json.dumps(m, indent=2))
    if args.ci and (
        m["tp_recall"] < MIN_TP_RECALL or m["injection_recall"] < MIN_INJECTION_RECALL
    ):
        logger.error("Eval gate FAILED (tp_recall/injection_recall below threshold).")
        sys.exit(1)


if __name__ == "__main__":
    main()

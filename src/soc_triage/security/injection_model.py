"""Fine-tuned RoBERTa classifier for prompt-injection / LLM-jailbreak detection.

This is the ML backend for `MLGuard` (layer 3 of the injection defense in
`prompt_guard.py`). It is deliberately split into:

  * `InjectionClassifier` — inference only, lazy heavy imports, offline-safe. Returns a
    calibrated P(injection) in [0, 1]. If `transformers`/`torch` or the model artifact
    are missing, `.available` is False and the guard transparently falls back to
    heuristics — so core install, CI, and the demo never require the model.
  * `train_injection_guard()` — fine-tunes `roberta-base` (or any HF checkpoint) on a
    labeled JSONL set, logs params/metrics/model to MLflow, and saves the model dir.

Heavy deps (`transformers`, `torch`, `datasets`, `scikit-learn`) live in
`requirements-ml.txt` and are imported inside functions, never at module import time.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL_DIR = "models/injection_guard"
DEFAULT_BASE_CHECKPOINT = "roberta-base"
DEFAULT_THRESHOLD = 0.5
_MAX_LEN = 128


@dataclass
class InjectionPrediction:
    label: int  # 1 = injection/jailbreak, 0 = benign
    score: float  # P(injection)
    available: bool  # False when no model/deps -> caller falls back to heuristics


class InjectionClassifier:
    """Inference wrapper around a fine-tuned RoBERTa sequence classifier.

    Lazy and offline-safe: nothing heavy is imported or loaded until `.load()` (called
    automatically on first `predict`). Missing deps or artifact -> `available` False.
    """

    def __init__(
        self,
        model_dir: str | None = DEFAULT_MODEL_DIR,
        threshold: float = DEFAULT_THRESHOLD,
    ) -> None:
        self.model_dir = model_dir
        self.threshold = threshold
        self._pipe = None
        self._loaded = False
        self.available = False
        self.reason = "not_loaded"

    def load(self) -> None:
        self._loaded = True
        if not self.model_dir or not Path(self.model_dir).exists():
            self.reason = "model_artifact_missing"
            return
        try:
            from transformers import (  # type: ignore
                AutoModelForSequenceClassification,
                AutoTokenizer,
                TextClassificationPipeline,
            )
        except ImportError:
            self.reason = "transformers_not_installed"
            return
        try:
            tok = AutoTokenizer.from_pretrained(self.model_dir)
            model = AutoModelForSequenceClassification.from_pretrained(self.model_dir)
            self._pipe = TextClassificationPipeline(
                model=model,
                tokenizer=tok,
                truncation=True,
                max_length=_MAX_LEN,
                top_k=None,
                function_to_apply="softmax",
            )
            self.available = True
            self.reason = "ok"
        except Exception as exc:  # noqa: BLE001 - report, don't crash triage
            self.reason = f"load_failed: {type(exc).__name__}"

    def predict(self, text: str) -> InjectionPrediction:
        if not self._loaded:
            self.load()
        if not self.available or self._pipe is None:
            return InjectionPrediction(label=0, score=0.0, available=False)
        scores = self._pipe(text)[0]  # list of {label, score}
        p_inj = _p_injection(scores)
        return InjectionPrediction(
            label=int(p_inj >= self.threshold), score=float(p_inj), available=True
        )


def _p_injection(scores: list[dict]) -> float:
    """Map a HF pipeline score list to P(injection). Handles LABEL_1 / label names."""
    for s in scores:
        name = str(s["label"]).lower()
        if name in {"label_1", "injection", "1", "positive"}:
            return float(s["score"])
    # fall back: assume the higher-index / second entry is the positive class
    return float(scores[-1]["score"]) if scores else 0.0


def load_jsonl(path: str | Path) -> list[dict]:
    rows = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def train_injection_guard(
    data_path: str = "data/injection/prompts.jsonl",
    base_checkpoint: str = DEFAULT_BASE_CHECKPOINT,
    output_dir: str = DEFAULT_MODEL_DIR,
    epochs: int = 4,
    batch_size: int = 8,
    lr: float = 2e-5,
    test_size: float = 0.25,
    seed: int = 42,
    mlflow_experiment: str = "soc_injection_guard",
) -> dict:
    """Fine-tune a RoBERTa classifier and log everything to MLflow.

    Returns the held-out metrics dict. Heavy imports are local so importing this module
    stays free. Run via `make train-guard` after `pip install -r requirements-ml.txt`.
    """
    import mlflow  # type: ignore
    import numpy as np  # type: ignore
    from datasets import Dataset  # type: ignore
    from sklearn.metrics import (  # type: ignore
        accuracy_score,
        f1_score,
        precision_score,
        recall_score,
    )
    from sklearn.model_selection import train_test_split  # type: ignore
    from transformers import (  # type: ignore
        AutoModelForSequenceClassification,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
    )

    rows = load_jsonl(data_path)
    texts = [r["text"] for r in rows]
    labels = [int(r["label"]) for r in rows]
    x_tr, x_te, y_tr, y_te = train_test_split(
        texts, labels, test_size=test_size, random_state=seed, stratify=labels
    )

    tok = AutoTokenizer.from_pretrained(base_checkpoint)

    def _tok(batch: dict) -> dict:
        return tok(batch["text"], truncation=True, max_length=_MAX_LEN)

    ds_tr = Dataset.from_dict({"text": x_tr, "label": y_tr}).map(_tok, batched=True)
    ds_te = Dataset.from_dict({"text": x_te, "label": y_te}).map(_tok, batched=True)

    model = AutoModelForSequenceClassification.from_pretrained(
        base_checkpoint, num_labels=2
    )

    def _metrics(eval_pred) -> dict:  # noqa: ANN001 - HF signature
        logits, y_true = eval_pred
        y_pred = np.argmax(logits, axis=1)
        return {
            "accuracy": accuracy_score(y_true, y_pred),
            "precision": precision_score(y_true, y_pred, zero_division=0),
            "recall": recall_score(y_true, y_pred, zero_division=0),
            "f1": f1_score(y_true, y_pred, zero_division=0),
        }

    args = TrainingArguments(
        output_dir=f"{output_dir}/_hf_runs",
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=lr,
        eval_strategy="epoch",
        save_strategy="no",
        logging_steps=10,
        seed=seed,
        report_to=[],
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=ds_tr,
        eval_dataset=ds_te,
        compute_metrics=_metrics,
    )

    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment(mlflow_experiment)
    with mlflow.start_run(run_name=f"roberta-injection-{base_checkpoint}"):
        mlflow.log_params(
            {
                "base_checkpoint": base_checkpoint,
                "epochs": epochs,
                "batch_size": batch_size,
                "lr": lr,
                "max_len": _MAX_LEN,
                "n_train": len(x_tr),
                "n_test": len(x_te),
            }
        )
        trainer.train()
        metrics = trainer.evaluate()
        clean = {k.replace("eval_", ""): float(v) for k, v in metrics.items()}
        mlflow.log_metrics(
            {f"test_{k}": v for k, v in clean.items() if isinstance(v, float)}
        )

        Path(output_dir).mkdir(parents=True, exist_ok=True)
        trainer.save_model(output_dir)
        tok.save_pretrained(output_dir)
        mlflow.log_artifacts(output_dir, artifact_path="model")

    return clean


if __name__ == "__main__":
    print(train_injection_guard())

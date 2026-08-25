"""Train the false-positive-reduction classifier and log to MLflow.

This model is a decision-support signal for the agent (reduce alert fatigue),
NOT the whole triage brain. Kept minimal + reproducible.
"""

from __future__ import annotations

import mlflow
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from soc_triage.config import settings
from soc_triage.utils.logger import get_logger

logger = get_logger("training")
SEED = 42


def _load_features():
    """TODO: replace synthetic data with engineered features from data/processed.

    Uses shared transforms in soc_triage/features/ so train == serve (no skew).
    """
    rng = np.random.default_rng(SEED)
    x = rng.normal(size=(2000, 8))
    y = (x[:, 0] + 0.5 * x[:, 1] + rng.normal(scale=0.5, size=2000) > 0).astype(int)
    return x, y


def train_pipeline() -> None:
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment("soc_fp_reduction")
    x, y = _load_features()
    x_tr, x_te, y_tr, y_te = train_test_split(x, y, test_size=0.2, random_state=SEED)
    with mlflow.start_run():
        model = LogisticRegression(max_iter=1000, class_weight="balanced")
        model.fit(x_tr, y_tr)
        auc = roc_auc_score(y_te, model.predict_proba(x_te)[:, 1])
        mlflow.log_param("model_type", "LogisticRegression")
        mlflow.log_param("seed", SEED)
        mlflow.log_metric("roc_auc", float(auc))
        mlflow.sklearn.log_model(model, "model")
        logger.info("Trained FP-reducer. roc_auc=%.4f (logged to MLflow).", auc)


if __name__ == "__main__":
    train_pipeline()

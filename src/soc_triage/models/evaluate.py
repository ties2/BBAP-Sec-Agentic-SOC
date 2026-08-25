"""Offline model evaluation entrypoint (stub)."""

from __future__ import annotations

from soc_triage.utils.logger import get_logger

logger = get_logger("evaluate")


def main() -> None:
    logger.info(
        "TODO: load registered model + holdout set; report AUC/PR, calibration."
    )


if __name__ == "__main__":
    main()

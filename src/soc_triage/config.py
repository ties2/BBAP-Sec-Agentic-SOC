"""Typed, env-driven settings (twelve-factor). No secrets in code."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_api_key: str | None = Field(default=None)
    vt_api_key: str | None = Field(default=None)
    abuseipdb_api_key: str | None = Field(default=None)
    otx_api_key: str | None = Field(default=None)

    mlflow_tracking_uri: str = "sqlite:///mlflow.db"
    log_level: str = "INFO"

    # --- Injection guard (RoBERTa) ---
    injection_model_dir: str | None = Field(default=None)
    injection_threshold: float = 0.5

    # --- SecOps notifications (Slack + optional OpenAI summary) ---
    slack_webhook_url: str | None = Field(default=None)
    # comma-separated verdicts that trigger a Slack notification
    slack_notify_verdicts: str = "true_positive,needs_review"
    openai_model: str = "gpt-4o-mini"

    @property
    def offline_mode(self) -> bool:
        """True when no threat-intel keys are set -> tools return mock data."""
        return not any([self.vt_api_key, self.abuseipdb_api_key, self.otx_api_key])

    @property
    def slack_enabled(self) -> bool:
        return bool(self.slack_webhook_url)

    @property
    def notify_verdicts(self) -> set[str]:
        return {v.strip() for v in self.slack_notify_verdicts.split(",") if v.strip()}


settings = Settings()

"""The app's settings. It reads only what the app needs: no root or admin password.

Environment variables win over .env. Secrets are SecretStr, so they never show in a repr.
"""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from db.settings import ENV_FILE


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file_encoding="utf-8-sig", extra="ignore", hide_input_in_errors=True
    )

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "ask_your_kpis"
    db_reader_user: str = "kpi_reader"
    db_reader_password: SecretStr = SecretStr("")

    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_api_key: SecretStr = SecretStr("ollama")
    llm_model: str = "qwen2.5-coder:7b"
    llm_max_tokens: int = Field(default=700, gt=0)
    session_request_limit: int = Field(default=30, gt=0)


def load_settings(env_file: Path | None = ENV_FILE) -> Settings:
    return Settings(_env_file=env_file)

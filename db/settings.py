"""Database settings from the environment and the repo's .env file.

Environment variables win over .env. Passwords are SecretStr so they never show up in
reprs, and validation errors do not echo their input.
"""

from pathlib import Path

import pymysql
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class DbSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file_encoding="utf-8-sig", extra="ignore", hide_input_in_errors=True
    )

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "ask_your_kpis"
    db_root_user: str = "root"
    db_root_password: SecretStr = SecretStr("")
    db_admin_user: str = "kpi_admin"
    db_admin_password: SecretStr = SecretStr("")
    db_reader_user: str = "kpi_reader"
    db_reader_password: SecretStr = SecretStr("")


def load_settings(env_file: Path | None = ENV_FILE) -> DbSettings:
    return DbSettings(_env_file=env_file)


def require_passwords(settings: DbSettings, *fields: str) -> None:
    """Exit, naming the variables (never their values), if any password is blank."""
    blank = [f.upper() for f in fields if not getattr(settings, f).get_secret_value().strip()]
    if blank:
        raise SystemExit(f"Set {', '.join(blank)} in .env (see .env.example).")


def connect(
    settings: DbSettings, user: str, password: SecretStr, database: str | None = None
) -> pymysql.connections.Connection:
    return pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=user,
        # PyMySQL encodes a str password as latin-1; the server stored it as UTF-8.
        password=password.get_secret_value().encode("utf-8"),
        database=database,
        charset="utf8mb4",
        connect_timeout=5,
        autocommit=False,
    )

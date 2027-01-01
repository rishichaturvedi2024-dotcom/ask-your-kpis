"""Offline checks of the setup scripts, with fake connections."""

import pytest
from pydantic import SecretStr, ValidationError

from db.bootstrap import bootstrap, schema_statements, validate
from db.generate import generate_rows
from db.seed import seed
from db.settings import DbSettings, load_settings

PASSWORD = "p'; DROP DATABASE x; -- %s"


def settings(**changes) -> DbSettings:
    values = {
        "db_name": "ask_your_kpis",
        "db_root_user": "root",
        "db_admin_user": "kpi_admin",
        "db_reader_user": "kpi_reader",
        "db_root_password": SecretStr("r"),
        "db_admin_password": SecretStr(PASSWORD),
        "db_reader_password": SecretStr(PASSWORD),
    }
    return DbSettings.model_construct(**(values | changes))


class FakeCursor:
    def __init__(self, hosts=()):
        self.calls, self.hosts = [], [(host,) for host in hosts]

    def execute(self, sql, args=None):
        self.calls.append((sql, args))

    def fetchall(self):
        return self.hosts


def test_passwords_are_only_ever_parameters():
    cursor = FakeCursor()
    bootstrap(cursor, settings())
    assert not any(PASSWORD in sql for sql, _ in cursor.calls)
    created = [args for sql, args in cursor.calls if sql.startswith("CREATE USER")]
    assert [args[1] for args in created] == ["localhost", "127.0.0.1"] * 2


def test_grants_are_minimal():
    cursor = FakeCursor()
    bootstrap(cursor, settings())
    grants = {(sql, args[0]) for sql, args in cursor.calls if sql.startswith("GRANT")}
    table = "`ask_your_kpis`.`kpi_monthly`"
    assert grants == {
        (f"GRANT INSERT, DELETE ON {table} TO %s@%s", "kpi_admin"),
        (f"GRANT SELECT ON {table} TO %s@%s", "kpi_reader"),
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"db_root_password": SecretStr("")},
        {"db_admin_password": SecretStr("  ")},
        {"db_reader_password": SecretStr("")},
        {"db_name": "a`; DROP"},
        {"db_name": "mysql"},
        {"db_admin_user": "root"},
        {"db_reader_user": "kpi_admin"},
        {"db_reader_user": "x" * 33},
        {"db_reader_user": "kpi_reader\n"},
    ],
)
def test_bad_settings_are_refused_without_showing_passwords(changes):
    with pytest.raises(SystemExit) as error:
        validate(settings(**changes))
    assert PASSWORD not in str(error.value)


def test_refuses_a_login_with_another_host():
    cursor = FakeCursor(hosts=["%"])
    with pytest.raises(SystemExit):
        bootstrap(cursor, settings())
    assert all(sql.startswith("SELECT") for sql, _ in cursor.calls)


def test_schema_is_one_idempotent_statement():
    (statement,) = schema_statements()
    assert statement.startswith("CREATE TABLE IF NOT EXISTS kpi_monthly")


def test_env_file_is_read_and_secrets_are_hidden(tmp_path, monkeypatch):
    monkeypatch.delenv("DB_READER_PASSWORD", raising=False)
    monkeypatch.delenv("DB_PORT", raising=False)
    env = tmp_path / ".env"
    env.write_text("DB_READER_PASSWORD=hunter2\nLLM_MODEL=x\n", encoding="utf-8-sig")
    loaded = load_settings(env)
    assert loaded.db_reader_password.get_secret_value() == "hunter2"
    assert "hunter2" not in repr(loaded)
    env.write_text("DB_PORT=hunter2\n", encoding="utf-8")
    with pytest.raises(ValidationError) as error:
        load_settings(env)
    assert "hunter2" not in str(error.value)


def test_failed_seed_rolls_back():
    events = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def execute(self, sql):
            events.append("delete")

        def executemany(self, sql, rows):
            raise RuntimeError("boom")

    class Connection:
        def cursor(self):
            return Cursor()

        def commit(self):
            events.append("commit")

        def rollback(self):
            events.append("rollback")

    with pytest.raises(RuntimeError):
        seed(Connection(), generate_rows())
    assert events == ["delete", "rollback"]

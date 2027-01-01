"""Create the database, the table and the two logins, using the root login.

Safe to rerun: each login is dropped and created again, so its password and privileges
are exactly the ones below. Run with: uv run python -m db.bootstrap
"""

import re
from pathlib import Path

import pymysql

from db.settings import DbSettings, connect, load_settings, require_passwords

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
HOSTS = ("localhost", "127.0.0.1")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SYSTEM_DATABASES = {"mysql", "sys", "information_schema", "performance_schema"}


def check_identifier(value: str, variable: str, max_length: int) -> str:
    if len(value) > max_length or not IDENTIFIER.fullmatch(value):
        raise SystemExit(
            f"{variable} must be letters, digits and underscores, not starting with a digit, "
            f"at most {max_length} characters."
        )
    return value


def validate(settings: DbSettings) -> None:
    require_passwords(settings, "db_root_password", "db_admin_password", "db_reader_password")
    database = check_identifier(settings.db_name, "DB_NAME", 64)
    admin = check_identifier(settings.db_admin_user, "DB_ADMIN_USER", 32)
    reader = check_identifier(settings.db_reader_user, "DB_READER_USER", 32)
    if database.lower() in SYSTEM_DATABASES:
        raise SystemExit("DB_NAME must not be a MySQL system database.")
    # The logins are dropped and recreated, so they must never name the root account.
    reserved = {"root", settings.db_root_user.lower()}
    if admin.lower() in reserved or reader.lower() in reserved or admin.lower() == reader.lower():
        raise SystemExit("DB_ADMIN_USER and DB_READER_USER must differ from root and each other.")


def schema_statements() -> list[str]:
    lines = SCHEMA_FILE.read_text(encoding="utf-8").splitlines()
    sql = "\n".join(line for line in lines if not line.lstrip().startswith("--"))
    return [statement.strip() for statement in sql.split(";") if statement.strip()]


def bootstrap(cursor, settings: DbSettings) -> None:
    validate(settings)
    # Validated identifiers: they cannot be passed as query parameters.
    database = f"`{settings.db_name}`"
    table = f"{database}.`kpi_monthly`"
    logins = (
        (settings.db_admin_user, settings.db_admin_password, "INSERT, DELETE"),
        (settings.db_reader_user, settings.db_reader_password, "SELECT"),
    )

    for user, _, _ in logins:
        cursor.execute("SELECT Host FROM mysql.user WHERE User = %s", (user,))
        extra = sorted({row[0] for row in cursor.fetchall()} - set(HOSTS))
        if extra:
            raise SystemExit(
                f"Login {user} also exists for host(s) {', '.join(extra)}. "
                "Drop those accounts or choose another name."
            )

    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {database} CHARACTER SET utf8mb4")
    cursor.execute(f"USE {database}")
    for statement in schema_statements():
        cursor.execute(statement)

    for user, password, privileges in logins:
        for host in HOSTS:
            cursor.execute("DROP USER IF EXISTS %s@%s", (user, host))
            cursor.execute(
                "CREATE USER %s@%s IDENTIFIED BY %s", (user, host, password.get_secret_value())
            )
            cursor.execute(f"GRANT {privileges} ON {table} TO %s@%s", (user, host))


def main() -> None:
    settings = load_settings()
    validate(settings)
    try:
        connection = connect(settings, settings.db_root_user, settings.db_root_password)
        with connection, connection.cursor() as cursor:
            bootstrap(cursor, settings)
    except pymysql.Error as error:
        # Only the code: server messages can quote the statement, password included.
        raise SystemExit(f"Bootstrap failed: MySQL error {error.args[0]}.") from None
    print(f"Database {settings.db_name} and both logins are ready.")


if __name__ == "__main__":
    main()

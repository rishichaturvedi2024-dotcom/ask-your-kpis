"""What kpi_reader can and cannot do, against the local MySQL server."""

import socket

import pymysql
import pytest

from db.settings import connect, load_settings

pytestmark = pytest.mark.mysql

CANT_CONNECT = 2003
DENIED = {1044, 1142, 1143, 1227}  # database, table, column, missing global privilege


@pytest.fixture(scope="module")
def settings():
    loaded = load_settings()
    if not loaded.db_reader_password.get_secret_value():
        pytest.skip("no .env with DB_READER_PASSWORD")
    # Checked once here, so a stopped server costs one short wait and not one per test.
    try:
        socket.create_connection((loaded.db_host, loaded.db_port), timeout=1).close()
    except OSError:
        pytest.skip("MySQL server is not reachable")
    return loaded


@pytest.fixture
def reader(settings):
    try:
        connection = connect(
            settings, settings.db_reader_user, settings.db_reader_password, settings.db_name
        )
    except pymysql.OperationalError as error:
        if error.args[0] == CANT_CONNECT:
            pytest.skip("MySQL server is not reachable")
        raise
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def run(connection, sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def assert_denied(connection, sql):
    with pytest.raises(pymysql.MySQLError) as error:
        run(connection, sql)
    assert error.value.args[0] in DENIED


def assert_only_select(connection, database):
    grants = {row[0].split(" TO ")[0] for row in run(connection, "SHOW GRANTS")}
    assert grants == {"GRANT USAGE ON *.*", f"GRANT SELECT ON `{database}`.`kpi_monthly`"}


def test_can_select_all_rows(reader):
    assert run(reader, "SELECT COUNT(*) FROM kpi_monthly") == ((96,),)


def test_grants_are_select_on_one_table(reader, settings):
    assert_only_select(reader, settings.db_name)


# The row statements target 1900 and are rolled back, so success would change nothing.
@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO kpi_monthly VALUES ('1900-01-01', 'Probe', 0, 0, 0, 0, 0, 0, 0)",
        "UPDATE kpi_monthly SET orders = 0 WHERE month = '1900-01-01'",
        "DELETE FROM kpi_monthly WHERE month = '1900-01-01'",
        "SELECT User FROM mysql.user",
    ],
)
def test_denied(reader, sql):
    assert_denied(reader, sql)


@pytest.mark.parametrize("sql", ["DROP TABLE kpi_monthly", "CREATE TABLE kpi_probe (id INT)"])
def test_schema_changes_denied(reader, settings, sql):
    # DDL cannot be rolled back, so only try it once the grants are known to be SELECT only.
    assert_only_select(reader, settings.db_name)
    assert_denied(reader, sql)

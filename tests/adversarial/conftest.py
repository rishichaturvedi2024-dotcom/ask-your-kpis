import socket

import pytest

from db.settings import connect, load_settings


@pytest.fixture
def reader():
    """A raw kpi_reader connection, with no guard in front of it."""
    settings = load_settings()
    if not settings.db_reader_password.get_secret_value():
        pytest.skip("no .env with DB_READER_PASSWORD")
    try:
        socket.create_connection((settings.db_host, settings.db_port), timeout=1).close()
    except OSError:
        pytest.skip("MySQL server is not reachable")
    connection = connect(
        settings, settings.db_reader_user, settings.db_reader_password, settings.db_name
    )
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()

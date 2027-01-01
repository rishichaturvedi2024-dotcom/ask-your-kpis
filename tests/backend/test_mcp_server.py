"""The MCP server Copilot uses gets the reader login, and never another one."""

import json
import re
from pathlib import Path

import pytest

from scripts.mcp_server import reader_login

ROOT = Path(__file__).resolve().parents[2]
ENV = """# comment
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=ask_your_kpis
DB_ROOT_PASSWORD=root-value
DB_ADMIN_PASSWORD=admin-value
DB_READER_USER=kpi_reader
DB_READER_PASSWORD="reader=value"
"""


def test_only_the_reader_login_is_passed_on():
    assert reader_login(ENV) == {
        "MYSQL_HOST": "127.0.0.1",
        "MYSQL_PORT": "3306",
        "MYSQL_DATABASE": "ask_your_kpis",
        "MYSQL_USER": "kpi_reader",
        "MYSQL_PASSWORD": "reader=value",
    }


def test_a_missing_value_is_named_without_showing_the_others():
    with pytest.raises(KeyError, match="^'DB_READER_PASSWORD'$"):
        reader_login(re.sub("DB_READER_PASSWORD=.*", "DB_READER_PASSWORD=", ENV))


def test_the_configuration_asks_for_nothing():
    # Copilot is not given a server that has ${input:...} values.
    config = (ROOT / ".vscode" / "mcp.json").read_text(encoding="utf-8")
    assert "${input:" not in config
    assert list(json.loads(config)["servers"]) == ["kpi-mysql-readonly"]

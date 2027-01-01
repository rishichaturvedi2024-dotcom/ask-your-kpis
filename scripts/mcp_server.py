"""Start the read-only MySQL MCP server for Copilot with the login from .env.

Copilot is never given a server whose configuration asks for typed values, so the values are
read here. Only the reader login is passed on, and nothing is printed. Standard library only.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
SERVER = ["-y", "@toolbox-sdk/server@1.21.0", "--prebuilt", "mysql", "--stdio"]
NAMES = {
    "MYSQL_HOST": "DB_HOST",
    "MYSQL_PORT": "DB_PORT",
    "MYSQL_DATABASE": "DB_NAME",
    "MYSQL_USER": "DB_READER_USER",
    "MYSQL_PASSWORD": "DB_READER_PASSWORD",
}


def reader_login(text: str) -> dict[str, str]:
    """The server's settings. Raises KeyError with the name of a missing value."""
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line)
    values = {name.strip(): value.strip().strip("\"'") for name, value in pairs}
    missing = [name for name in NAMES.values() if not values.get(name)]
    if missing:
        raise KeyError(missing[0])
    return {theirs: values[ours] for theirs, ours in NAMES.items()}


def main() -> int:
    npx = shutil.which("npx")
    if not npx:
        sys.exit("npx was not found. Install Node.js first (see README.md).")
    if not ENV_FILE.exists():
        sys.exit("There is no .env yet. Run scripts/run.ps1 once (see README.md).")
    try:
        login = reader_login(ENV_FILE.read_text(encoding="utf-8-sig"))
    except KeyError as error:
        sys.exit(f"{error.args[0]} is empty in .env.")
    return subprocess.call([npx, *SERVER], env=os.environ | login)  # noqa: S603 - fixed command


if __name__ == "__main__":
    sys.exit(main())

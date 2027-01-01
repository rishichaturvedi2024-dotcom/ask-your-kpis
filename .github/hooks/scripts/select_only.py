"""PreToolUse: only a single read-only SELECT may reach the database."""

import re

from common import run_guard
from shell import base_name, commands_in, segments

SQL_TOOL_HINTS = ("sql", "mysql", "kpi", "query_plan", "database", "db_")
SQL_KEYS = {"sql", "sql_statement", "statement", "query", "sqlquery", "sql_query"}
FORBIDDEN = {
    "insert", "update", "delete", "drop", "truncate", "alter", "create", "grant", "revoke",
    "rename", "replace", "call", "load", "handler", "lock", "unlock", "into", "outfile",
    "dumpfile", "load_file", "sleep", "benchmark", "get_lock",
}  # fmt: skip
SQL_CLIENTS = {"mysql", "mariadb", "mysqlsh", "mysqladmin", "mysqlimport", "mycli"}
WRAPPERS = {"sudo", "env", "time", "nohup", "exec", "command", "call", "start", "winpty"}
REMOTE = {"docker", "podman", "kubectl", "wsl", "ssh", "docker-compose"}
SHELLS = {"bash", "sh", "zsh", "cmd", "powershell", "pwsh"}


def sql_words(sql):
    """Split SQL into statements of lower-case words and punctuation.

    Strings and quoted identifiers collapse to "?". Returns None when the text
    cannot be read safely (unterminated quote, or a MySQL executable comment).
    """
    token = re.compile(
        r"""(?P<skip>\s+|\#[^\n]*|--(?=\s|$)[^\n]*)
          |(?P<exec>/\*[!+M])
          |(?P<comment>/\*.*?\*/)
          |(?P<quoted>'(?:[^'\\]|\\.|'')*'|"(?:[^"\\]|\\.|"")*"|`(?:[^`]|``)*`)
          |(?P<bad>/\*|['"`])
          |(?P<word>[^\W\d]\w*)
          |(?P<other>\d+|.)""",
        re.S | re.X,
    )
    statements = [[]]
    for match in token.finditer(sql):
        kind = match.lastgroup
        if kind in ("exec", "bad"):
            return None
        if kind == "quoted":
            statements[-1].append("?")
        elif kind in ("word", "other"):
            if match.group() == ";":
                statements.append([])
            else:
                statements[-1].append(match.group().lower())
    return [s for s in statements if s]


def sql_problem(sql):
    statements = sql_words(sql)
    if statements is None:
        return "the SQL has an unterminated quote or comment, or an executable comment"
    if len(statements) != 1:
        return "send exactly one SELECT statement"
    words = statements[0]
    first = next((w for w in words if w != "("), "")
    if first not in ("select", "with") or "select" not in words:
        return "only SELECT statements are allowed"
    for i, word in enumerate(words):
        following = words[i + 1] if i + 1 < len(words) else ""
        # INSERT() and REPLACE() are also ordinary string functions
        if word in ("insert", "replace") and following == "(":
            continue
        if word in FORBIDDEN:
            return f"{word.upper()} is not allowed in a read-only query"
        if word == "for" and following == "share":
            return "locking reads are not allowed"
    return None


def sql_arguments(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in SQL_KEYS and isinstance(item, str):
                yield item
            elif isinstance(item, dict | list):
                yield from sql_arguments(item)
    elif isinstance(value, list):
        for item in value:
            yield from sql_arguments(item)


def client_position(tokens):
    """Index of the SQL client when the segment actually runs one, else None."""
    i = 0
    while i < len(tokens) and (
        base_name(tokens[i]) in WRAPPERS or re.match(r"(\$env:)?\w+=", tokens[i])
    ):
        i += 1
    if i >= len(tokens):
        return None
    head = base_name(tokens[i])
    if head in SQL_CLIENTS:
        return i
    if head in REMOTE and not (head.startswith("docker") and "exec" not in tokens):
        return next((j for j in range(i, len(tokens)) if base_name(tokens[j]) in SQL_CLIENTS), None)
    return None


def client_problem(client, options, piped):
    if any(o in ("--version", "-V", "--help") for o in options):
        return None
    if client == "mysqladmin":
        words = [o for o in options if not o.startswith("-")]
        return None if words and set(words) <= {"ping", "status", "version"} else (
            "only mysqladmin ping, status and version are allowed"
        )
    if client in ("mysqlimport", "mysqlsh"):
        return f"{client} can change data"
    if piped or any(o == "<" or o.startswith("<") for o in options):
        return "SQL fed to the client from a pipe or file cannot be checked"
    statements = []
    for i, option in enumerate(options):
        flag = re.match(r"(--execute|--init-command|--exec\w*|--init\w*)(?:=(.*))?$", option, re.S)
        short = re.match(r"-[ABCEGNHXbfnqrstvw]*e(.*)$", option, re.S)
        match = flag or short
        if match:
            attached = match.group(2) if flag else match.group(1).lstrip("=")
            statements.append(attached or " ".join(options[i + 1 : i + 2]))
    if not statements:
        return "an interactive SQL session cannot be checked; pass one SELECT with -e"
    for sql in statements:
        if re.search(r"\$[({A-Za-z_]", sql):
            return "SQL built from shell variables cannot be checked"
        found = sql_problem(sql)
        if found:
            return found
    return None


def command_problem(command, depth=0):
    for tokens, before in segments(command):
        position = client_position(tokens)
        if position is not None:
            piped = before.strip("({}) \n") == "|"
            found = client_problem(base_name(tokens[position]), tokens[position + 1 :], piped)
            if found:
                return found
        # bash -c "...", cmd /c "...", powershell -Command "..."
        if depth < 3 and any(base_name(t) in SHELLS for t in tokens):
            for token in tokens:
                if " " in token:
                    found = command_problem(token, depth + 1)
                    if found:
                        return found
        # python -c "..." that talks to the database directly
        head = base_name(tokens[0])
        if head.startswith(("python", "py")) or head == "uv":
            code = " ".join(tokens).lower()
            if "-c" in tokens and re.search(r"pymysql|mysql\.connector|mysqldb", code):
                if re.search(
                    r"\b(insert\s+into|update\s+\w+\s+set|delete\s+from|drop\s|truncate\s"
                    r"|alter\s|create\s|grant\s|revoke\s)",
                    code,
                ):
                    return "inline Python would run non-SELECT SQL"
    return None


def check(tool, args):
    if any(hint in tool.lower() for hint in SQL_TOOL_HINTS):
        for sql in sql_arguments(args):
            found = sql_problem(sql)
            if found:
                return found
    for command in commands_in(tool, args):
        found = command_problem(command)
        if found:
            return found
    return None


if __name__ == "__main__":
    run_guard("select-only", check)

"""PreToolUse: deny file writes that contain a key, token, private key or password."""

import re

from common import run_guard
from shell import commands_in

WRITE_HINTS = ("create", "write", "replace", "edit", "patch", "insert", "str_replace", "append")
# Text being removed, and fields that are not file content.
SKIP_KEYS = {
    "oldstring", "old_string", "old_str", "oldtext", "old_text",
    "filepath", "file_path", "path", "explanation", "goal",
}  # fmt: skip
PATH_KEYS = ("filePath", "file_path", "path", "filename")
CONFIG_FILE = re.compile(r"(\.env[^/\\]*|\.(ya?ml|ini|toml|cfg|conf|properties))$", re.I)

TOKEN_PATTERNS = [
    ("private key", r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY"),
    ("AWS access key", r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("GitHub token", r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    ("API key", r"(?<![A-Za-z0-9])sk-(?=[A-Za-z_\-]*[0-9A-Z])[A-Za-z0-9_\-]{20,}"),
    ("Google API key", r"\bAIza[0-9A-Za-z_\-]{30,}"),
    ("Slack token", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    ("Stripe key", r"\b[sr]k_live_[A-Za-z0-9]{16,}"),
    ("JSON web token", r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
]

WORDS = (
    r"(?:password|passwd|pwd|secret|secret_?key|secret_access_key|token|api_?key|apikey"
    r"|access_key|private_key)"
)
# name = "literal", "name": "literal", name: str = "literal", env["NAME"] = "literal"
QUOTED = re.compile(
    WORDS + r"""["'\]]{0,3}\s*(?::\s*[A-Za-z_][\w\[\] |.]*?=|=>|:=|=|:)\s*"""
    r"""(?:(?:SecretStr|str)\(\s*)?[rbu]?(["'])((?:(?!\1)[^\n]){1,200})\1""",
    re.I,
)
# .env style: NAME=value
ENV_ASSIGN = r"[A-Z0-9_]*" + WORDS.upper() + r"=([^\s#\"'>|;&]+)"
ENV_LINE = re.compile(r"^[ \t]*(?:export[ \t]+|ENV[ \t]+)?" + ENV_ASSIGN, re.M)
# echo NAME=value >> .env
ECHOED = re.compile(r"(?<![A-Za-z0-9_])" + ENV_ASSIGN)
CONFIG_LINE = re.compile(
    r"^[ \t\-]*[\w.\-]*" + WORDS + r"[ \t]*[:=][ \t]*([^\s#\"'\[{]+)[ \t]*(?:#.*)?$",
    re.I | re.M,
)
SQL_PASSWORD = re.compile(r"""IDENTIFIED\s+(?:WITH\s+\w+\s+)?BY\s+(["'])([^"'\n]+)\1""", re.I)
URL_PASSWORD = re.compile(r"\b[a-z][a-z0-9+.\-]*://[^\s:/@\"']*:([^\s/@\"']+)@", re.I)

PLACEHOLDER_SHAPE = re.compile(
    r"\$.*|<[^>]*>|\{.*\}|%\w*%?|%\(\w+\)s|\*+|x{3,}|\.{2,}|\?|:\w+"
    r"|[A-Z][A-Z0-9]*(_[A-Z0-9]+)+",
)
PLACEHOLDER_WORDS = {
    "ollama", "changeme", "password", "secret", "token", "dummy", "test", "fake", "example",
    "placeholder", "none", "null", "true", "false", "str", "redacted", "not-needed",
}  # fmt: skip
PLACEHOLDER_PARTS = (
    "your_", "your-", "example", "placeholder", "changeme", "change-me", "change_me",
    "replace_me", "replace-me", "dummy", "fake", "redacted",
)  # fmt: skip


def is_placeholder(value):
    value = value.strip().rstrip(",;")
    low = value.lower()
    return (
        len(value) < 3
        or bool(PLACEHOLDER_SHAPE.fullmatch(value))
        or low in PLACEHOLDER_WORDS
        or any(part in low for part in PLACEHOLDER_PARTS)
    )


def find_secret(text, path="", terminal=False):
    for label, pattern in TOKEN_PATTERNS:
        if re.search(pattern, text):
            return label
    for match in QUOTED.finditer(text):
        if not is_placeholder(match.group(2)):
            return "hard-coded password or secret"
    for match in SQL_PASSWORD.finditer(text):
        if not is_placeholder(match.group(2)):
            return "password in SQL"
    for match in URL_PASSWORD.finditer(text):
        if not is_placeholder(match.group(1)):
            return "password in a connection URL"
    unquoted = [ECHOED if terminal else ENV_LINE]
    if CONFIG_FILE.search(path):
        unquoted.append(CONFIG_LINE)
    for pattern in unquoted:
        for match in pattern.finditer(text):
            value = match.group(1)
            if "(" not in value and not is_placeholder(value):
                return "hard-coded password or secret"
    return None


def added_text(text):
    """For a patch, keep only added lines so that removing a secret is allowed."""
    if "*** Begin Patch" not in text and not re.search(r"^@@", text, re.M):
        return text
    return "\n".join(
        line[1:] for line in text.splitlines() if line[:1] == "+" and line[:3] != "+++"
    )


def contents(value, path=""):
    """Yield (text, target path) for every piece of content being written."""
    if isinstance(value, str):
        patched = re.findall(r"^\*\*\* (?:Add|Update) File: (.+)$", value, re.M)
        yield added_text(value), path or next((p.strip() for p in patched), "")
    elif isinstance(value, dict):
        path = next((value[k] for k in PATH_KEYS if isinstance(value.get(k), str)), path)
        for key, item in value.items():
            if key.lower() not in SKIP_KEYS:
                yield from contents(item, path)
    elif isinstance(value, list):
        for item in value:
            yield from contents(item, path)


def check(tool, args):
    name = tool.lower()
    terminal = not (any(hint in name for hint in WRITE_HINTS) and "terminal" not in name)
    if not terminal:
        pieces = contents(args)
    else:
        # Terminal commands that write a file (redirect, tee, Set-Content, ...).
        writer = re.compile(r">|\btee\b|\b(set-content|add-content|out-file)\b", re.I)
        pieces = ((c, ".env" if ".env" in c else "") for c in commands_in(tool, args)
                  if writer.search(c))  # fmt: skip
    for text, path in pieces:
        label = find_secret(text, path, terminal)
        if label:
            return (
                f"the content looks like it contains a {label}. Read it from an environment "
                "variable or .env, and leave only an empty value or placeholder in files."
            )
    return None


if __name__ == "__main__":
    run_guard("secret-guard", check)

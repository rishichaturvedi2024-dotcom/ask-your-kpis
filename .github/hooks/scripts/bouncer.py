"""PreToolUse: deny destructive terminal commands (bash, PowerShell and cmd spellings)."""

import re

from common import run_guard
from shell import base_name, commands_in, join_continuations, segments

SQL_CLIENT = re.compile(r"\b(mysql|mariadb|mysqlsh|psql|sqlite3|sqlcmd|invoke-sqlcmd)\b")
# PowerShell accepts any unambiguous prefix of -Recurse.
PS_RECURSE = r"(?<!\S)-r(e(c(u(r(se?)?)?)?)?)?(?=$|\s|:)(?!:\s*\$false)"
DELETERS = {"rm", "ri", "remove-item", "rmdir", "rd", "del", "erase"}

PATTERNS = [
    (r"(?<![\w\-])(remove-item|ri|rmdir|rd|del|erase|rm)(?![\w\-])[^\n;|&]*" + PS_RECURSE,
     "recursive delete"),
    (r"(?<![\w\-])(rmdir|rd|del|erase)(?![\w\-])[^\n;|&]*(?<!\S)/s\b", "recursive delete"),
    (r"(?<![\w\-])(get-childitem|gci|ls|dir)(?![\w\-])[^\n;]*" + PS_RECURSE
     + r"[^\n;]*\|[^\n;]*(?<![\w\-])(remove-item|ri|rm|del)(?![\w\-])", "recursive delete"),
    (r"\bfind\b[^\n;|]*\s(-delete\b|-exec(dir)?\s+rm\b)", "recursive delete"),
    (r"\bxargs\b[^\n;|]*\brm\b", "bulk delete"),
    (r"shutil\.rmtree|\brimraf\b|rmsync\([^)]*recursive|\]::delete\([^)]*\$true",
     "recursive delete"),
    (r"\.delete\(\s*\$true\s*\)", "recursive delete"),
    (r"\bdrop\s+(temporary\s+)?(table|database|schema|view|index|user|role|trigger|procedure"
     r"|function|column|event)\b", "DROP statement"),
    (r"\btruncate\s+table\b|\bmysqladmin\b[^\n;|]*\bdrop\b", "TRUNCATE or database drop"),
    (r"(powershell|pwsh)(\.exe)?\b[^\n;|]*\s-(e|ec|enc|encodedcommand)\s",
     "encoded command that cannot be inspected"),
]  # fmt: skip


def recursive_rm(tokens):
    for i, token in enumerate(tokens):
        if base_name(token.lstrip("\\")) in DELETERS:
            rest = tokens[i + 1 :]
            if base_name(token.lstrip("\\")) == "rm" and any(
                t == "--recursive" or re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*", t) for t in rest
            ):
                return True
    return False


def git_problem(tokens):
    for i, token in enumerate(tokens):
        if base_name(token) != "git":
            continue
        rest = tokens[i + 1 :]
        if "push" in rest:
            flags = rest[rest.index("push") + 1 :]
            if any(
                f.startswith(("--force", "--mirror", "--delete"))
                or re.fullmatch(r"-[a-zA-Z]*[fd][a-zA-Z]*", f)
                or f.startswith(("+", ":"))
                for f in flags
            ):
                return "force push or remote delete"
        if "reset" in rest and any(f.startswith("--h") for f in rest[rest.index("reset") :]):
            return "git reset --hard"
        if "clean" in rest and any(
            f == "--force" or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", f)
            for f in rest[rest.index("clean") :]
        ):
            return "git clean, which deletes untracked files"
    return None


def problem(command):
    text = join_continuations(command).lower()
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"[\"']", "", text)
    for pattern, label in PATTERNS:
        if re.search(pattern, text):
            return label
    if SQL_CLIENT.search(text) and re.search(r"\btruncate\s+[`\w]", text):
        return "TRUNCATE statement"
    for tokens, _ in segments(command):
        # Look inside quoted sub-commands such as bash -c "..."
        words = [word for token in tokens for word in token.split()]
        for candidate in (tokens, words):
            if recursive_rm(candidate):
                return "recursive delete"
            found = git_problem(candidate)
            if found:
                return found
    return None


def check(tool, args):
    for command in commands_in(tool, args):
        found = problem(command)
        if found:
            return (
                f"blocked a destructive command ({found}). "
                "Ask the user to run it themselves if it is really needed."
            )
    return None


if __name__ == "__main__":
    run_guard("bouncer", check)

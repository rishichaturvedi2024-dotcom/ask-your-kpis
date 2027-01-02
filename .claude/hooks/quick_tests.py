"""Claude Code, Stop: run the quick tests when code has uncommitted changes.

Exit code 2 sends Claude back once, with the failures. The slow question sets run in CI.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLOW = ("tests/backend/test_rules.py", "tests/backend/test_embedded.py")


def run(command, folder=ROOT):
    return subprocess.Popen(  # noqa: S603 - fixed commands
        command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )  # fmt: skip


def changed(*folders):
    status = run(["git", "status", "--porcelain", "--", *folders])
    return bool(status.communicate()[0].strip()) and status.returncode == 0


def checks():
    python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and changed("backend", "db", "tests"):
        skipped = [f"--ignore={path}" for path in SLOW]
        yield "Python tests", run([str(python), "-m", "pytest", *skipped])
    npm = shutil.which("npm")
    if npm and (ROOT / "frontend/node_modules").is_dir() and changed("frontend/src"):
        yield "Page tests", run([npm, "test"], ROOT / "frontend")


def main():
    try:
        again = json.load(sys.stdin).get("stop_hook_active")
    except (ValueError, AttributeError):
        again = False
    if again:  # it was sent back once already, so let it stop and explain
        return 0
    failed = []
    for name, process in list(checks()):
        output = process.communicate()[0]
        if process.returncode:
            failed.append(f"{name} failed:\n" + "\n".join(output.splitlines()[-25:])[-2500:])
    if failed:
        sys.stderr.buffer.write("\n\n".join(failed).encode("utf-8", "replace"))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

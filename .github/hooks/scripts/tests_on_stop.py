"""Stop: run the tests and send the agent back once if they fail.

KPI_TEST_CMD (a JSON list) replaces the test command, for the selftest.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

from common import PROJECT_ROOT, emit, log, read_payload

NO_TESTS_COLLECTED = 5
TAIL_LINES = 25
TAIL_CHARS = 2000
TIMEOUT = int(os.environ.get("KPI_TEST_TIMEOUT") or 540)


def candidates():
    override = os.environ.get("KPI_TEST_CMD")
    if override:
        return [json.loads(override)]
    found = []
    if shutil.which("uv"):
        found.append(["uv", "run", "pytest"])
    venv = PROJECT_ROOT / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists():  # uv can be installed but not on the hook's PATH
        found.append([str(python), "-m", "pytest"])
    elif importlib.util.find_spec("pytest"):
        found.append([sys.executable, "-m", "pytest"])
    return found


def run_tests():
    """Return (exit code, output tail), or (None, why) when nothing could be run."""
    for command in candidates():
        with tempfile.TemporaryFile() as output:
            try:
                process = subprocess.Popen(  # noqa: S603 - fixed test command
                    command,
                    cwd=PROJECT_ROOT,
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                )
            except OSError:
                continue
            try:
                code = process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                if os.name == "nt":  # also stop pytest started by uv
                    subprocess.run(  # noqa: S603
                        ["taskkill", "/T", "/F", "/PID", str(process.pid)],  # noqa: S607
                        capture_output=True,
                        check=False,
                    )
                process.kill()
                return None, f"the tests did not finish within {TIMEOUT} seconds"
            output.seek(0)
            text = output.read().decode("utf-8", errors="replace")
        return code, "\n".join(text.strip().splitlines()[-TAIL_LINES:])[-TAIL_CHARS:]
    return None, "no test runner found (no uv, .venv or pytest)"


def main():
    decision, result = "allow", {}
    try:
        payload = read_payload()
        if payload is None:
            decision = "skip-bad-input"
        elif payload.get("stop_hook_active") or payload.get("stopHookActive"):
            decision = "skip-already-blocked"
        else:
            code, tail = run_tests()
            if code is None:
                decision, result = "skip", {"systemMessage": f"tests-on-stop: {tail}."}
            elif code == NO_TESTS_COLLECTED:
                decision = "no-tests"
            elif code != 0:
                decision = "block"
                reason = f"Tests failed (exit {code}). Fix them before stopping.\n{tail}"
                block = {"decision": "block", "reason": reason}
                # Top level: Copilot harness. Nested: VS Code Local harness.
                result = {**block, "hookSpecificOutput": {"hookEventName": "Stop", **block}}
    except Exception as error:  # noqa: BLE001 - never trap the agent on a hook bug
        decision = "error"
        result = {"systemMessage": f"tests-on-stop could not run ({type(error).__name__})."}
    log("tests-on-stop", decision)
    emit(result)


if __name__ == "__main__":
    main()

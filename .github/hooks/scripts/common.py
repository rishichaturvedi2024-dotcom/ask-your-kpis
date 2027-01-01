"""Shared plumbing for the hooks: read input, answer, log. Standard library only."""

import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = HOOKS_DIR.parents[1]
LOG_FILE = HOOKS_DIR / "hooks.log"


def read_payload():
    """Return the hook input as a dict, or None when it is not a JSON object."""
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (ValueError, OSError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


def tool_call(payload):
    """Return (tool name, tool input dict) for either VS Code hook format."""
    name = payload.get("tool_name") or payload.get("toolName") or ""
    args = payload.get("tool_input", payload.get("toolArgs"))
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {"input": args}
    return str(name), args if isinstance(args, dict) else {"input": args}


def log(hook, decision, tool=""):
    """Append one line. Never pass tool input here."""
    safe = re.sub(r"[^A-Za-z0-9_.\-]", "?", str(tool))[:80] or "-"
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {hook} {decision} {safe}\n")
    except OSError:
        pass


def emit(data):
    sys.stdout.write(json.dumps(data))


def deny(reason):
    # Nested form: VS Code Local harness. Top-level form: Copilot harness.
    decision = {"permissionDecision": "deny", "permissionDecisionReason": reason}
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", **decision}, **decision})


def run_guard(hook, check):
    """Run check(tool_name, tool_input) -> reason or None. Fails closed, always exits 0."""
    tool = ""
    try:
        payload = read_payload()
        if payload is None:
            reason = "hook input was not a JSON object, so the call could not be checked"
        else:
            tool, args = tool_call(payload)
            reason = check(tool, args)
    except Exception as error:  # noqa: BLE001 - a guard must never end in a traceback
        reason = f"the guard failed ({type(error).__name__}), so the call could not be checked"
    log(hook, "deny" if reason else "allow", tool)
    if reason:
        deny(f"{hook}: {reason}")
    else:
        emit({})

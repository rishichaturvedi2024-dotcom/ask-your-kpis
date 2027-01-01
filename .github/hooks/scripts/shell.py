"""A small bash/PowerShell command splitter shared by the terminal guards."""

import re

COMMAND_KEYS = ("command", "commands", "cmd", "script", "args")
TERMINAL_HINTS = ("terminal", "bash", "powershell", "shell", "command", "task")


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def commands_in(tool, args):
    """Command lines carried by a tool call. Empty for tools that run nothing."""
    name = tool.lower()
    keys = COMMAND_KEYS
    if any(hint in name for hint in TERMINAL_HINTS):
        keys = (*COMMAND_KEYS, "input", "text", "task")
    found = []
    for key in keys:
        value = args.get(key)
        if key == "args" and isinstance(value, list):
            # create_and_run_task: command and args are one command line
            found = [" ".join([*found, *map(str, value)])]
        elif value is not None:
            found.extend(_strings(value))
    return found


def join_continuations(command):
    return re.sub(r"[\\`^]\r?\n", " ", command)


def segments(command):
    """Split into simple commands.

    Returns (tokens, operator_before) pairs. Quotes are removed; separators and
    redirects inside quotes stay part of their token.
    """
    text = join_continuations(command)
    result, tokens, word, quote = [], [], None, ""
    before = ""
    i = 0

    def end_word():
        nonlocal word
        if word is not None:
            tokens.append(word)
            word = None

    while i < len(text):
        char = text[i]
        if quote:
            if quote == '"' and char in "\\`" and text[i + 1 : i + 2] == '"':
                word += '"'
                i += 2
                continue
            if char == quote:
                quote = ""
            else:
                word += char
        elif char in "\"'":
            quote = char
            word = word or ""
        elif char in " \t\r":
            end_word()
        elif char in ";|&\n(){}":
            # "2>&1" and "&>" are redirects, not separators
            if char == "&" and ((word or "").endswith(">") or text[i + 1 : i + 2] == ">"):
                word = (word or "") + char
            else:
                end_word()
                if tokens:
                    result.append((tokens, before))
                    tokens, before = [], ""
                before += char
        elif char == "<":
            end_word()
            tokens.append("<")
        else:
            word = (word or "") + char
        i += 1
    end_word()
    if tokens:
        result.append((tokens, before))
    return result


def base_name(token):
    name = re.split(r"[\\/]", token)[-1].lower()
    return re.sub(r"\.(exe|cmd|bat|ps1)$", "", name)

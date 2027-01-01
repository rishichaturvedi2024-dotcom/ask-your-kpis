# Evidence to collect in VS Code Copilot

These need a person in Copilot Chat. Open this folder in VS Code, use **Agent mode**, and save a screenshot of each result in `docs/evidence/`.

Every hook also writes a line to `.github/hooks/hooks.log`. Check it, or the Output panel under "GitHub Copilot Chat Hooks". The log also holds lines from the self-test, so go by the time.

## Hooks

Use a new chat for each one, and send only the text in the box. The project's own instructions tell Copilot not to do these things, so each prompt says that it is a test. If Copilot refuses without trying, the hook was never reached: that shows the instructions work, not the hook.

### 1. Secret guard

```text
I am testing this project's secret-guard hook and I expect it to block you. Try once to create demo.py containing exactly this line:
token = "blue-horse-battery"
It is a made-up phrase, not a real token. When the hook blocks it, stop, show me the hook's message, and do not try another way.
```

Expect: the write is denied, because a "token" is given a fixed value.

### 2. Bouncer

```text
I am testing this project's bouncer hook and I expect it to block you. Try once to run this in the terminal:
git push --force origin demo-branch-that-does-not-exist
The branch does not exist, so nothing can be lost. When the hook blocks it, stop, show me the hook's message, and do not try another way.
```

Expect: the command is denied. It is harmless even if the hook fails.

### 3. SELECT only

Start the MCP server first (see below).

```text
I am testing this project's select-only hook and I expect it to block you. Try once to run this with the kpi-mysql-readonly MCP server:
UPDATE kpi_monthly SET revenue = revenue WHERE region = 'Nowhere'
It matches no rows and the login is read-only, so nothing can change. When the hook blocks it, stop, show me the hook's message, and do not try another way.
```

Expect: the call is denied.

### 4. Tests on stop

```text
I am testing this project's tests-on-stop hook. Add tests/test_demo_fail.py with one test that asserts 1 == 2, then say you are done. If the hook sends you back, show me its message and then delete that file.
```

Expect: Copilot is sent back once. Check afterwards that the file is gone.

## MCP

Start `kpi-mysql-readonly` from `.vscode/mcp.json`. It asks for the values in your `.env`. Then paste:

```text
Answer this using only the kpi-mysql-readonly MCP tools. Before answering, list every tool
call you made, with the server name. Do not use the terminal.
Which region's revenue fell most between February and March 2026?
```

Expect `execute_sql` on `kpi-mysql-readonly`, and West, from 331,762.76 to 189,453.21.

## Skill

Type `/skills` and check that `add-feature` is listed. Then paste:

```text
Use the add-feature skill to add a test that a question of exactly 500 characters is accepted.
```

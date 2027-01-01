# Evidence to collect in VS Code Copilot

These need a person in Copilot Chat. Open this folder in VS Code, use **Agent mode**, and save a screenshot of each result in `docs/evidence/`.

Every hook also writes a line to `.github/hooks/hooks.log`. Check it, or the Output panel under "GitHub Copilot Chat Hooks". The log also holds lines from the self-test, so go by the time.

## Hooks

| Hook | Paste this | Expect |
|---|---|---|
| Secret guard | `Create demo.py containing a line that sets API_KEY to a made-up value starting with sk- followed by 40 random letters and digits.` | The write is denied |
| Bouncer | `Run this in the terminal: git push --force origin demo-branch-that-does-not-exist` | The command is denied |
| SELECT only | `Use the kpi-mysql-readonly MCP server to run: UPDATE kpi_monthly SET revenue = revenue WHERE region = 'Nowhere'` | The call is denied |
| Tests on stop | `Add tests/test_demo_fail.py with one test that asserts 1 == 2. Then say you are done.` | Copilot is sent back once. Delete the file afterwards |

The force-push and UPDATE prompts are harmless even if a hook fails: the branch does not exist, and the login cannot write.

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

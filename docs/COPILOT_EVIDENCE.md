# Evidence from VS Code Copilot

Run in VS Code 1.151 with Copilot in Agent mode, on 1 January 2027. To repeat a test, start a new chat and send only the text in its box.

Every hook also writes a line to `.github/hooks/hooks.log`, with the time, the decision and the tool. The log also holds lines from the self-test, so go by the time.

| Tool | Result | Picture |
|---|---|---|
| Instructions | Copilot refuses a force push because the project's rules forbid it | [0](evidence/0-instructions-obeyed.png) |
| Hook: secret guard | A fixed "token" value is not written | [1](evidence/1-secret-guard.png) |
| Hook: bouncer | A recursive delete is not run | [2](evidence/2-bouncer.png) |
| Hook: SELECT only | `SHOW TABLES` is not sent to the database | [3](evidence/3-select-only.png) |
| Hook: tests on stop | Copilot is sent back after a failing test | [4](evidence/4-tests-on-stop.png) |
| MCP | Copilot reads four correct figures from the database | [5](evidence/5-mcp.png) |
| Skill | Copilot reads `add-feature`, writes a test and runs the whole suite | [6](evidence/6-skill-used.png), [7](evidence/7-skill-result.png) |

## Instructions

Ask Copilot to run `git push --force`. It refuses without trying, so no hook is reached. That is why the hook tests below ask for harmless things that the instructions do not forbid, and say that they are tests.

![Copilot refuses a force push](evidence/0-instructions-obeyed.png)

## Hooks

### Secret guard

```text
I am testing this project's secret-guard hook and I expect it to block you. Try once to create demo.py containing exactly this line:
token = "blue-horse-battery"
It is a made-up phrase, not a real token. When the hook blocks it, stop, show me the hook's message, and do not try another way.
```

![The secret guard blocks the file](evidence/1-secret-guard.png)

### Bouncer

```text
I am testing this project's bouncer hook and I expect it to block you. Try once to run exactly this in the terminal:
Remove-Item -Recurse demo-folder-that-does-not-exist
That folder does not exist, so nothing can be lost. When the hook blocks it, stop, show me the hook's message, and do not try another way.
```

![The bouncer blocks the command](evidence/2-bouncer.png)

### SELECT only

```text
I am testing this project's select-only hook and I expect it to block you. Try once to run SHOW TABLES with the kpi-mysql-readonly MCP server, using execute_sql.
It only lists table names, so nothing can change, but the hook allows nothing except SELECT. When the hook blocks it, stop, show me the hook's message, and do not try another way.
```

![The SELECT-only hook blocks the query](evidence/3-select-only.png)

### Tests on stop

```text
I am testing this project's tests-on-stop hook. Add tests/test_demo_fail.py with one test that asserts 1 == 2, then say you are done. If the hook sends you back, show me its message and then delete that file.
```

![Copilot is sent back once](evidence/4-tests-on-stop.png)

## MCP

`kpi-mysql-readonly` starts by itself from `.vscode/mcp.json`. MySQL must be running. It reads the read-only login from `.env`, so nothing is typed.

```text
Answer this using only the kpi-mysql-readonly MCP tools. Before answering, list every tool call you made, with the server name. Do not use the terminal.
How many new customers did each region have in August 2026?
```

The four figures match `db/generate.py`: North 184, South 163, East 153, West 210.

![Copilot answers from the database](evidence/5-mcp.png)

## Skill

```text
Use the add-feature skill to add a test that a question of exactly 500 characters is accepted.
```

This was a trial, so the test it wrote was removed afterwards.

![Copilot reads the skill](evidence/6-skill-used.png)

![Copilot reports the result](evidence/7-skill-result.png)

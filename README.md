# Ask Your KPIs

Ask why a number moved. Get the number, a comparison, and a hypothesis that is clearly marked as one.

> "Why did revenue drop in March?"

The model writes the query and suggests a reason. **Code calculates every number**, and a hypothesis that cites a number missing from the facts is thrown away.

A switch changes whose numbers you ask about:

| | Made-up company (default) | Real shop |
|---|---|---|
| Months | January 2025 to December 2026 | January 2010 to November 2011 |
| Regions | North, South, East, West | UK, Europe, Rest of World |
| Measures | Revenue, orders, marketing spend, refunds, and new, active and churned customers | Revenue, orders, active customers and refunds, in pounds |
| Source | `db/generate.py`, with a fixed seed | Monthly totals from [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) by Daqing Chen, UCI, CC BY 4.0. [How they were made](specs/001-ask-your-kpis/data-model.md) |

![The answer screen: revenue fell 14.2% in March 2026, almost all of it in West, with the change printed under every month of the graph and the hypothesis in a dashed frame](docs/screenshot.png)

A real answer from the default model, on the sample data.

**Try it online, free: [ask-your-kpis.vercel.app](https://ask-your-kpis.vercel.app).** The online copy has no AI model. Fixed rules read the question and write the guess, because running a model there costs money. The SQL check, the calculations and the page are the same. For the AI model, run it on your computer.

## Run it

You need Windows, [Node 24](https://nodejs.org), and these three, which `winget` can install:

```powershell
winget install astral-sh.uv
winget install Oracle.MySQL
winget install Ollama.Ollama
```

Open a new terminal in this folder, then:

```powershell
ollama pull qwen2.5-coder:7b     # about 4.7 GB, once
.\scripts\run.ps1
```

Keep the Ollama app open. The first answer can take over a minute while the model loads, then most take 15 to 45 seconds on a laptop.

If PowerShell refuses to run the script, use `powershell -ExecutionPolicy Bypass -File scripts\run.ps1`.

Open http://localhost:8000. The first run creates `.env` with random passwords, a private MySQL in `mysql-data`, and the data. It adds no Windows service. `.\scripts\db.ps1 stop` stops MySQL.

## How it works

1. The model turns the question into one `SELECT`.
2. `backend/sql_guard.py` parses it and allows only a plain `SELECT` on `kpi_monthly`, at most 200 rows.
3. MySQL runs it with a login that can only read that table, for at most 3 seconds.
4. Code checks the result against its own query, then calculates the change, the split by region and how the other measures moved.
5. The model writes a hypothesis from those facts, and code checks every number in it.
6. The model proposes one follow-up, and code words it so it matches its SQL. It runs only if you click.

`backend/online.py` starts the online copy. It uses rules in place of the model and a read-only SQLite copy of the same data in place of MySQL. The real shop's totals are read from such a copy in both, so the MySQL login needs no new rights. `deploy/vercel/` holds the few files the host needs.

## Settings

They live in `.env`, which is never committed.

| Setting | Default | What it does |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Any OpenAI-compatible provider |
| `LLM_API_KEY` | `ollama` | The provider's key. Ollama ignores it |
| `LLM_MODEL` | `qwen2.5-coder:7b` | The model |
| `LLM_MAX_TOKENS` | `700` | Most tokens per model call |
| `SESSION_REQUEST_LIMIT` | `30` | Most questions per session |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | `127.0.0.1`, `3306`, `ask_your_kpis` | The database |
| `DB_READER_USER`, `DB_READER_PASSWORD` | `kpi_reader`, random | The only login the app uses |
| `DB_ADMIN_*`, `DB_ROOT_*` | random passwords | Used only to set up and load the data |

With a hosted provider, your questions and the KPI figures leave your machine.

## Test it

```powershell
uv run pytest                                          # no model needed, works offline
uv run ruff check .
python .github/hooks/scripts/selftest.py               # the four hooks
cd frontend; npm test
uv run python -m tests.adversarial.live_questions      # ten questions to the real model
uv run python -m tests.accuracy.run exam               # 56 more, with a score; also practice, variety or seen
```

Tests that need MySQL skip themselves when it is not running.

## How the five course tools were used

| Tool | Where | Evidence |
|---|---|---|
| Spec Kit | `.specify/memory/constitution.md`, `specs/001-ask-your-kpis/` | One commit per stage in `git log` |
| Copilot setup | `.github/copilot-instructions.md`, `.github/prompts/`, `.vscode/settings.json` | [Copilot obeys them](docs/COPILOT_EVIDENCE.md#instructions) |
| Hooks | `.github/hooks/` | `selftest.py` output and [all four at work in Copilot](docs/COPILOT_EVIDENCE.md#hooks) |
| MCP | `.vscode/mcp.json`, server `kpi-mysql-readonly` | [Copilot answers from the database](docs/COPILOT_EVIDENCE.md#mcp) |
| Skill | `.github/skills/add-feature/` | [Copilot follows it](docs/COPILOT_EVIDENCE.md#skill) |

[docs/COPILOT_EVIDENCE.md](docs/COPILOT_EVIDENCE.md) has every prompt and screenshot. This project was built with Claude Code.

## Known limits

- It compares one month with one other month. It does not answer for weeks, quarters, whole years, runs of months or forecasts. It does not rank regions or compare two regions.
- Code rejects any number in a hypothesis that is not in the facts. Each number must belong to a region and a measure that its sentence names, and text about a third month is refused. Directions are read only in simple wording, such as "orders in West fell". A wrong claim in other wording can still get through: of 120 false guesses written to fool the checks, 13 still do. A correct hypothesis may be refused; the numbers still show.
- With the default model, the app got 93 of 100 questions right on 1 January 2027. Someone who had not seen our questions or rules wrote them, and each was asked once. All 32 that should be refused were. Three answers showed the wrong months, so check the months above the numbers. An earlier unseen set of 60, harder on purpose, scored 54, and three of its questions were answered when they should have been refused. The causes have since been fixed, and all these questions are now practice. That makes 93 the fair score, not the higher one you get by running them again. That test had few questions about a part of a measure, such as "wholesale orders". On 2 January the app showed the general total for 19 of 69 new questions it should have refused, and for 29 of 113 in a second set. The same words that protect the online copy now stop them before the model is asked. Other wording may still get through, so read the measure's name above the answer.
- The online copy, which has no AI model, got 136 of 160 new questions right on 2 January 2027 (85%). Someone who had not seen our questions or rules wrote them, and each was asked once. It refused 19 it could have answered. One answer was about the wrong measure, and three gave the general total for a question about a part of it. The fifth it was marked down for, the refund rate, is one it does know. An earlier round of 160 scored 88%, but a sceptical tester then found over 100 questions about parts of a measure, such as "orders before 10am", that got the general total. All of these are fixed and are now tests, so 85% is the last fair score.
- The real shop's data has no marketing spend and no new or lost customers, so those are refused. Many of its orders carry no customer number, so averages per customer are refused too. Its revenue is before refunds.
- One slip of the keyboard in a month, region or measure is corrected, or the app asks what you meant. A slip it does not notice can still give you another month, or all regions.
- The local model answers about one question at a time. Sixteen asked at once were all right, but the last took three minutes.

## More

- [Demo script](docs/DEMO.md), three minutes
- [The complete guide, explained simply](docs/PROJECT_GUIDE_ELI5.pdf), 64 pages
- [Design system](DESIGN.md)
- [PRD](prd.md)

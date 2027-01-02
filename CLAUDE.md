# Ask Your KPIs

Read `.github/copilot-instructions.md` first: it holds the stack, the layout and the "Never" list,
and all of it counts here too. `.specify/memory/constitution.md` outranks both files.

## Working with the owner
- Commits and pull requests show only the owner. Add no `Co-Authored-By` line and no mention of Claude.
- Work on a branch. Ask for a yes before every merge into `main`.
- Write short, simple messages. The owner is learning.
- Do the work instead of handing back commands.
- Spend no money and buy no credits.

## Check your work
- Use the `run-app` skill to start and try the app. Passing tests do not prove that it opens.
- All Python tests: `uv run pytest`. Page tests: `cd frontend; npm test`. Lint: `uv run ruff check .`
- Format only `backend` and `tests`. `ruff format .` rewrites the hook scripts.
- `.claude/hooks/quick_tests.py` runs the quick tests when you finish with uncommitted code changes.
- Never change a test only to make it pass. If a test was wrong, say so in the commit.

## Where things go wrong
- A wrong number is worse than a refusal. When a question is unclear, the app refuses.
- A new word in `backend/known_words.txt` must not narrow a question. "Online" in "online orders"
  does, so it stays out and the question is refused.
- Put every misread question in `tests/backend/` before you fix it. After that it is practice:
  only questions nobody has used yet give a fair score.
- The page and `backend/display.py` must round in the same way.
- Changing a guide or a test count: update `docs/guide/guide.html`. The PDF has its own source in the
  owner's `complete-guide` folder, outside the project. Change it there and run its `build.py`.

## Two data sets
- `backend/datasets.py` holds what differs between the made-up company and the real shop. Read the
  data set in use with `current()`. Never write a region, a measure or "$" into other code.
- The made-up data is the default. Only monthly totals of the real shop may enter the project.

## Online copy
- `backend/online.py` runs without an AI model, MySQL or a password, and must stay free.
- Steps to put it online are in `deploy/vercel/README.md`. A finished deployment is public at once.

# Research and decisions

| Decision | Why | Rejected |
|---|---|---|
| Parse SQL with sqlglot and allow only known-good shapes | A parser sees through comments, case and nesting | Keyword blocklists, which are easy to get around |
| Keep the read-only login as a second barrier | The guard may have a bug; the grant still holds | Trusting the guard alone |
| One OpenAI-compatible client | The same code reaches Ollama and most hosted providers by changing `.env` | One SDK per provider |
| Local `qwen2.5-coder:7b` by default | Free, no key, data stays on the machine, fits a 6 GB GPU | A hosted default, which needs an account |
| The query returns `period, segment, value` | One shape means one calculation path | Letting the model choose columns |
| Code supplies `drivers` | The model needs evidence, and code must own the numbers | Asking the model to write several queries at once |
| Store follow-ups on the server by id | The browser can never send SQL | Returning SQL for the browser to send back |
| Mark ratios with `kind: ratio` | Adding averages across regions gives a wrong total | Summing everything |

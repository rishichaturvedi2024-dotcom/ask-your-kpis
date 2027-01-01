# Database

Copy `.env.example` to `.env`, fill in the three database passwords, start MySQL 8.4,
then run from the repo root, in this order:

```
uv run python -m db.bootstrap
uv run python -m db.seed
```

Both are safe to rerun. `bootstrap` recreates the `kpi_admin` and `kpi_reader` logins;
`seed` replaces all rows.

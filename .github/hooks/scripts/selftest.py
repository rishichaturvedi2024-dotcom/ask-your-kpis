"""Feed allow and deny cases to every hook through a subprocess."""

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
failures = 0


def run(script, stdin, env=None):
    return subprocess.run(  # noqa: S603 - runs our own scripts
        [sys.executable, str(SCRIPTS / script)],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        env={**os.environ, **(env or {})},
        check=False,
    )


def report(ok, name):
    global failures
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}")


def guard(script, expect, name, tool, **tool_input):
    done = run(script, json.dumps({"tool_name": tool, "tool_input": tool_input}))
    try:
        out = json.loads(done.stdout)
        nested = out.get("hookSpecificOutput", {})
        denied = (
            nested.get("hookEventName") == "PreToolUse"
            and nested.get("permissionDecision") == "deny"
            and out.get("permissionDecision") == "deny"
        )
        ok = done.returncode == 0 and (denied if expect == "deny" else out == {})
    except ValueError:
        ok = False
    report(ok, f"{script} {expect}: {name}")


def secret_cases():
    # Fake values are assembled from pieces so that no scanner sees a secret here.
    value = "Zq9" + "!vT4" + "mLp2"
    key = "sk-" + "Ab1" * 10
    pem = "-----BEGIN " + "RSA PRIVATE" + " KEY-----"
    example = (SCRIPTS.parents[2] / ".env.example").read_text(encoding="utf-8")
    deny = [
        ("python password", "create_file", {"content": f'password = "{value}"'}),
        ("typed default", "create_file", {"content": f'db_password: str = "{value}"'}),
        ("json token", "create_file", {"content": f'{{"auth_token": "{value}"}}'}),
        ("env line", "create_file", {"filePath": ".env", "content": f"DB_ROOT_PASSWORD={value}"}),
        ("yaml", "create_file", {"filePath": "a.yml", "content": f"  password: {value}"}),
        ("api key", "replace_string_in_file", {"newString": f"key = {key}"}),
        ("private key", "create_file", {"content": pem}),
        ("aws key", "insert_edit_into_file", {"code": "AK" + "IA" + "Q" * 16}),
        ("github token", "create", {"file_text": "gh" + "p_" + "a1" * 18}),
        ("url password", "create_file", {"content": f"mysql://u:{value}@localhost/db"}),
        ("sql password", "create_file", {"content": f"CREATE USER a IDENTIFIED BY '{value}'"}),
        ("patch", "apply_patch",
         {"input": f'*** Begin Patch\n*** Add File: a.py\n+secret = "{value}"\n*** End Patch'}),
        ("multi replace", "multi_replace_string_in_file",
         {"replacements": [{"newString": f"api_key='{value}'"}]}),
        ("terminal redirect", "run_in_terminal",
         {"command": f"echo DB_ADMIN_PASSWORD={value} >> .env"}),
    ]  # fmt: skip
    allow = [
        (".env.example", "create_file", {"filePath": ".env.example", "content": example}),
        ("empty value", "create_file", {"content": 'password = ""'}),
        ("from env", "create_file", {"content": 'password = os.environ["DB_READER_PASSWORD"]'}),
        ("from settings", "create_file", {"content": "password=settings.db_reader_password,"}),
        ("placeholder", "create_file", {"content": 'api_key = "<your-key>"'}),
        ("ollama", "create_file", {"content": 'LLM_API_KEY = "ollama"'}),
        ("input variable", "create_file", {"content": '"MYSQL_PASSWORD": "${input:db_password}"'}),
        ("max tokens", "create_file", {"content": 'LLM_MAX_TOKENS=700\nmax_tokens = "700"'}),
        ("removing a secret", "replace_string_in_file",
         {"oldString": f'password = "{value}"', "newString": 'password = ""'}),
        ("patch removal", "apply_patch",
         {"input": f'*** Begin Patch\n@@\n-secret = "{value}"\n+secret = ""\n*** End Patch'}),
        ("reading", "read_file", {"filePath": ".env"}),
    ]  # fmt: skip
    for expect, cases in (("deny", deny), ("allow", allow)):
        for name, tool, tool_input in cases:
            guard("secret_guard.py", expect, name, tool, **tool_input)


def bouncer_cases():
    deny = [
        "rm -rf build", "rm -fr /tmp/x", "rm -f -r dist", "rm --recursive a", "sudo rm -R a",
        "/bin/rm -rf a", "bash -c 'rm -rf a'", "Remove-Item -Recurse -Force .\\db",
        "remove-item .\\db -r", "ri -rec x", "rm -Recurse x", "del /s /q *.py",
        "rmdir /S /Q build", "Get-ChildItem . -Recurse | Remove-Item", "find . -delete",
        "find . -name x -exec rm {} ;", "python -c \"import shutil; shutil.rmtree('a')\"",
        "git push --force", "git push -f origin main", "git push origin +main",
        "git push --force-with-lease", "git -C . push --force", "git reset --hard HEAD~1",
        "git -c a=b reset --hard", "git clean -fdx", "mysql -e 'DROP TABLE kpi_monthly'",
        "echo 'drop/**/database x' | mysql", "mysql -e 'truncate kpi_monthly'",
        "cd a && rm -rf b", "Remove-Item `\n  -Recurse x", "powershell -enc aQBlAHgA",
    ]  # fmt: skip
    allow = [
        "rm notes.txt", "Remove-Item .\\a.tmp -Force", "git push origin main",
        "git push -u origin feature", "git reset HEAD a.py", "git status; git log -p",
        "docker run --rm -it python:3.13", "npm run build", "uv run pytest -r a",
        "python db/bootstrap.py", "python db/seed.py", "grep -r password docs",
        "ls -R", "Get-ChildItem -Recurse",
    ]  # fmt: skip
    for expect, cases in (("deny", deny), ("allow", allow)):
        for command in cases:
            guard("bouncer.py", expect, repr(command), "run_in_terminal", command=command)


def select_cases():
    deny_sql = [
        "DELETE FROM kpi_monthly", "update kpi_monthly set a=1", "drop table x",
        "SELECT 1; DROP TABLE x", "select 1;delete from x", "/* hi */ DELETE FROM x",
        "-- SELECT\nDELETE FROM x", "SELECT 1 /*! ; DROP TABLE x */", "/*!50000 DROP TABLE x */",
        "select * from t into outfile '/tmp/a'", "SELECT a INTO @v FROM t",
        "select * from t for update", "SELECT * FROM t FOR/**/UPDATE",
        "select * from t lock in share mode", "select * from t for share",
        "SELECT load_file('/etc/passwd')", "select sleep(10)", "SET autocommit=0", "SHOW TABLES",
        "WITH a AS (SELECT 1) DELETE FROM t", "SELECT 'x", "SELECT 1--1; DROP TABLE x",
        "REPLACE INTO t VALUES (1)",
    ]  # fmt: skip
    allow_sql = [
        "SELECT * FROM kpi_monthly", "select month, sum(revenue) from kpi_monthly group by month;",
        "  -- revenue\n SELECT 1", "SELECT 'delete; drop' AS note", "SELECT `update` FROM t",
        "SELECT REPLACE(region,'a','b') FROM kpi_monthly", "(SELECT 1) UNION (SELECT 2)",
        "WITH m AS (SELECT 1) SELECT * FROM m", "SELECT updated_at FROM t # comment",
    ]  # fmt: skip
    deny_cmd = [
        "mysql -u kpi_reader -e 'delete from kpi_monthly'", 'mysql -e"drop table x" db',
        "mysql -Be 'insert into t values (1)'", "mysql --execute='select 1; delete from t'",
        "MYSQL -e 'update t set a=1'", "mysql -u root -p", "mysql db < dump.sql",
        "Get-Content x.sql | mysql db", "echo 'delete from t' | mysql db",
        "mysql db <<EOF\ndelete from t;\nEOF", "bash -c \"mysql -e 'delete from t'\"",
        "docker exec -i db mysql -e 'delete from t'",
        "& 'C:\\Program Files\\MySQL\\bin\\mysql.exe' -e 'delete from t'",
        "mysql -e 'select * from t into outfile \"a\"'", "mysql -e 'select 1 for update'",
        "mysqladmin -u root drop x", 'mysql -e "$SQL"', "cd x && mariadb -e 'alter table t'",
        "python -c \"import pymysql; c.execute('delete from t')\"",
    ]  # fmt: skip
    allow_cmd = [
        "python db/bootstrap.py", "python db/seed.py", "uv run python db/seed.py",
        "python db\\bootstrap.py", "mysql -u kpi_reader -p -e 'select * from kpi_monthly'",
        "mysql --version", "mysqladmin ping", "Get-Service mysql*", "Start-Service MySQL80",
        "pip install pymysql", "grep -r mysql db", "docker compose up -d mysql",
    ]  # fmt: skip
    for expect, cases in (("deny", deny_sql), ("allow", allow_sql)):
        for sql in cases:
            guard("select_only.py", expect, f"sql {sql!r}", "mcp_kpi-mysql-rea_execute_sql",
                  sql=sql)  # fmt: skip
    for expect, cases in (("deny", deny_cmd), ("allow", allow_cmd)):
        for command in cases:
            guard("select_only.py", expect, repr(command), "run_in_terminal", command=command)
    guard("select_only.py", "deny", "query plan tool", "get_query_plan",
          sql_statement="delete from t")  # fmt: skip
    guard("select_only.py", "allow", "list tables", "mcp_kpi-mysql_list_tables", table_names="")
    guard("select_only.py", "allow", "code search", "grep_search", query="delete from")


def malformed_cases():
    for script in ("secret_guard.py", "bouncer.py", "select_only.py", "tests_on_stop.py"):
        for label, stdin in (("not json", "{oops"), ("empty", ""), ("a list", "[1]")):
            done = run(script, stdin)
            try:
                out = json.loads(done.stdout)
                ok = done.returncode == 0 and "Traceback" not in done.stderr
                if script != "tests_on_stop.py":
                    ok = ok and out.get("permissionDecision") == "deny"
                else:
                    ok = ok and "decision" not in out
            except ValueError:
                ok = False
            report(ok, f"{script} malformed input: {label}")


def stop_cases():
    def python(code):
        return json.dumps([sys.executable, "-c", code])

    failing = python("print('assert 1 == 2'); raise SystemExit(1)")
    cases = [
        ("passing tests", python("pass"), False, False),
        ("failing tests block", failing, False, True),
        ("collection error blocks", python("raise SystemExit(2)"), False, True),
        ("no tests collected", python("raise SystemExit(5)"), False, False),
        ("stop_hook_active", failing, True, False),
        ("runner missing", json.dumps(["no-such-test-runner-xyz"]), False, False),
        ("bad override", "{not json", False, False),
    ]
    for name, command, active, blocked in cases:
        done = run(
            "tests_on_stop.py",
            json.dumps({"hook_event_name": "Stop", "stop_hook_active": active}),
            {"KPI_TEST_CMD": command},
        )
        try:
            out = json.loads(done.stdout)
            ok = done.returncode == 0 and (out.get("decision") == "block") == blocked
            if name == "failing tests block":
                ok = ok and "assert 1 == 2" in out["reason"]
        except (ValueError, KeyError):
            ok = False
        report(ok, f"tests_on_stop.py: {name}")


def main():
    secret_cases()
    bouncer_cases()
    select_cases()
    malformed_cases()
    stop_cases()
    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

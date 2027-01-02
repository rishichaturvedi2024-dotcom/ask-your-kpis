"""Decides whether model-written SQL may run, and returns the exact text that will.

Everything is an allowlist: a syntax node, argument, function or column that is not listed
here is refused. The SQL that runs is rendered from the checked tree, never the raw text.
"""

import logging
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.tokens import TokenType

from backend.contracts import MEASURES, Kind, Unit
from backend.datasets import current
from backend.errors import Rejected, UnsafeSql
from backend.metric import Metric, check_label, read_metric

TABLE = "kpi_monthly"
COLUMNS = frozenset({"month", "region", *MEASURES})
MAX_ROWS = 200
MAX_SQL_CHARS = 4000
MAX_JOINS = 2

# sqlglot warns about odd SQL by logging the SQL itself.
logging.getLogger("sqlglot").setLevel(logging.CRITICAL)

_ANY = None
# Node type: the arguments it may carry. _ANY means its children are checked on their own.
_ALLOWED: dict[type[exp.Expression], frozenset[str] | None] = {
    # Structure
    exp.Select: frozenset(
        "with_ expressions from_ joins where group having order limit offset distinct".split()
    ),
    exp.With: frozenset({"expressions"}),
    exp.CTE: frozenset({"this", "alias"}),
    exp.Subquery: frozenset({"this", "alias"}),
    exp.From: frozenset({"this"}),
    exp.Table: frozenset({"this", "alias"}),
    exp.TableAlias: frozenset({"this"}),
    exp.Join: frozenset({"this", "side", "kind", "on", "using"}),
    exp.Where: frozenset({"this"}),
    exp.Group: frozenset({"expressions"}),
    exp.Having: frozenset({"this"}),
    exp.Order: frozenset({"expressions"}),
    exp.Ordered: frozenset({"this", "desc", "nulls_first"}),
    exp.Limit: frozenset({"expression"}),
    exp.Offset: frozenset({"expression"}),
    exp.Distinct: frozenset({"expressions"}),
    # Values
    exp.Alias: frozenset({"this", "alias"}),
    exp.Column: frozenset({"this", "table"}),
    exp.Identifier: frozenset({"this", "quoted"}),
    exp.Star: frozenset(),
    exp.Literal: _ANY,
    exp.Null: _ANY,
    exp.Boolean: _ANY,
    exp.Paren: _ANY,
    exp.Interval: _ANY,
    exp.Var: _ANY,
    # Operators
    **dict.fromkeys(
        (
            exp.Add, exp.Sub, exp.Mul, exp.Div, exp.Neg,
            exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE,
            exp.And, exp.Or, exp.Not, exp.Is, exp.Between, exp.In,
        ),
        _ANY,
    ),
    # Functions. The TsOrDs nodes are how sqlglot wraps the date given to DATE_FORMAT or YEAR.
    **dict.fromkeys(
        (
            exp.Sum, exp.Avg, exp.Min, exp.Max, exp.Count,
            exp.Round, exp.Abs, exp.Coalesce, exp.Nullif, exp.If, exp.Case,
            exp.TimeToStr, exp.TsOrDsToTimestamp, exp.TsOrDsToDate,
            exp.Year, exp.Month, exp.DateAdd, exp.DateSub,
            exp.Cast, exp.DataType, exp.Concat, exp.Left, exp.Substring,
        ),
        _ANY,
    ),
}  # fmt: skip

_JOIN_WORDS = {"", "INNER", "LEFT", "RIGHT", "CROSS", "OUTER"}
_CAST_TYPES = {
    exp.DataType.Type.DATE,
    exp.DataType.Type.CHAR,
    exp.DataType.Type.DECIMAL,
    exp.DataType.Type.BIGINT,
    exp.DataType.Type.UBIGINT,
}
_INTERVAL_UNITS = {"DAY", "MONTH", "YEAR"}
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}", re.ASCII)
# Dates, formats and region names need no quotes, backslashes or control characters.
_STRING = re.compile(r"[A-Za-z0-9 _%:.,/()+-]{0,100}", re.ASCII)
_NUMBER = re.compile(r"\d{1,40}(?:\.\d{1,40})?", re.ASCII)
# Comments that MySQL runs (/*! */, /*M! */) or obeys (/*+ */).
_LIVE_COMMENT = re.compile(r"/\*\s*(?:!|M!|\+)", re.IGNORECASE)


def check_sql(raw: str) -> str:
    """Return the bounded SQL to run and to show, or raise UnsafeSql."""
    if len(raw) > MAX_SQL_CHARS:
        raise UnsafeSql("the query is too long")
    if "\x00" in raw or _LIVE_COMMENT.search(raw):
        raise UnsafeSql("executable comments and optimizer hints are not allowed")
    try:
        _refuse_slow(raw)
        tree = _parse(raw)
        _check(tree)
        _cap_rows(tree)
        sql = _render(tree)
        # The text must read back as the same allowed query, whatever the renderer did.
        again = _parse(sql)
        _check(again)
        if _render(again) != sql:
            raise UnsafeSql("the query could not be read reliably; write it more simply")
    except (SqlglotError, RecursionError, ValueError, ArithmeticError):
        raise UnsafeSql("the query is not valid MySQL; write one plain SELECT") from None
    return sql


def _refuse_slow(raw: str) -> None:
    """The parser doubles its time with each join, so count them before it starts."""
    joins = {TokenType.JOIN, TokenType.STRAIGHT_JOIN}
    if sum(token.token_type in joins for token in sqlglot.tokenize(raw, read="mysql")) > MAX_JOINS:
        raise UnsafeSql("the query has too many joins; write one plain SELECT")


def check_shape(
    sql: str, *, kind: Kind, unit: Unit, region: str | None, metric: str = ""
) -> Metric:
    """Return what checked SQL measures. Refuse safe SQL that could mislead on screen.

    `metric` is the model's own label. It is only compared, never shown.
    """
    tree = _parse(sql)
    names = [item.output_name.lower() for item in tree.expressions]
    if sorted(names) != ["period", "segment", "value"]:
        raise Rejected("the SELECT must return exactly the columns period, segment and value")

    # Only two months are compared with our own query. Keeping the query this plain is what
    # makes the other months right as well.
    if len(list(tree.find_all(exp.Select))) > 1 or tree.args.get("joins"):
        raise Rejected(f"write one plain SELECT from {TABLE}, without WITH, subqueries or joins")
    if tree.args.get("having"):
        raise Rejected("HAVING is not allowed; filter months and regions in WHERE")
    value = next(item for item in tree.expressions if item.output_name.lower() == "value")
    inside = {id(column) for column in value.find_all(exp.Column)}
    if any(
        column.name.lower() in MEASURES and id(column) not in inside
        for column in tree.find_all(exp.Column)
    ):
        raise Rejected("WHERE may only filter on month and region, not on a measure")

    found = read_metric(value, kind)
    if unit == "percent" and not found.percent:
        raise Rejected("a percent value must be 100 * SUM(a) / NULLIF(SUM(b), 0)")
    check_label(metric, found)
    _check_region(tree, region)
    return found


def _check_region(tree: exp.Select, region: str | None) -> None:
    known = {name.lower() for name in current().regions}
    literals = [
        node for node in tree.find_all(exp.Literal) if node.is_string and node.this.lower() in known
    ]
    named = {node.this.lower() for node in literals}
    if region is None:
        if named and named != known:
            raise Rejected(
                "the SQL names a region but region is null; set region, or return every region"
            )
        return
    if named != {region.lower()} or any(node.find_ancestor(exp.NEQ, exp.Not) for node in literals):
        raise Rejected(f"region is {region}, so the SQL must filter on region = '{region}' only")
    where = tree.find(exp.Where)
    filters = list(where.find_all(exp.EQ, exp.In)) if where else []
    if not any(
        any(column.name.lower() == "region" for column in node.find_all(exp.Column))
        for node in filters
    ):
        raise Rejected(f"region is {region}, so the SQL needs WHERE region = '{region}'")


def _parse(raw: str) -> exp.Select:
    statements = sqlglot.parse(raw, dialect="mysql")
    while len(statements) > 1 and statements[-1] is None:  # trailing semicolon
        statements.pop()
    if len(statements) != 1:
        raise UnsafeSql("only one statement is allowed")
    if type(statements[0]) is not exp.Select:
        raise UnsafeSql("the query must be one SELECT, without UNION")
    return statements[0]


def _render(tree: exp.Select) -> str:
    return tree.sql(dialect="mysql", comments=False, pretty=True)


def _cap_rows(tree: exp.Select) -> None:
    limit = tree.args.get("limit")
    if limit is None or int(limit.expression.this) > MAX_ROWS:
        tree.limit(MAX_ROWS, copy=False)


def _check(tree: exp.Select) -> None:
    nodes = list(tree.walk())
    for node in nodes:
        _check_node(node)

    aliases = {node.alias.lower() for node in nodes if type(node) is exp.Alias}
    sources: set[str] = set()
    reads_table = False
    for table in (node for node in nodes if type(node) is exp.Table):
        name = table.name.lower()
        if name == TABLE:
            reads_table = True
            # MySQL on Linux compares table names by case.
            table.set("this", exp.to_identifier(TABLE))
        elif name not in _visible_ctes(table):
            raise UnsafeSql(f"only the table {TABLE} may be read, without a schema name")
        sources.add(table.alias_or_name.lower())
    sources |= {node.alias.lower() for node in nodes if type(node) is exp.Subquery and node.alias}
    if not reads_table:
        raise UnsafeSql(f"the query must read {TABLE}")

    for column in (node for node in nodes if type(node) is exp.Column):
        if column.table and column.table.lower() not in sources:
            raise UnsafeSql(f"unknown table alias {column.table}")
        if type(column.this) is exp.Star:
            continue
        if column.name.lower() not in {"month", "region", *current().columns} | aliases:
            raise UnsafeSql(f"unknown column {column.name}")


def _check_node(node: exp.Expression) -> None:
    kind = type(node)
    if kind not in _ALLOWED:
        name = node.name if kind is exp.Anonymous else kind.__name__
        raise UnsafeSql(f"{name[:40]} is not allowed; use plain SELECT, SUM, AVG and DATE_FORMAT")
    allowed = _ALLOWED[kind]
    if allowed is not None:
        extra = {key for key, value in node.args.items() if value} - allowed
        if extra:
            raise UnsafeSql(f"{kind.__name__} may not use {', '.join(sorted(extra)).strip('_')}")

    if kind is exp.Identifier and not _IDENTIFIER.fullmatch(node.this):
        raise UnsafeSql("names may hold only letters, digits and underscores")
    if kind is exp.Literal and not node.is_string and not _NUMBER.fullmatch(node.this):
        raise UnsafeSql("write numbers plainly, such as 100")
    if kind is exp.Literal and node.is_string and not _STRING.fullmatch(node.this):
        raise UnsafeSql("a text value holds characters that are not allowed")
    if kind is exp.CTE and node.alias.lower() == TABLE:
        raise UnsafeSql(f"a CTE may not be called {TABLE}")
    if kind is exp.Table and type(node.this) is not exp.Identifier:
        raise UnsafeSql(f"only the table {TABLE} may be read")
    if kind is exp.Join:
        words = {str(node.args.get(key) or "").upper() for key in ("side", "kind")}
        if not words <= _JOIN_WORDS:
            raise UnsafeSql("only INNER, LEFT, RIGHT and CROSS joins are allowed")
    if kind is exp.Cast and node.to.this not in _CAST_TYPES:
        raise UnsafeSql("CAST may only produce DATE, CHAR, DECIMAL or an integer")
    if kind is exp.Var and node.name.upper() not in _INTERVAL_UNITS:
        raise UnsafeSql(f"{node.name[:40]} is not allowed")
    if kind in (exp.Limit, exp.Offset):
        count = node.expression
        if type(count) is not exp.Literal or count.is_string or not count.this.isdecimal():
            raise UnsafeSql("LIMIT and OFFSET need a whole number")


def _visible_ctes(table: exp.Table) -> set[str]:
    """CTE names in scope where the table is used: MySQL reads any other name as a real table."""
    names: set[str] = set()
    child: exp.Expression = table
    while (parent := child.parent) is not None:
        if type(parent) is exp.With:
            # Inside a CTE, only the ones defined before it can be seen.
            for cte in parent.expressions:
                if cte is child:
                    break
                names.add(cte.alias.lower())
            # Skip the owning SELECT: it was handled by the loop above.
            child = parent.parent
            continue
        if type(parent) is exp.Select and (with_ := parent.args.get("with_")):
            names |= {cte.alias.lower() for cte in with_.expressions}
        child = parent
    return names

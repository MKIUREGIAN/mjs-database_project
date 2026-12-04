"""Experiment 5: the Optimizer Context Recorder (MariaDB 13.1).

How it works (checked on 13.1.2):
  1. SET optimizer_record_context = ON on the server that has the data.
  2. Run EXPLAIN <query>. The server stores a *replay script* in
     information_schema.OPTIMIZER_CONTEXT (columns QUERY and CONTEXT).
  3. The script contains: CREATE DATABASE/TABLE for every table in the query,
     REPLACE INTO mysql.table_stats/column_stats/index_stats (incl. histograms),
     SET GLOBAL <engine>.optimizer_* costs, the session optimizer settings,
     SET @opt_context = '<json with the storage engine's answers>',
     SET optimizer_replay_context = 'opt_context', and finally the EXPLAIN itself.
  4. Run the whole script on another server. That server needs NO data:
     the optimizer reads row estimates from the context instead of the tables.

We use the second, empty server from compose.yaml (port 33307) as "another machine".
"""
import re

import pymysql

from .config import REPLAY_PORT
from .db import connect, execute, rows_as_dicts
from .plans import plan_shape


def record(conn, sql):
    """EXPLAIN the query with recording on; return the replay script (str)."""
    execute(conn, "SET SESSION optimizer_record_context = ON")
    execute(conn, "EXPLAIN " + sql)
    rows = rows_as_dicts(conn, "SELECT query, context FROM information_schema.optimizer_context")
    execute(conn, "SET SESSION optimizer_record_context = OFF")
    if not rows:
        return None
    ctx = rows[-1]["context"]
    return ctx.decode("utf-8") if isinstance(ctx, (bytes, bytearray)) else ctx


def describe_context(ctx):
    """Count what is inside a replay script, so the README can show it."""
    return {"bytes": len(ctx),
            "create_table": len(re.findall(r"CREATE TABLE", ctx)),
            "table_stats_rows": len(re.findall(r"REPLACE INTO mysql\.table_stats", ctx)),
            "column_stats_rows": len(re.findall(r"REPLACE INTO mysql\.column_stats", ctx)),
            "index_stats_rows": len(re.findall(r"REPLACE INTO mysql\.index_stats", ctx)),
            "set_global": len(re.findall(r"SET GLOBAL", ctx)),
            "records_in_range_ranges": len(re.findall(r'"ranges"', ctx)),
            "version_line": (re.findall(r"## version='([^']*)'", ctx) or [None])[0]}


def run_script(conn, script):
    """Run a multi-statement script; return the result sets that look like EXPLAIN output."""
    cur = conn.cursor()
    cur.execute(script)
    explains = []
    while True:
        if cur.description and cur.description[0][0] == "id":
            cols = [d[0] for d in cur.description]
            explains.append([dict(zip(cols, r)) for r in cur.fetchall()])
        elif cur.description:
            cur.fetchall()
        if not cur.nextset():
            break
    return explains


def _plan(rows):
    return [{"table": r["table"], "type": r["type"], "key": r["key"], "rows": float(r["rows"] or 0)}
            for r in rows]


def explain_with_warnings(conn, sql):
    plan = rows_as_dicts(conn, "EXPLAIN " + sql)
    warnings = [w["Message"] for w in rows_as_dicts(conn, "SHOW WARNINGS")]
    return {"plan": _plan(plan), "shape": plan_shape(_plan(plan)), "warnings": warnings}


def fresh_replay_server():
    conn = connect(port=REPLAY_PORT, database=None)
    execute(conn, "DROP DATABASE IF EXISTS shop")
    return conn


def capture_and_replay(sql):
    """Record on the main server, replay on the empty one, compare the plans."""
    result = {"query": sql}
    try:
        main = connect()
        result["plan_main"] = explain_with_warnings(main, sql)
        ctx = record(main, sql)
        main.close()
        if not ctx:
            result["error"] = "no context recorded"
            return result
        result["context"] = describe_context(ctx)

        rep = fresh_replay_server()
        explains = run_script(rep, ctx)
        result["plan_replay"] = {"plan": _plan(explains[-1]), "shape": plan_shape(_plan(explains[-1]))}
        execute(rep, "USE shop")
        execute(rep, "SET SESSION optimizer_replay_context = ''")
        result["replay_server_rows"] = rows_as_dicts(rep, "SELECT COUNT(*) AS n FROM orders")[0]["n"]
        result["plan_replay_server_without_context"] = explain_with_warnings(rep, sql)
        result["same_plan"] = result["plan_replay"]["shape"] == result["plan_main"]["shape"]
        rep.close()
    except pymysql.MySQLError as e:
        result["error"] = str(e)
    return result


def limits(sql, other_literal_sql, other_query_sql, what_if_index):
    """Where does replay stop being useful? Load the context once, then ask other questions."""
    out = {}
    try:
        main = connect()
        ctx = record(main, sql)
        main.close()
        setup = ctx[:ctx.index("SET optimizer_replay_context")]   # everything except the replayed EXPLAIN
        rep = fresh_replay_server()
        # give the replay server a different InnoDB cost first, to see if the script overwrites it
        execute(rep, "SET GLOBAL innodb.optimizer_row_lookup_cost = 0.5")
        out["replay_server_row_lookup_cost_before"] = 0.5
        run_script(rep, setup)
        execute(rep, "USE shop")
        execute(rep, "SET SESSION optimizer_replay_context = 'opt_context'")
        out["same_query"] = explain_with_warnings(rep, sql)
        out["other_literal"] = explain_with_warnings(rep, other_literal_sql)
        out["other_query"] = explain_with_warnings(rep, other_query_sql)
        execute(rep, what_if_index)
        out["what_if_new_index"] = explain_with_warnings(rep, sql)
        out["what_if_index_sql"] = what_if_index
        # side effect: the script changed GLOBAL engine costs on the replay server
        out["replay_server_row_lookup_cost_after"] = float(rows_as_dicts(
            rep, "SELECT optimizer_row_lookup_cost AS c FROM information_schema.optimizer_costs "
                 "WHERE engine = 'InnoDB'")[0]["c"])
        execute(rep, "SET SESSION optimizer_replay_context = ''")
        rep.close()
    except pymysql.MySQLError as e:
        out["error"] = str(e)
    return out

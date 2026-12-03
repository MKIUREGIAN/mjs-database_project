import pymysql
from .db import connect, rows_as_dicts, run_file
from .config import MAIN_PORT, REPLAY_PORT, ROOT


def record(conn, sql):
    cur = conn.cursor()
    cur.execute("SET SESSION optimizer_record_context = ON")
    cur.execute("EXPLAIN " + sql)
    cur.fetchall()
    rows = rows_as_dicts(conn, "SELECT * FROM information_schema.optimizer_context")
    cur.execute("SET SESSION optimizer_record_context = OFF")
    if not rows:
        return None, []
    last = rows[-1]
    return list(last.values())[-1], list(last.keys())


def replay(sql, context):
    conn = connect(port=REPLAY_PORT, database=None)
    run_file(conn, str(ROOT / "sql" / "01_schema.sql"))
    cur = conn.cursor()
    cur.execute("USE shop")
    cur.execute("SET @ctx = %s", (context,))
    cur.execute("SET SESSION optimizer_replay_context = 'ctx'")
    plan = rows_as_dicts(conn, "EXPLAIN " + sql)
    conn.close()
    return plan


def capture_and_replay(sql):
    result = {"query": sql}
    try:
        main = connect(port=MAIN_PORT)
        ctx, cols = record(main, sql)
        result["context_columns"] = cols
        result["context_bytes"] = len(ctx) if ctx else 0
        result["plan_main"] = rows_as_dicts(main, "EXPLAIN " + sql)
        main.close()
        if ctx:
            result["plan_replay"] = replay(sql, ctx)
    except pymysql.MySQLError as e:
        result["error"] = str(e)
    return result

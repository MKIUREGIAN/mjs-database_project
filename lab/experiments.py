from .db import connect, rows_as_dicts
from .plans import compare
from .queries import QUERIES, HISTOGRAM_QUERY, WRONG_PLAN_QUERY
from .timing import time_query
from . import recorder

COST_VARIABLES = [("optimizer_where_cost", v) for v in ("DEFAULT", "0.5", "2.0")]


def plan_vs_actual(conn):
    return {n: {"sql": s, "plan": compare(conn, s), "timing": time_query(conn, s)}
            for n, s in QUERIES.items()}


def histogram_effect(conn):
    cur = conn.cursor()
    cur.execute("SET SESSION optimizer_use_condition_selectivity = 4")
    cur.execute("SET SESSION use_stat_tables = 'PREFERABLY_FOR_QUERIES'")
    cur.execute("DELETE FROM mysql.column_stats WHERE db_name='shop' AND table_name='orders'")
    cur.execute("FLUSH TABLES orders")
    before = compare(conn, HISTOGRAM_QUERY)
    cur.execute("SET SESSION histogram_type = 'JSON_HB'")
    cur.execute("SET SESSION histogram_size = 254")
    cur.execute("ANALYZE TABLE orders PERSISTENT FOR ALL")
    cur.fetchall()
    after = compare(conn, HISTOGRAM_QUERY)
    stats = rows_as_dicts(conn, "SELECT column_name, hist_type, hist_size FROM mysql.column_stats "
                                "WHERE db_name='shop' AND table_name='orders'")
    return {"before": before, "after": after, "column_stats": stats}


def cost_effect(conn):
    sql = QUERIES["q4_three_way_join"]
    cur = conn.cursor()
    out = []
    for var, val in COST_VARIABLES:
        cur.execute(f"SET SESSION {var} = {val}")
        out.append({"setting": f"{var}={val}", "plan": compare(conn, sql), "timing": time_query(conn, sql)})
    cur.execute("SET SESSION optimizer_where_cost = DEFAULT")
    return out


def wrong_plan(conn):
    sql = WRONG_PLAN_QUERY
    forced = sql.replace("FROM orders", "FROM orders FORCE INDEX (idx_status)")
    return {"default": {"plan": compare(conn, sql), "timing": time_query(conn, sql)},
            "forced_idx_status": {"plan": compare(conn, forced), "timing": time_query(conn, forced)}}


def context_recorder():
    return recorder.capture_and_replay(WRONG_PLAN_QUERY)

"""The six experiments. Each function takes an open connection to the main
server, returns a plain dict (saved to results.json) and leaves the server in
the state it found it.

1 plan_vs_actual    EXPLAIN against ANALYZE for the query set, with timings
2 histogram_effect  no statistics / statistics without histogram / histograms
3 cost_effect       optimizer cost variables moved, where does the plan flip?
4 wrong_plan        a query the optimizer gets wrong, and why (optimizer trace)
5 context_recorder  see lab/recorder.py
6 feature_toggles   table elimination, subquery cache, ICP, hash join on/off
"""
import json

from .db import connect, execute, rows_as_dicts, scalar
from .plans import compare, plan_shape, analyze_json, explain_json, find_key
from .queries import (QUERIES, HISTOGRAM_JOIN, HISTOGRAM_CATEGORY_SETS, SELECTIVITY_PREDICATES,
                      RANGE_SCAN, RANGE_PCTS, WRONG_PLAN_QUERY, WRONG_PLAN_ALTERNATIVES)
from .timing import time_query

SLOWER_FACTOR = 1.5   # "wrong" = the optimizer's plan is at least 1.5x slower than the best alternative


# ---------------------------------------------------------------- 1
def plan_vs_actual(conn, repeats):
    out = {}
    for name, q in QUERIES.items():
        sql = q["sql"]
        entry = {"sql": sql, "look_for": q["look_for"], "plan": compare(conn, sql),
                 "timing": time_query(conn, sql, repeats)}
        doc = analyze_json(conn, sql)
        entry["r_total_time_ms"] = find_key(doc.get("query_block", {}), "r_total_time_ms")[:1]
        caches = find_key(doc, "subquery_cache")
        if caches:
            entry["subquery_cache"] = [{k: c.get(k) for k in ("state", "r_loops", "r_hit_ratio")} for c in caches]
        out[name] = entry
        print(f"  {name}: {plan_shape(entry['plan'])}  median {entry['timing']['median_ms']:.1f} ms")
    return out


# ---------------------------------------------------------------- 2
def _set_stats_state(conn, state):
    """Put orders into one of three statistics states."""
    if state == "no_eits":
        # The optimizer ignores mysql.column_stats and only has InnoDB's index statistics.
        execute(conn, "SET SESSION use_stat_tables = 'NEVER'")
        return
    execute(conn, "SET SESSION use_stat_tables = 'PREFERABLY_FOR_QUERIES'")
    execute(conn, "SET SESSION optimizer_use_condition_selectivity = 4")
    if state == "eits_no_histogram":
        execute(conn, "SET SESSION histogram_size = 0")        # min/max/nulls/avg_frequency only
    else:
        execute(conn, "SET SESSION histogram_size = 254")
        execute(conn, f"SET SESSION histogram_type = '{state}'")
    execute(conn, "ANALYZE TABLE orders PERSISTENT FOR ALL")


def histogram_effect(conn, repeats):
    out = {"join": [], "selectivity": [], "column_stats": {}}
    states = ["no_eits", "eits_no_histogram", "JSON_HB"]
    for state in states:
        _set_stats_state(conn, state)
        for cats in HISTOGRAM_CATEGORY_SETS:
            sql = HISTOGRAM_JOIN.format(cats=cats)
            plan = compare(conn, sql)
            orders_row = [p for p in plan if p["table"] == "o"][0]
            t = time_query(conn, sql, repeats, warmup=1)
            out["join"].append({"state": state, "categories": len(cats.split(",")), "sql": sql,
                                "plan": plan, "shape": plan_shape(plan),
                                "orders_filtered_est": orders_row["filtered"],
                                "orders_filtered_real": orders_row["r_filtered"], "timing": t})
            print(f"  {state:18} {len(cats.split(',')):>2} categories: {plan_shape(plan)}  {t['median_ms']:.0f} ms")

    # How good is each histogram type at guessing the share of rows for one predicate?
    for state in ["no_eits", "eits_no_histogram", "SINGLE_PREC_HB", "DOUBLE_PREC_HB", "JSON_HB"]:
        _set_stats_state(conn, state)
        if state not in ("no_eits",):
            out["column_stats"][state] = rows_as_dicts(
                conn, "SELECT column_name, min_value, max_value, hist_type, hist_size "
                      "FROM mysql.column_stats WHERE db_name = 'shop' AND table_name = 'orders' "
                      "AND column_name = 'total'")
        for pred in SELECTIVITY_PREDICATES:
            est = compare_filtered(conn, pred)
            real = float(scalar(conn, f"SELECT AVG({pred}) * 100 FROM orders"))
            out["selectivity"].append({"state": state, "predicate": pred,
                                       "estimated_pct": est, "real_pct": real})

    _set_stats_state(conn, "JSON_HB")   # leave the recommended state behind
    return out


def compare_filtered(conn, pred):
    """EXPLAIN of a full scan with one predicate: 'filtered' is the optimizer's selectivity guess in %."""
    doc = explain_json(conn, f"SELECT * FROM orders WHERE {pred}")   # pred is one of our fixed predicates
    return float(find_key(doc, "filtered")[0])


# ---------------------------------------------------------------- 3
ENGINE_COST_COLUMNS = ["OPTIMIZER_ROW_LOOKUP_COST", "OPTIMIZER_KEY_LOOKUP_COST",
                       "OPTIMIZER_ROW_NEXT_FIND_COST", "OPTIMIZER_KEY_NEXT_FIND_COST",
                       "OPTIMIZER_DISK_READ_RATIO", "OPTIMIZER_ROW_COPY_COST"]


def innodb_costs(conn):
    row = rows_as_dicts(conn, "SELECT * FROM information_schema.optimizer_costs WHERE engine = 'InnoDB'")[0]
    return {c: float(row[c]) for c in ENGINE_COST_COLUMNS}


def restore_innodb_costs(conn, saved):
    # NOT "= DEFAULT": that gives the generic default, not InnoDB's own value (see README, finding 6).
    for col, val in saved.items():
        execute(conn, f"SET GLOBAL innodb.{col.lower()} = {val}")
    execute(conn, "FLUSH TABLES")


def range_points(conn):
    """created_at value so that created_at >= value matches the newest pct% of orders."""
    return {pct: str(scalar(conn, "SELECT created_at FROM orders WHERE id = %s", (500000 - pct * 5000,)))
            for pct in RANGE_PCTS}


def switch_point(conn, points):
    """Smallest pct at which the optimizer stops using idx_created and scans the table."""
    for pct, since in points.items():
        row = rows_as_dicts(conn, "EXPLAIN " + RANGE_SCAN.format(hint=""), (since,))[0]
        if row["type"] == "ALL":
            return pct
    return None


def cost_effect(conn, repeats):
    points = range_points(conn)
    out = {"points": points, "measured": [], "session": [], "engine": [], "pitfalls": {}}

    # a) what is really faster on this machine? Force both plans at every pct.
    for pct, since in points.items():
        rng = time_query(conn, RANGE_SCAN.format(hint="FORCE INDEX (idx_created)"), repeats, 1, (since,))
        full = time_query(conn, RANGE_SCAN.format(hint="IGNORE INDEX (idx_created)"), repeats, 1, (since,))
        out["measured"].append({"pct": pct, "range_ms": rng["median_ms"], "full_ms": full["median_ms"],
                                "range_sd": rng["stdev_ms"], "full_sd": full["stdev_ms"]})
    out["measured_crossover_pct"] = next((m["pct"] for m in out["measured"] if m["full_ms"] <= m["range_ms"]), None)
    out["default_switch_pct"] = switch_point(conn, points)
    print(f"  measured crossover {out['measured_crossover_pct']}%, optimizer switches at {out['default_switch_pct']}%")

    # b) session variables: SET SESSION is enough
    for var, values in [("optimizer_where_cost", [0.01, 0.032, 0.1, 0.5, 2.0]),
                        ("optimizer_scan_setup_cost", [10, 1000, 100000])]:
        for v in values:
            execute(conn, f"SET SESSION {var} = %s", (v,))   # var comes from the fixed list above
            out["session"].append({"variable": var, "value": v, "switch_pct": switch_point(conn, points)})
        execute(conn, f"SET SESSION {var} = DEFAULT")

    # c) engine costs: GLOBAL only, and only seen by tables opened after the change
    saved = innodb_costs(conn)
    out["innodb_costs_at_start"] = saved
    try:
        execute(conn, "SET GLOBAL innodb.optimizer_row_lookup_cost = 0.3")
        fresh = connect()
        out["pitfalls"]["without_flush_tables_switch_pct"] = switch_point(fresh, points)
        fresh.close()
        restore_innodb_costs(conn, saved)

        for col, values in [("optimizer_row_lookup_cost", [0.2, 0.3, saved["OPTIMIZER_ROW_LOOKUP_COST"], 1.5]),
                            ("optimizer_disk_read_ratio", [0.0, saved["OPTIMIZER_DISK_READ_RATIO"], 0.5, 1.0])]:
            for v in values:
                execute(conn, f"SET GLOBAL innodb.{col} = {v}")
                execute(conn, "FLUSH TABLES")
                out["engine"].append({"variable": "innodb." + col, "value": v,
                                      "switch_pct": switch_point(conn, points)})
            restore_innodb_costs(conn, saved)

        # pitfall: what does "= DEFAULT" give back?
        execute(conn, "SET GLOBAL innodb.optimizer_row_lookup_cost = DEFAULT")
        out["pitfalls"]["row_lookup_cost_after_set_default"] = innodb_costs(conn)["OPTIMIZER_ROW_LOOKUP_COST"]
        out["pitfalls"]["row_lookup_cost_innodb_original"] = saved["OPTIMIZER_ROW_LOOKUP_COST"]

        # d) calibrate: which row_lookup_cost puts the optimizer's switch nearest the measured crossover?
        best = min((e for e in out["engine"] if e["variable"] == "innodb.optimizer_row_lookup_cost"
                    and e["switch_pct"] is not None),
                   key=lambda e: abs(e["switch_pct"] - (out["measured_crossover_pct"] or 0)))
        restore_innodb_costs(conn, saved)
        pct = 10
        sql, args = RANGE_SCAN.format(hint=""), (points[pct],)
        before = {"plan": compare(conn, sql, args), "timing": time_query(conn, sql, repeats, args=args)}
        execute(conn, f"SET GLOBAL innodb.optimizer_row_lookup_cost = {best['value']}")
        execute(conn, "FLUSH TABLES")
        after = {"plan": compare(conn, sql, args), "timing": time_query(conn, sql, repeats, args=args)}
        out["calibration"] = {"pct": pct, "sql": sql.replace("%s", repr(points[pct])), "row_lookup_cost": best["value"],
                              "default": before, "calibrated": after}
    finally:
        restore_innodb_costs(conn, saved)
    out["innodb_costs_at_end"] = innodb_costs(conn)
    return out


# ---------------------------------------------------------------- 4
def optimizer_trace(conn, sql):
    execute(conn, "SET SESSION optimizer_trace = 'enabled=on'")
    execute(conn, sql)
    trace = json.loads(scalar(conn, "SELECT trace FROM information_schema.optimizer_trace"))
    execute(conn, "SET SESSION optimizer_trace = 'enabled=off'")
    return trace


def wrong_plan(conn, repeats):
    out = {"sql": WRONG_PLAN_QUERY, "alternatives": {}}
    for label, sql in WRONG_PLAN_ALTERNATIVES.items():
        out["alternatives"][label] = {"sql": sql, "plan": compare(conn, sql),
                                      "timing": time_query(conn, sql, repeats)}
    chosen = out["alternatives"]["optimizer's choice"]["timing"]["median_ms"]
    best_label = min(out["alternatives"], key=lambda k: out["alternatives"][k]["timing"]["median_ms"])
    best = out["alternatives"][best_label]["timing"]["median_ms"]
    out["best_alternative"] = best_label
    out["slowdown"] = chosen / best
    out["is_wrong"] = out["slowdown"] >= SLOWER_FACTOR

    # Why? The trace shows the ORDER BY ... LIMIT shortcut and the row estimate behind it.
    trace = optimizer_trace(conn, WRONG_PLAN_QUERY)
    out["trace_index_ordering"] = find_key(trace, "reconsidering_access_paths_for_index_ordering")
    out["pending_rows"] = scalar(conn, "SELECT COUNT(*) FROM orders WHERE status = 'pending'")
    out["first_pending_id"] = scalar(conn, "SELECT MIN(id) FROM orders WHERE status = 'pending'")

    # The real fix: an index that matches both the filter and the sort order.
    execute(conn, "ALTER TABLE orders ADD INDEX idx_status_created (status, created_at)")
    try:
        out["with_composite_index"] = {"plan": compare(conn, WRONG_PLAN_QUERY),
                                       "timing": time_query(conn, WRONG_PLAN_QUERY, repeats)}
    finally:
        execute(conn, "ALTER TABLE orders DROP INDEX idx_status_created")
    print(f"  optimizer's plan is {out['slowdown']:.1f}x slower than '{best_label}'")
    return out


# ---------------------------------------------------------------- 6
FEATURES = [
    # (name, query, setting that turns it OFF, setting that turns it back ON)
    ("table_elimination", QUERIES["q7_table_elimination"]["sql"],
     "SET SESSION optimizer_switch = 'table_elimination=off'", "SET SESSION optimizer_switch = 'table_elimination=on'"),
    ("subquery_cache", QUERIES["q8_subquery_cache"]["sql"],
     "SET SESSION optimizer_switch = 'subquery_cache=off'", "SET SESSION optimizer_switch = 'subquery_cache=on'"),
    ("index_condition_pushdown",
     "SELECT SUM(total) FROM orders FORCE INDEX (idx_created) WHERE created_at >= '2025-10-01' AND MINUTE(created_at) = 0",
     "SET SESSION optimizer_switch = 'index_condition_pushdown=off'", "SET SESSION optimizer_switch = 'index_condition_pushdown=on'"),
    ("hash_join",
     "SELECT COUNT(*) FROM orders o JOIN customers c ON c.segment = o.channel WHERE o.status = 'disputed'",
     "SET SESSION join_cache_level = 2", "SET SESSION join_cache_level = 4"),
]


def feature_toggles(conn, repeats):
    out = []
    for name, sql, off, on in FEATURES:
        row = {"feature": name, "sql": sql}
        for label, setting in (("on", on), ("off", off)):
            execute(conn, setting)
            doc = analyze_json(conn, sql)
            row[label] = {"plan": compare(conn, sql), "timing": time_query(conn, sql, repeats),
                          "subquery_cache": [{k: c.get(k) for k in ("state", "r_loops", "r_hit_ratio")}
                                             for c in find_key(doc, "subquery_cache")]}
        execute(conn, on if name != "hash_join" else "SET SESSION join_cache_level = DEFAULT")
        print(f"  {name}: on {row['on']['timing']['median_ms']:.1f} ms, off {row['off']['timing']['median_ms']:.1f} ms")
        out.append(row)
    return out

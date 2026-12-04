"""EXPLAIN (what the optimizer predicts) next to ANALYZE (what really happened).

EXPLAIN SELECT ...  -> plan + estimated `rows` and `filtered`, query is NOT run
ANALYZE SELECT ...  -> same plan, query IS run, adds `r_rows` and `r_filtered`
ANALYZE FORMAT=JSON -> also time per table and subquery cache hit ratio
"""
import json

from .db import rows_as_dicts, scalar


def explain(conn, sql, args=None):
    return rows_as_dicts(conn, "EXPLAIN " + sql, args)


def analyze(conn, sql, args=None):
    return rows_as_dicts(conn, "ANALYZE " + sql, args)


def analyze_json(conn, sql):
    return json.loads(scalar(conn, "ANALYZE FORMAT=JSON " + sql))


def explain_json(conn, sql):
    return json.loads(scalar(conn, "EXPLAIN FORMAT=JSON " + sql))


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def compare(conn, sql, args=None):
    """One dict per table in the plan, estimate and reality side by side.
    ratio = r_rows / rows. 1.0 is a perfect estimate, 100 means 100x more rows than expected.
    Note: plain EXPLAIN in MariaDB has no 'filtered' column, so the estimated
    'filtered' is taken from the ANALYZE output (it is the same estimate)."""
    est, act = explain(conn, sql, args), analyze(conn, sql, args)
    out = []
    for e, a in zip(est, act):
        rows, r_rows = _num(e.get("rows")), _num(a.get("r_rows"))
        ratio = (r_rows / rows) if rows and r_rows is not None else None
        out.append({"id": e.get("id"), "select_type": e.get("select_type"),
                    "table": e.get("table"), "type": e.get("type"), "key": e.get("key"),
                    "rows": rows, "r_rows": r_rows, "ratio": ratio,
                    "filtered": _num(a.get("filtered")), "r_filtered": _num(a.get("r_filtered")),
                    "extra": e.get("Extra")})
    return out


def plan_shape(plan):
    """Short text form of a plan, e.g. 'o:ALL > i:ref(idx_order) > p:eq_ref(PRIMARY)'."""
    parts = []
    for p in plan:
        key = f"({p['key']})" if p.get("key") else ""
        parts.append(f"{p['table']}:{p['type']}{key}")
    return " > ".join(parts)


def find_key(obj, key):
    """Return every value stored under `key` anywhere in a nested JSON document."""
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                found.append(v)
            found.extend(find_key(v, key))
    elif isinstance(obj, list):
        for x in obj:
            found.extend(find_key(x, key))
    return found

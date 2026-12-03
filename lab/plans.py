from .db import rows_as_dicts


def explain(conn, sql):
    return rows_as_dicts(conn, "EXPLAIN " + sql)


def analyze(conn, sql):
    return rows_as_dicts(conn, "ANALYZE " + sql)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def compare(conn, sql):
    est, act = explain(conn, sql), analyze(conn, sql)
    out = []
    for e, a in zip(est, act):
        rows, r_rows = _num(e.get("rows")), _num(a.get("r_rows"))
        ratio = (r_rows / rows) if rows and r_rows is not None else None
        out.append({"table": e.get("table"), "type": e.get("type"), "key": e.get("key"),
                    "rows": rows, "r_rows": r_rows, "ratio": ratio,
                    "filtered": _num(e.get("filtered")), "r_filtered": _num(a.get("r_filtered")),
                    "extra": e.get("Extra")})
    return out

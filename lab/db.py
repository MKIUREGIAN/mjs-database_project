"""Small helpers around PyMySQL so the rest of the code stays short."""
import re

import pymysql
from pymysql.constants import CLIENT

from .config import HOST, MAIN_PORT, DATABASE, password


def connect(port=None, database=DATABASE):
    # MULTI_STATEMENTS is needed to replay an optimizer context script in one go (lab/recorder.py)
    return pymysql.connect(host=HOST, port=port or MAIN_PORT, user="root", password=password(),
                           database=database, autocommit=True, charset="utf8mb4",
                           client_flag=CLIENT.MULTI_STATEMENTS)


def split_sql(text):
    """Split a .sql file into statements. Good enough for our own files:
    no ';' inside strings, no DELIMITER blocks."""
    lines = [l for l in text.splitlines() if not l.strip().startswith("--")]
    parts = re.split(r";\s*(?:\n|$)", "\n".join(lines))
    return [p.strip() for p in parts if p.strip()]


def run_file(conn, path):
    with open(path, encoding="utf-8") as f:
        statements = split_sql(f.read())
    cur = conn.cursor()
    for st in statements:
        cur.execute(st)
        cur.fetchall()
    return len(statements)


def execute(conn, sql, args=None):
    cur = conn.cursor()
    cur.execute(sql, args)
    cur.fetchall()


def rows_as_dicts(conn, sql, args=None):
    cur = conn.cursor()
    cur.execute(sql, args)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def scalar(conn, sql, args=None):
    cur = conn.cursor()
    cur.execute(sql, args)
    row = cur.fetchone()
    return row[0] if row else None

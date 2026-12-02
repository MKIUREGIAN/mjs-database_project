import subprocess
import os
import sys

MARIADB_CMD = ["mariadb", "-u", "root", "optworkbench"]

def run_sql(sql):
    result = subprocess.run(MARIADB_CMD + ["-e", sql], capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"SQL failed: {result.stderr}")
    return result.stdout

def test_events_row_count():
    out = run_sql("SELECT COUNT(*) FROM events;")
    assert "500000" in out, f"Expected 500000 rows in events, got: {out}"

def test_event_tags_row_count():
    out = run_sql("SELECT COUNT(*) FROM event_tags;")
    assert "2000000" in out, f"Expected 2000000 rows in event_tags, got: {out}"

def test_daily_summary_row_count():
    out = run_sql("SELECT COUNT(*) FROM daily_summary;")
    assert "1000" in out, f"Expected 1000 rows in daily_summary, got: {out}"

def test_explain_uses_index_after_histogram():
    run_sql("ANALYZE TABLE events PERSISTENT FOR COLUMNS (region) INDEXES ();")
    out = run_sql("""
        EXPLAIN SELECT id, region, ts, value
        FROM events
        WHERE region = 'US' AND ts > '2026-01-01';
    """)
    assert "idx_region_ts" in out, f"Expected idx_region_ts in plan, got: {out}"

def test_bad_plan_shows_index_scan():
    out = run_sql("""
        EXPLAIN SELECT id, region, ts, value
        FROM events
        WHERE region = 'US' AND ts BETWEEN '2025-06-01' AND '2025-06-07';
    """)
    assert "idx_region_ts" in out or "idx_ts" in out, f"Expected index use, got: {out}"

def test_analyze_shows_r_rows():
    out = run_sql("""
        ANALYZE SELECT id, region, ts, value
        FROM events
        WHERE region = 'US' AND ts > '2026-01-01';
    """)
    assert "r_rows" in out, f"Expected r_rows column in ANALYZE output, got: {out}"

def test_histogram_stored():
    run_sql("ANALYZE TABLE events PERSISTENT FOR COLUMNS (region) INDEXES ();")
    out = run_sql("""
        SELECT COUNT(*) FROM mysql.column_stats
        WHERE db_name = 'optworkbench' AND table_name = 'events' AND column_name = 'region';
    """)
    assert "1" in out, f"Expected histogram on region, got: {out}"

from lab.db import scalar, rows_as_dicts


def test_row_counts(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders") == 500000
    assert scalar(conn, "SELECT COUNT(*) FROM order_items") == 1500000


def test_status_is_skewed(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders WHERE status='disputed'") == 500


def test_disputed_only_in_marketplace(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders WHERE status='disputed' AND channel<>'marketplace'") == 0


def test_analyze_reports_actual_rows(conn):
    rows = rows_as_dicts(conn, "ANALYZE SELECT id FROM orders WHERE status='shipped'")
    assert "r_rows" in rows[0]

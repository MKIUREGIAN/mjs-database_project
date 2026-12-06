"""Tests against a running server with the shop data loaded (python load_data.py).
They check the facts about the data that the experiments depend on, and the
optimizer behaviour the README describes. Skipped when no server is running."""
from lab import recorder
from lab.db import execute, scalar, rows_as_dicts
from lab.plans import compare, plan_shape
from lab.queries import WRONG_PLAN_QUERY, HISTOGRAM_JOIN


def test_row_counts(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders") == 500000
    assert scalar(conn, "SELECT COUNT(*) FROM order_items") == 1500000
    assert scalar(conn, "SELECT COUNT(*) FROM customers") == 100000
    assert scalar(conn, "SELECT COUNT(*) FROM products") == 5000

def test_data_is_deterministic(conn):
    # same values on every machine, because there is no RAND() in sql/02_data.sql
    assert str(scalar(conn, "SELECT SUM(total) FROM orders")) == "42228245.54"
    assert scalar(conn, "SELECT customer_id FROM orders WHERE id = 12345") == scalar(conn, "SELECT CRC32('customer12345') MOD 100000 + 1")




def test_pending_orders_are_all_recent(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders WHERE status = 'pending'") == 14850
    assert scalar(conn, "SELECT MIN(id) FROM orders WHERE status = 'pending'") > 485000

def test_disputed_only_in_marketplace(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders WHERE status = 'disputed'") == 500
    assert scalar(conn, "SELECT COUNT(*) FROM orders WHERE status = 'disputed' AND channel <> 'marketplace'") == 0

def test_total_has_a_long_tail(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM orders WHERE total >= 1000") == 2475
    # big orders are not tied to one channel (an earlier data version had that by accident)
    assert scalar(conn, "SELECT COUNT(DISTINCT channel) FROM orders WHERE total >= 1000") == 4


def test_joins_are_not_empty_by_accident(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM customers c JOIN orders o ON o.customer_id = c.id "
                        "WHERE c.country = 'LU' AND o.status = 'shipped'") > 0
    assert scalar(conn, "SELECT COUNT(*) FROM order_items i JOIN orders o ON o.id = i.order_id "
                        "JOIN products p ON p.id = i.product_id "
                        "WHERE o.total >= 1000 AND p.category IN (3, 4)") > 0




def test_analyze_reports_actual_rows(conn):
    rows = rows_as_dicts(conn, "ANALYZE SELECT id FROM orders WHERE status = 'shipped'")
    assert "r_rows" in rows[0]



def test_optimizer_still_gets_the_pending_query_wrong(conn):
    plan = compare(conn, WRONG_PLAN_QUERY)[0]
    assert plan["key"] == "idx_created"
    assert plan["r_rows"] > 100 * plan["rows"]

def test_histogram_changes_join_order(conn):
    sql = HISTOGRAM_JOIN.format(cats="3,4")
    execute(conn, "SET SESSION use_stat_tables = 'NEVER'")
    without = plan_shape(compare(conn, sql))
    execute(conn, "SET SESSION use_stat_tables = 'PREFERABLY_FOR_QUERIES'")
    with_hist = plan_shape(compare(conn, sql))
    assert without.startswith("p:")
    assert with_hist.startswith("o:ALL")




def test_context_replays_same_plan_on_empty_server(conn, replay_available):
    r = recorder.capture_and_replay(WRONG_PLAN_QUERY)
    assert "error" not in r
    assert r["same_plan"]
    assert r["replay_server_rows"] == 0

def test_context_limits_are_executed(conn, replay_available):
    r = recorder.limits(
        WRONG_PLAN_QUERY,
        WRONG_PLAN_QUERY.replace("'pending'", "'shipped'"),
        "SELECT COUNT(*) FROM orders WHERE created_at > '2025-06-01'",
        "ALTER TABLE orders ADD INDEX idx_status_created (status, created_at)"
    )

    assert "error" not in r

    for scenario in ("same_query", "other_literal", "other_query", "what_if_new_index"):
        assert "plan" in r[scenario]
        assert "shape" in r[scenario]
        assert "warnings" in r[scenario]

    assert r["replay_server_row_lookup_cost_before"] == 0.5
    assert isinstance(r["replay_server_row_lookup_cost_after"], float)
    assert r["replay_server_row_lookup_cost_after"] != 0.5

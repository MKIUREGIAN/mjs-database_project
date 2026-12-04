"""The query set. Every query is here once, with a short note on what to look
for in its plan. The same queries are in examples/*.sql for people who prefer
to paste them into the mariadb client by hand."""

# Experiment 1: EXPLAIN against ANALYZE. Each one makes the optimizer choose something.
QUERIES = {
    "q1_rare_status": {
        "sql": "SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01'",
        "look_for": ("Two indexes could be used (idx_status, idx_created). The rare value wins: 500 rows instead of "
                     "~290,000. filtered estimates that 64% of disputed orders are after 2025-06-01; really all are."),
    },
    "q2_common_status": {
        "sql": "SELECT id, total FROM orders WHERE status = 'delivered' AND created_at > '2025-12-15'",
        "look_for": ("Now the date range is the selective part, so idx_created is used instead of idx_status. "
                     "filtered says ~100% will be 'delivered', r_filtered says 0%: every order of the last weeks is "
                     "still pending. The optimizer treats status and date as independent (same cause as q6)."),
    },
    "q3_join_small_country": {
        "sql": ("SELECT o.id, o.total FROM customers c JOIN orders o ON o.customer_id = c.id "
                "WHERE c.country = 'LU' AND o.status = 'shipped'"),
        "look_for": "Join order: the 1,000 LU customers drive the join; compare rows/filtered with r_rows/r_filtered on orders.",
    },
    "q4_three_way_join": {
        "sql": ("SELECT COUNT(*), SUM(i.qty) FROM order_items i "
                "JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id "
                "WHERE o.total >= 1000 AND p.category IN (3, 4)"),
        "look_for": "Which table comes first depends on how selective total >= 1000 looks. See experiment 2.",
    },
    "q5_group_by": {
        "sql": "SELECT channel, COUNT(*), SUM(total) FROM orders WHERE created_at >= '2025-07-01' GROUP BY channel",
        "look_for": "Range or full scan? The date covers ~25% of the table. 'Using temporary' = GROUP BY needs a temp table.",
    },
    "q6_pending_oldest": {
        "sql": "SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10",
        "look_for": "The wrong plan of experiment 4: rows says 171, r_rows says ~485,000.",
    },
    "q7_table_elimination": {
        "sql": ("SELECT o.id, o.total FROM orders o LEFT JOIN customers c ON c.id = o.customer_id "
                "WHERE o.status = 'disputed'"),
        "look_for": "customers is not in the plan at all: no column of it is used and the join is on its primary key.",
    },
    "q8_subquery_cache": {
        "sql": ("SELECT o.id, (SELECT COUNT(*) FROM customers c WHERE c.country = "
                "(CASE o.channel WHEN 'web' THEN 'DE' WHEN 'app' THEN 'FR' ELSE 'US' END)) AS n "
                "FROM orders o WHERE o.status = 'disputed'"),
        "look_for": "DEPENDENT SUBQUERY runs per row, but only 1-3 distinct inputs exist, so the subquery cache answers most calls.",
    },
}

# Experiment 2: histograms. Non-indexed orders.total, so only statistics can describe it.
HISTOGRAM_JOIN = ("SELECT COUNT(*), SUM(i.qty) FROM order_items i "
                  "JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id "
                  "WHERE o.total >= 1000 AND p.category IN ({cats})")
HISTOGRAM_CATEGORY_SETS = ["3", "3,4", "3,4,5,6", "1,2,3,4,5,6,7,8"]

# Single-table predicates on the non-indexed column, used to compare estimate accuracy
# of the histogram types. EXPLAIN 'filtered' = the optimizer's selectivity guess.
SELECTIVITY_PREDICATES = [
    "total >= 1000",
    "total < 10",
    "total BETWEEN 50 AND 60",
    "total > 150",
]

# Experiment 3: cost settings. A range on created_at that covers the newest pct% of orders.
# Orders arrive every 126 seconds, so row id n has created_at = 2024-01-01 + n*126 s.
RANGE_SCAN = "SELECT SUM(total) FROM orders {hint} WHERE created_at >= %s"   # %s = date, passed as a parameter
RANGE_PCTS = list(range(2, 42, 2))

# Experiment 4: queries the optimizer gets wrong.
WRONG_PLAN_QUERY = QUERIES["q6_pending_oldest"]["sql"]
WRONG_PLAN_ALTERNATIVES = {
    "optimizer's choice": WRONG_PLAN_QUERY,
    "FORCE INDEX (idx_status)": WRONG_PLAN_QUERY.replace("FROM orders", "FROM orders FORCE INDEX (idx_status)"),
    "IGNORE INDEX FOR ORDER BY (idx_created)": WRONG_PLAN_QUERY.replace(
        "FROM orders", "FROM orders IGNORE INDEX FOR ORDER BY (idx_created)"),
}

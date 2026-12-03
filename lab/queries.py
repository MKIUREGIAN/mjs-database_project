QUERIES = {
    "q1_status_delivered": "SELECT id, total FROM orders WHERE status='delivered' AND created_at > '2025-06-01'",
    "q2_status_disputed": "SELECT id, total FROM orders WHERE status='disputed' AND created_at > '2025-06-01'",
    "q3_join_customers": ("SELECT o.id, c.country FROM orders o JOIN customers c ON c.id = o.customer_id "
                          "WHERE o.status='shipped' AND c.country='DE'"),
    "q4_three_way_join": ("SELECT o.id, p.category FROM orders o "
                          "JOIN order_items i ON i.order_id = o.id "
                          "JOIN products p ON p.id = i.product_id "
                          "WHERE o.status='disputed' AND p.category = 3"),
    "q5_group": "SELECT channel, COUNT(*), SUM(total) FROM orders WHERE created_at > '2025-01-01' GROUP BY channel",
    "q6_correlated": "SELECT id, total FROM orders WHERE status='disputed' AND channel='marketplace'",
}

HISTOGRAM_QUERY = "SELECT id FROM orders WHERE status='disputed'"
WRONG_PLAN_QUERY = QUERIES["q6_correlated"]

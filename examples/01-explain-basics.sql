USE shop;
EXPLAIN SELECT * FROM orders WHERE id = 250000;
EXPLAIN SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';
EXPLAIN SELECT id, total FROM orders WHERE status = 'delivered' AND created_at > '2025-12-15';
EXPLAIN SELECT channel, COUNT(*), SUM(total) FROM orders WHERE created_at >= '2025-07-01' GROUP BY channel;
EXPLAIN SELECT o.id, o.total
FROM customers c JOIN orders o ON o.customer_id = c.id
WHERE c.country = 'LU' AND o.status = 'shipped';

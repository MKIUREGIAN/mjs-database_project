USE shop;

EXPLAIN SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';
ANALYZE SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';

EXPLAIN SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
ANALYZE SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;

ANALYZE FORMAT=JSON SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10\G

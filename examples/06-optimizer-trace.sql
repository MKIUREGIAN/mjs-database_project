USE shop;
SET SESSION optimizer_trace = 'enabled=on';
SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;

SELECT JSON_DETAILED(JSON_EXTRACT(trace, '$**.reconsidering_access_paths_for_index_ordering'))
  FROM information_schema.optimizer_trace\G
SET SESSION optimizer_trace = 'enabled=off';

ALTER TABLE orders ADD INDEX idx_status_created (status, created_at);
ANALYZE SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
ALTER TABLE orders DROP INDEX idx_status_created;

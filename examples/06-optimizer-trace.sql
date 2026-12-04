-- 06-optimizer-trace.sql
-- Why did the optimizer walk idx_created for the 'pending' query? The trace shows
-- the numbers behind the decision.

USE shop;
SET SESSION optimizer_trace = 'enabled=on';
SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;

-- Look for "reconsidering_access_paths_for_index_ordering":
--   rows_estimation: 29,114  rows with status = 'pending' (index dive; real 14,850)
--   idx_created rows_to_examine: 171   = 10 rows needed / (29,114 / 500,000)
-- The optimizer assumes pending orders are spread evenly over time, so walking the
-- date index should find 10 of them after ~171 rows. They are all at the very end.
SELECT JSON_DETAILED(JSON_EXTRACT(trace, '$**.reconsidering_access_paths_for_index_ordering'))
  FROM information_schema.optimizer_trace\G

SET SESSION optimizer_trace = 'enabled=off';

-- The fix that does not depend on estimates: one index for filter + order.
ALTER TABLE orders ADD INDEX idx_status_created (status, created_at);
ANALYZE SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
ALTER TABLE orders DROP INDEX idx_status_created;

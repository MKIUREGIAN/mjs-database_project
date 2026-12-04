-- 02-analyze-vs-explain.sql
-- ANALYZE SELECT runs the query and adds what really happened:
--   r_rows      rows actually read    (compare with rows)
--   r_filtered  % that really passed  (compare with filtered)
-- A big gap between rows and r_rows is the first thing to look for in a slow query.

USE shop;

-- Good estimate: rows and r_rows are close.
EXPLAIN SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';
ANALYZE SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';

-- Bad estimate: the optimizer expects to read 171 rows of idx_created,
-- ANALYZE shows r_rows = 485,010. This is the wrong plan of experiment 4.
EXPLAIN SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
ANALYZE SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;

-- The JSON form also has time per table (r_table_time_ms) and pages read (r_engine_stats).
ANALYZE FORMAT=JSON SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10\G

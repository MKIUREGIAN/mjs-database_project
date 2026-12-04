-- 01-explain-basics.sql
-- Paste into the mariadb client after `python load_data.py`.
-- EXPLAIN shows the plan the optimizer WOULD use. The query is not run.
-- Read docs/reading-plans.md next to this file if you have never read a plan.

USE shop;

-- Primary key lookup: type = const, rows = 1. The best case.
EXPLAIN SELECT * FROM orders WHERE id = 250000;

-- Two indexes are possible (possible_keys). Look at `key`: which one was taken, and `rows`.
-- 'disputed' is rare (500 rows), so idx_status wins over the date range.
EXPLAIN SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';

-- Same shape, but 'delivered' is common and the date range is short: now idx_created wins.
EXPLAIN SELECT id, total FROM orders WHERE status = 'delivered' AND created_at > '2025-12-15';

-- A date range that covers a quarter of the table: type = ALL (full scan), key = NULL.
-- Reading 25% of the rows through an index costs more than reading everything in order.
EXPLAIN SELECT channel, COUNT(*), SUM(total) FROM orders WHERE created_at >= '2025-07-01' GROUP BY channel;

-- A join: one row per table, in the order they are read. The first table drives the join.
EXPLAIN SELECT o.id, o.total
FROM customers c JOIN orders o ON o.customer_id = c.id
WHERE c.country = 'LU' AND o.status = 'shipped';

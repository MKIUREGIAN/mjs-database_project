-- 05-context-recorder.sql  (MariaDB 13.1 or newer)
-- Record the optimizer's view of a query on the server that has the data,
-- then reproduce the same plan on a server that has NO data.

-- ===== On the main server (port 33306) =====
USE shop;
SET SESSION optimizer_record_context = ON;
EXPLAIN SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
SET SESSION optimizer_record_context = OFF;

-- The recorded context is a complete SQL script (~77 KB for this query):
SELECT query, LENGTH(context) FROM information_schema.OPTIMIZER_CONTEXT;
-- Save it to a file from the shell:
--   mariadb -h127.0.0.1 -P33306 -uroot -p shop -N --raw -e "SET optimizer_record_context=ON;
--     EXPLAIN SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
--     SELECT context FROM information_schema.OPTIMIZER_CONTEXT" | tail -n +2 > context.sql
-- (tail -n +2 drops the first line, which is the EXPLAIN output.
--  In PowerShell use:  | Select-Object -Skip 1 | Set-Content context.sql)

-- ===== On the replay server (port 33307, empty) =====
--   mariadb -h127.0.0.1 -P33307 -uroot -p < context.sql
-- The script creates the empty table, writes the statistics into mysql.*_stats,
-- sets the cost variables, loads @opt_context and runs the EXPLAIN with
-- SET optimizer_replay_context = 'opt_context'. The output is the same plan:
--   orders | index | idx_created | rows 171
-- on a table with 0 rows. Without the context the same empty server picks idx_status.
--
-- What the context can NOT do (see README finding 7):
--   * another literal ('shipped' instead of 'pending') -> warning "Failed to match the stats ..."
--   * a new index (what-if) -> no recorded statistics for it, estimate falls back to the empty table

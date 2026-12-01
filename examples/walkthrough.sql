SELECT country, COUNT(*) FROM customers GROUP BY country ORDER BY 2 DESC;
SELECT priority, COUNT(*) FROM orders GROUP BY priority;

-- STEP 2: predictions only
EXPLAIN SELECT c.country, COUNT(*) AS n_orders, SUM(o.amount) AS revenue
FROM customers c JOIN orders o ON o.customer_id = c.id WHERE c.country = 'LI' GROUP BY c.country;

-- STEP 3: predictions and facts. Compare rows with r_rows and filtered with r_filtered.
ANALYZE FORMAT=JSON SELECT c.country, COUNT(*) AS n_orders, SUM(o.amount) AS revenue
FROM customers c JOIN orders o ON o.customer_id = c.id WHERE c.country = 'LI' GROUP BY c.country;

-- STEP 4: remove the histogram, recompute, and look again. Does "filtered" change?
SET SESSION histogram_size = 0;
SET SESSION optimizer_use_condition_selectivity = 4;
ANALYZE TABLE customers PERSISTENT FOR ALL;
FLUSH TABLES;
ANALYZE FORMAT=JSON SELECT c.country, COUNT(*) AS n_orders, SUM(o.amount) AS revenue
FROM customers c JOIN orders o ON o.customer_id = c.id WHERE c.country = 'LI' GROUP BY c.country;

-- STEP 5: bring the histogram back
SET SESSION histogram_type = 'JSON_HB';
SET SESSION histogram_size = 254;
ANALYZE TABLE customers PERSISTENT FOR ALL;
FLUSH TABLES;
SELECT column_name, hist_type, LENGTH(histogram) AS bytes FROM mysql.column_stats
WHERE db_name = 'shop' AND table_name = 'customers';

-- STEP 6: see the cost constants, change one, and watch a plan or its cost change
SELECT * FROM information_schema.optimizer_costs WHERE engine = 'InnoDB'\G
EXPLAIN SELECT COUNT(*), AVG(amount) FROM orders WHERE created_at >= '2024-10-20';
SET SESSION optimizer_scan_setup_cost = 2000;
EXPLAIN SELECT COUNT(*), AVG(amount) FROM orders WHERE created_at >= '2024-10-20';
SET SESSION optimizer_scan_setup_cost = 10;

-- STEP 7: the query the optimizer may get wrong. Read the "why" in sql/queries.sql first.
ANALYZE FORMAT=JSON SELECT id, customer_id, amount, created_at FROM orders
WHERE status = 'refunded' ORDER BY created_at DESC LIMIT 10;
ANALYZE FORMAT=JSON SELECT id, customer_id, amount, created_at FROM orders FORCE INDEX (idx_status)
WHERE status = 'refunded' ORDER BY created_at DESC LIMIT 10;

-- STEP 8: record a context (13.1). Then read it back and copy it to another server.
SET SESSION optimizer_record_context = ON;
EXPLAIN SELECT id FROM orders WHERE region = 3 AND warehouse = 5;
SET SESSION optimizer_record_context = OFF;
SELECT * FROM information_schema.optimizer_context\G

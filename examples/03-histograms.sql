-- 03-histograms.sql
-- orders.total has no index, so only engine-independent statistics can tell the
-- optimizer that `total >= 1000` matches just 0.5% of orders.
-- Watch `filtered` on the orders row and the join order in each step.

USE shop;
SET SESSION optimizer_use_condition_selectivity = 4;

-- Step 1: ignore all engine-independent statistics.
SET SESSION use_stat_tables = 'NEVER';
ANALYZE SELECT COUNT(*), SUM(i.qty) FROM order_items i
  JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
  WHERE o.total >= 1000 AND p.category IN (3, 4);
-- products is read first, then ~150,000 order items and orders. filtered on orders = 100.

-- Step 2: statistics without a histogram (only min, max, null ratio, avg frequency).
SET SESSION use_stat_tables = 'PREFERABLY_FOR_QUERIES';
SET SESSION histogram_size = 0;
ANALYZE TABLE orders PERSISTENT FOR ALL;
SELECT column_name, min_value, max_value, hist_type FROM mysql.column_stats
 WHERE db_name = 'shop' AND table_name = 'orders' AND column_name = 'total';
ANALYZE SELECT COUNT(*), SUM(i.qty) FROM order_items i
  JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
  WHERE o.total >= 1000 AND p.category IN (3, 4);
-- filtered = 80%: (max - 1000) / (max - min). The values are not spread evenly, so this is far off.

-- Step 3: a JSON_HB histogram with 254 buckets.
SET SESSION histogram_size = 254;
SET SESSION histogram_type = 'JSON_HB';
ANALYZE TABLE orders PERSISTENT FOR ALL;
ANALYZE SELECT COUNT(*), SUM(i.qty) FROM order_items i
  JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
  WHERE o.total >= 1000 AND p.category IN (3, 4);
-- filtered = 0.58% (real 0.50%). orders is now read first and the query is ~4x faster.

-- Look inside the histogram: buckets with start value, share of rows (size) and distinct values (ndv).
SELECT LEFT(histogram, 600) FROM mysql.column_stats
 WHERE db_name = 'shop' AND table_name = 'orders' AND column_name = 'total';

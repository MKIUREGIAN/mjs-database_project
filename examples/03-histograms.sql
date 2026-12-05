USE shop;
SET SESSION optimizer_use_condition_selectivity = 4;

SET SESSION use_stat_tables = 'NEVER';
ANALYZE SELECT COUNT(*), SUM(i.qty) FROM order_items i
  JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
  WHERE o.total >= 1000 AND p.category IN (3, 4);

SET SESSION use_stat_tables = 'PREFERABLY_FOR_QUERIES';
SET SESSION histogram_size = 0;
ANALYZE TABLE orders PERSISTENT FOR ALL;
SELECT column_name, min_value, max_value, hist_type FROM mysql.column_stats
 WHERE db_name = 'shop' AND table_name = 'orders' AND column_name = 'total';
ANALYZE SELECT COUNT(*), SUM(i.qty) FROM order_items i
  JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
  WHERE o.total >= 1000 AND p.category IN (3, 4);

SET SESSION histogram_size = 254;
SET SESSION histogram_type = 'JSON_HB';
ANALYZE TABLE orders PERSISTENT FOR ALL;
ANALYZE SELECT COUNT(*), SUM(i.qty) FROM order_items i
  JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id
  WHERE o.total >= 1000 AND p.category IN (3, 4);

SELECT LEFT(histogram, 600) FROM mysql.column_stats
 WHERE db_name = 'shop' AND table_name = 'orders' AND column_name = 'total';

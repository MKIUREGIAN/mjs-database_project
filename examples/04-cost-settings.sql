USE shop;

SELECT engine, optimizer_row_lookup_cost, optimizer_key_lookup_cost,
       optimizer_key_next_find_cost, optimizer_disk_read_ratio
  FROM information_schema.optimizer_costs WHERE engine IN ('default', 'InnoDB');

EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';

SET SESSION optimizer_where_cost = 0.5;
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';
SET SESSION optimizer_where_cost = DEFAULT;

SET GLOBAL innodb.optimizer_row_lookup_cost = 0.2;
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';
FLUSH TABLES;
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';
SET GLOBAL innodb.optimizer_row_lookup_cost = 0.76597;
FLUSH TABLES;

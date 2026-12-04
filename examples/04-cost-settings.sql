-- 04-cost-settings.sql
-- The cost model (MariaDB 11.0+) turns every plan into a number. You can see
-- and change the constants it uses. 10% of orders: range scan or full scan?

USE shop;

-- The constants, per storage engine. InnoDB has its own row of values.
SELECT engine, optimizer_row_lookup_cost, optimizer_key_lookup_cost,
       optimizer_key_next_find_cost, optimizer_disk_read_ratio
  FROM information_schema.optimizer_costs WHERE engine IN ('default', 'InnoDB');

-- Default costs: full scan (type = ALL). Measured on our machine, the range scan is faster here.
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';

-- 1) Session variables: affect only this connection.
SET SESSION optimizer_where_cost = 0.5;      -- default 0.032: cost of checking a WHERE per row
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';   -- range now
SET SESSION optimizer_where_cost = DEFAULT;

-- 2) Engine costs: GLOBAL only, and only used by tables opened AFTER the change.
SET GLOBAL innodb.optimizer_row_lookup_cost = 0.2;
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';   -- still ALL!
FLUSH TABLES;
EXPLAIN SELECT SUM(total) FROM orders WHERE created_at >= '2025-10-18 06:00:00';   -- range now

-- Pitfall: DEFAULT is the generic default (0.130839), not InnoDB's own value.
-- Put back the number you read from information_schema.optimizer_costs instead:
SET GLOBAL innodb.optimizer_row_lookup_cost = 0.76597;
FLUSH TABLES;

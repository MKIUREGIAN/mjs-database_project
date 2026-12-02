USE optworkbench;

SELECT 'Default optimizer costs' AS step;

SELECT * FROM information_schema.optimizer_costs WHERE engine = 'DEFAULT'\G

SELECT @@optimizer_where_cost AS where_cost, @@optimizer_scan_setup_cost AS scan_setup_cost;

SELECT 'Q1 plan at default costs' AS step;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

SELECT 'Raise optimizer_where_cost to 1.0 (encourage plans reading fewer rows)' AS step;

SET SESSION optimizer_where_cost = 1.0;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

SELECT 'Raise optimizer_scan_setup_cost to discourage table scans' AS step;

SET SESSION optimizer_scan_setup_cost = 50.0;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

SELECT 'Reset to defaults' AS step;

SET SESSION optimizer_where_cost = 0.032;
SET SESSION optimizer_scan_setup_cost = 10.0;

SELECT 'Cost settings demonstrated' AS step;

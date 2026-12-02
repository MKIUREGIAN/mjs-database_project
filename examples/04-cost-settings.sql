USE optworkbench;

EXPLAIN SELECT id, region, ts, value FROM events WHERE region = 'EU' AND ts > '2026-01-01';

SET SESSION optimizer_where_cost = 1.0;
EXPLAIN SELECT id, region, ts, value FROM events WHERE region = 'EU' AND ts > '2026-01-01';

SET SESSION optimizer_where_cost = 0.032;

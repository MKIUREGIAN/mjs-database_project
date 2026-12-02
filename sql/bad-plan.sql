USE optworkbench;

SELECT 'BAD PLAN: region=US + narrow ts range' AS step;

-- The optimizer's predicted plan
EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts BETWEEN '2025-06-01' AND '2025-06-07';

-- What actually happened
ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts BETWEEN '2025-06-01' AND '2025-06-07';

-- Why the optimizer got it wrong:
--   1. region='US' is 5% of rows, but without a histogram the optimizer
--      assumes uniform distribution (33% per region).
--   2. The ts histogram buckets are wide; the 7-day range falls inside
--      one bucket, so selectivity is interpolated poorly.
--   3. Combined estimate is too low, so the optimizer picks idx_region_ts
--      expecting few lookups. In reality it reads many more rows.
--   4. A table scan (or idx_ts + filter) would read fewer rows.

-- Demonstrate the fix: force the optimizer to consider row cost more heavily
SET SESSION optimizer_where_cost = 2.0;
EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts BETWEEN '2025-06-01' AND '2025-06-07';

SET SESSION optimizer_where_cost = 0.032;  -- reset to default

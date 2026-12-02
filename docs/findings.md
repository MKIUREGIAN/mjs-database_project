## What we found

### Histogram effect on plan choice

Without a histogram on `events.region`, the optimizer assumes uniform distribution
(33% per region). After `ANALYZE TABLE events PERSISTENT FOR COLUMNS (region)`,
the optimizer sees the real skew (90% EU, 5% US, 5% APAC) and adjusts its plan.

Evidence: `sql/histograms.sql`, before/after EXPLAIN and ANALYZE output.

### Cost setting effect

Raising `optimizer_where_cost` from 0.032 to 1.0 pushes the optimizer to prefer
plans that read fewer rows. In our tests this changed the access path for Q1
from an index scan to a narrower range scan.

Evidence: `sql/costs.sql`, before/after EXPLAIN output.

### Bad plan explanation

The query in `sql/bad-plan.sql` (region='US' AND ts BETWEEN narrow range) gets
a worse plan because:
1. Without a histogram, the optimizer assumes 33% of rows match region='US' (actually 5%).
2. The ts histogram buckets are wide; the 7-day range falls inside one bucket.
3. The combined estimate is too low, so the optimizer picks idx_region_ts expecting few lookups.
4. In reality it reads many more rows than a table scan would.

Evidence: `sql/bad-plan.sql`, ANALYZE SELECT showing r_rows far above rows.

### Timing results

See `results/benchmarks.json` for the full timing data. Each query was run
5 times after 1 warm-up. Median and min/max are reported. Machine and MariaDB
version are recorded with every result.

## Limitations

- Single machine, single client — no concurrency test
- Data size is 500K rows for events, 2M for event_tags — not production scale
- Histogram bucket boundaries can still mislead if the predicate falls inside a bucket
- Optimizer Context Recorder requires MariaDB 13.1+; on 11.0 the variables do not exist

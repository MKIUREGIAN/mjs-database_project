# Reading EXPLAIN and ANALYZE SELECT — A Beginner's Guide

This document walks you through reading an execution plan, for readers who have never read one before.

## What an execution plan is

When you run a query, MariaDB's optimizer decides how to find the data: which table to start with, which index to use, whether to scan or look up, and in what order to join tables. The plan is the optimizer's chosen strategy.

`EXPLAIN` shows the predicted plan without running the query.
`ANALYZE SELECT` runs the query and shows the actual plan with real row counts.

## The two columns that matter most

| Column | Meaning |
|--------|---------|
| `rows` | Estimated rows the optimizer thinks it will read (from EXPLAIN) |
| `r_rows` | Actual rows read (from ANALYZE SELECT; "r" = real) |
| `filtered` | Estimated % of rows that pass the WHERE clause |
| `r_filtered` | Actual % that passed |

When `r_rows` is much larger than `rows`, the optimizer's estimate was wrong. That is the single most useful signal for diagnosing a slow query.

## How to read a plan, step by step

### 1. Run EXPLAIN first (no cost, no side effects)

```sql
EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';
```

Look at:
- `table`: which table is being accessed
- `type`: access method (`ALL` = full table scan, `ref` = index lookup, `range` = index range scan)
- `key`: which index was chosen (`NULL` = none)
- `rows`: how many rows the optimizer estimates
- `Extra`: additional info (`Using where`, `Using index`, `Using filesort`)

### 2. Run ANALYZE SELECT to see what actually happened

```sql
ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';
```

Compare `rows` vs `r_rows`. If `r_rows` is 10x `rows`, the optimizer underestimated.

### 3. Common access types (type column)

| Type | Meaning | Good or bad? |
|------|---------|--------------|
| `ALL` | Full table scan | Usually bad on large tables |
| `index` | Full index scan | Often bad |
| `range` | Index range scan | Usually good |
| `ref` | Index lookup by equality | Usually good |
| `const` | Single row lookup | Excellent |

### 4. When the plan is wrong

If the optimizer picks `ALL` when an index exists, or chooses the wrong join order, you can:
- Collect histogram statistics: `ANALYZE TABLE t PERSISTENT FOR COLUMNS (col);`
- Change cost settings: `SET SESSION optimizer_where_cost = 1.0;`
- Use a hint: `SELECT ... FROM t FORCE INDEX (idx_name) ...`

## Example: reading the bad-plan query

In `sql/bad-plan.sql`, the optimizer picks `idx_region_ts` for `region = 'US' AND ts BETWEEN ...`. Without a histogram it assumes 33% of rows match `region = 'US'`, but only 5% do. `ANALYZE SELECT` shows `r_rows` far above `rows` — evidence the estimate was wrong.

After `ANALYZE TABLE events PERSISTENT FOR COLUMNS (region);` (see `sql/histograms.sql`), the optimizer sees the true skew and may pick a better plan.

## Running the workbench

```bash
./setup.sh           # start MariaDB, load schema and seed
mysql -u root optworkbench < sql/queries.sql   # see EXPLAIN + ANALYZE for all queries
```

Read `docs/findings.md` for what we observed.

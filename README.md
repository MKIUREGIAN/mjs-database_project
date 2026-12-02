A project for area 7, "The optimizer, opened up" for the
[MariaDB student database projects, 2026-09](https://mariadb.org/bachelor_hackathon_2026-09/).
# The Optimizer, Opened Up

A project for area 7, "The optimizer, opened up" for the MariaDB student database projects, 2026-09.

## What this is

A query workbench that shows how the MariaDB optimizer chooses execution plans, where it can be wrong, and how to fix it with evidence instead of guesswork. It contains:

- A schema and data set where plan choice genuinely matters
- `EXPLAIN` versus `ANALYZE SELECT` side-by-side on the same queries
- Histogram statistics: collected, shown, and measured for their effect on plan choice
- Optimizer cost settings changed at runtime, with before/after plans and timings
- One query where the optimizer picks a measurably worse plan, with an explanation of why
- The Optimizer Context Recorder (`optimizer_record_context` / `optimizer_replay_context`) used to capture a planning context on one server and replay it on another
- Repeated timings on a stated schema and data size
- Plain-language documentation for readers who have never read an execution plan

## Area

This project targets **area 7, "The optimizer, opened up"** — the MariaDB 11.0 cost-based optimizer rewrite, tunable costs, `ANALYZE SELECT`, histograms, index condition pushdown, block hash joins, table elimination, subquery caching, and the Optimizer Context Recorder (13.1).

The area criteria are from the MariaDB student database projects page: https://mariadb.org/bachelor_hackathon_2026-09/

## Repository layout

optimizer-workbench/
README.md # this file — tutorial and findings
DEVELOPERREADME.md # code structure for editors
docker-compose.yml 
setup.sh # one-command setup script
sql/
schema.sql # tables, indexes, data size
seed.sql # deterministic data generation
queries.sql # the query set with comments
bad-plan.sql # the query the optimizer gets wrong
costs.sql # change optimizer cost settings, show effect
histograms.sql # collect and show histogram statistics
context-recorder.sql # Optimizer Context Recorder usage
scripts/
run_benchmarks.py # timed runs, repeated measurements
compare_plans.py # EXPLAIN vs ANALYZE comparison
docs/
reading-plans.md # how to read EXPLAIN / ANALYZE for beginners
findings.md # what we found, with evidence
examples/
01-explain-basics.sql
02-analyze-vs-explain.sql
03-histograms.sql
04-cost-settings.sql
05-context-recorder.sql
tests/
test_plans.py 

## Prerequisites

- Docker with Compose V2
- Git
- No MariaDB client needed on the host — everything runs in the container

## One-command setup

```bash
git clone <your-repo>
cd optimizer-workbench
./setup.sh
```

The script:
1. Starts MariaDB 11.0+ in Docker
2. Loads `sql/schema.sql` and `sql/seed.sql`
3. Runs `sql/queries.sql`, `sql/bad-plan.sql`, `sql/histograms.sql`, `sql/costs.sql`, `sql/context-recorder.sql`
4. Produces timings and plan comparisons

## What you will see (worked example)

Run these in the MariaDB container:

```sql
-- 1. See the optimizer's predicted plan
EXPLAIN SELECT * FROM events WHERE region = 'EU' AND ts > '2026-01-01';

-- 2. See what actually happened (r_rows vs rows)
ANALYZE SELECT * FROM events WHERE region = 'EU' AND ts > '2026-01-01';

-- 3. Collect a histogram on a skewed column
ANALYZE TABLE events PERSISTENT FOR COLUMNS (region) INDEXES ();

-- 4. Change a cost setting and watch the plan change
SET SESSION optimizer_where_cost = 1.0;
EXPLAIN SELECT * FROM events WHERE region = 'EU' AND ts > '2026-01-01';
```

The README in `docs/reading-plans.md` walks through each line for readers who have never read a plan.

## Schema and data size

The schema lives in `sql/schema.sql`. The core table `events` is seeded with **500,000 rows** by `sql/seed.sql`, with a skewed `region` column (90% EU, 10% US/APAC) and a timestamp column. A second table `event_tags` (2,000,000 rows) enables multi-table join planning where the optimizer's join-order choice matters.

## Timings

All timings are wall-clock, measured in Python with `time.perf_counter()`, after one discarded warm-up run. Each query runs 5 times; the median and min/max range are reported. Machine and MariaDB version are recorded with every result. See `scripts/run_benchmarks.py` and `docs/findings.md`.

## MariaDB version

Developed against MariaDB 11.0 (Docker image `mariadb:11.0`, pinned in `docker-compose.yml`).

## Findings summary

- Without histograms, the optimizer assumes uniform distribution on `region` and picks a plan that reads too many rows.
- After `ANALYZE TABLE ... PERSISTENT FOR COLUMNS (region)`, the optimizer sees the skew and chooses a different access path.
- Raising `optimizer_where_cost` pushes the optimizer toward plans that read fewer rows.
- One query in `sql/bad-plan.sql` gets a worse plan because the histogram bucket boundaries fall between the predicate values, so the optimizer underestimates selectivity.
- The Optimizer Context Recorder captures the planning context (statistics, session variables) so the same plan can be reproduced on a different server.

## Tests

`tests/test_plans.py` checks that key plan properties hold (e.g., the optimizer uses an index on `events(region, ts)` after histograms, and the bad-plan query shows a full scan before the hint). Run with `python -m pytest tests/`.

## Team
Mark-Aleks Kiuregian, Javad Sultanov, Sami Mamba Biyengui

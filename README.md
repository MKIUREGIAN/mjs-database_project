A project for area 7, "The optimizer, opened up" for the [MariaDB student database projects, 2026-09](https://mariadb.org/bachelor_hackathon_2026-09/).

# The Optimizer, Opened Up: a query workbench for MariaDB 13.1

A small web-shop database (2.1 million rows) built so that **the plan matters**:
the same query can take 1 ms or 1 s depending on what the optimizer picks.
Around it, six experiments that show how MariaDB's cost-based optimizer
decides, where it is wrong, and how you prove that with numbers instead of
guesses:

1. **EXPLAIN against ANALYZE** on eight queries: predicted rows next to real rows.
2. **Histograms**: no statistics, statistics without a histogram, four histogram types.
3. **Cost settings**: which knob moves the range-scan/full-scan decision, and which do nothing.
4. **A query the optimizer gets wrong**, measured, and explained from the optimizer trace.
5. **The Optimizer Context Recorder** (new in 13.1): the wrong plan reproduced on a second server that has *no data*, and where replay stops working.
6. **Features under the hood**: table elimination, subquery cache, index condition pushdown and hash join, each switched off to see what it is worth.

If you have never read a query plan, start with **[docs/reading-plans.md](docs/reading-plans.md)**.

## Contents

- [See the main result without installing anything](#see-the-main-result-without-installing-anything)
- [Findings](#findings)
- [Results](#results)
- [Run it yourself](#run-it-yourself)
- [Step through it by hand](#step-through-it-by-hand)
- [Data model and why it looks like this](#data-model-and-why-it-looks-like-this)
- [Method](#method)
- [Why MariaDB, and why these features](#why-mariadb-and-why-these-features)
- [Limitations](#limitations)
- [Repository map](#repository-map)
- [Team](#team)

## See the main result without installing anything

"Give me the 10 oldest orders that are still pending."

```sql
SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
```

```
ANALYZE ...
+--------+-------+---------------+-------------+------+-----------+----------+------------+-------------+
| table  | type  | possible_keys | key         | rows | r_rows    | filtered | r_filtered | Extra       |
+--------+-------+---------------+-------------+------+-----------+----------+------------+-------------+
| orders | index | idx_status    | idx_created | 171  | 485010.00 | 100.00   | 0.00       | Using where |
+--------+-------+---------------+-------------+------+-----------+----------+------------+-------------+
```

The optimizer walks the date index from the oldest order and expects to find
10 pending orders after reading **171** entries. It reads **485,010**. Pending
orders are all recent (an order is pending until it ships), but the optimizer
assumes they are spread evenly over time. Using the `status` index instead is
more than 25 times faster; an index on `(status, created_at)` is more than a
thousand times faster. The whole story is [finding 1](#findings).

![Oldest 10 pending orders, four ways](docs/charts/wrong_plan.png)

## Findings

Numbers are from `results/laptop-win11/` (medians of 7 runs); a second full run after a
server restart reproduces every conclusion (see the end of [Results](#results)).

**1. The optimizer walks the wrong index for `ORDER BY ... LIMIT` (wrong by about 28x).**
For the 10 oldest pending orders it can (a) fetch all pending orders through `idx_status`
and sort them, or (b) walk `idx_created` from the oldest order and stop at the 10th
pending one. The optimizer trace (`examples/06`) shows its arithmetic: `idx_status` finds
~29,114 pending rows (index dive, really 14,850), that is 5.8% of the table, so walking the
date index should hit 10 of them after 10 / 0.058 = **171** rows. ANALYZE shows it reads
**485,010**, because every pending order is at the very end of the date order. Cost: ~1 s
instead of ~36 ms. The mistake is the *independence assumption*: the optimizer has
statistics per column, so it cannot know that "pending" and "recent" go together. No
histogram or cost setting fixes this. What does: `IGNORE INDEX FOR ORDER BY (idx_created)`
(same speed as forcing `idx_status`), or better an index on `(status, created_at)` that
answers filter and order at once: **under 1 ms**. The same assumption shows up, harmlessly,
in q1 (estimates 64% of disputed orders are recent; really 100%) and q2 (estimates ~100% of
recent orders are delivered; really 0%).

**2. A histogram on a column without an index changes the join order and makes the join up to 15x faster.**
`orders.total >= 1000` matches 0.5% of orders. Without engine-independent statistics the
optimizer assumes `filtered = 100%`; with statistics but no histogram it interpolates
between min and max: (max - 1000) / (max - min) = **80%**. Either way it starts from
`products` and looks up ~150,000 orders through the join, throwing 99.5% of them away. With
a JSON_HB histogram it estimates **0.58%** (real 0.50%), starts with one scan of `orders`
and joins only the ~2,500 survivors. At 2 categories 906 ms -> 229 ms, at 8 categories
3.7 s -> 0.24 s: the bad plan grows with the number of categories, the good one stays flat
([chart](#results)). Statistics without a histogram were no better than no statistics.

**3. Histogram types are not equal.** For four range predicates on `total`, JSON_HB was within
0.1 percentage points of the truth every time; DOUBLE_PREC_HB within 0.5 points; SINGLE_PREC_HB
was off by 2x on `total < 10` (31.4% vs 15.9%) because its bucket bounds are stored with one
byte of precision. Min/max-only statistics were wrong by up to **150x** in both directions
(0.1% for a predicate that matches 15.9%). The default `histogram_type` in 13.1 is JSON_HB,
and this is why.

**4. The default cost model gives up on a range scan too early on this machine.** Forcing both
plans for "the newest N% of orders" shows the range scan on `idx_created` stays faster up to
about **18%** of the table; the optimizer switches to a full scan at **8%**. In between it
picks a plan up to ~1.9x slower (at 8%: 173 ms full scan vs 91 ms range scan). The costs assume some reads hit disk; here everything is in
the buffer pool, so a row lookup by primary key is cheaper than the model thinks. Lowering
`innodb.optimizer_row_lookup_cost` from 0.766 to **0.2** moves the switch to 20%, and the
10% query goes from a 173 ms full scan to a 112 ms range scan. `optimizer_where_cost` also
moves the switch (0.5 -> 22%), but by making *every* row more expensive to check, which is not
what is wrong. `optimizer_scan_setup_cost` needed an absurd 100,000 to matter, and
`innodb.optimizer_disk_read_ratio` did not move the switch at any value from 0 to 1.

**5. The same query shape uses different indexes for different values.** q1 (`status =
'disputed'`) uses `idx_status` (500 rows); q2 (`status = 'delivered'`, recent dates) uses
`idx_created`. Both choices are right, because the estimates come from index dives on the
actual values. A plan you see for one literal is not *the* plan of the query.

**6. Two traps when changing engine costs.** (a) `SET GLOBAL innodb.optimizer_row_lookup_cost = 0.3`
changed nothing, even on a new connection, until `FLUSH TABLES`: engine costs are copied
into a table when it is opened. (b) `SET GLOBAL innodb.optimizer_row_lookup_cost = DEFAULT`
sets **0.130839**, the generic default, not InnoDB's own starting value **0.76597**. Our first
version "restored" the costs that way and silently ran later experiments with a 6x cheaper
row lookup. The harness now saves the values from `information_schema.optimizer_costs` at
the start and puts those back (`restore_innodb_costs` in `lab/experiments.py`).

**7. The Context Recorder reproduces a plan on a server with no data, and only that plan.**
`optimizer_record_context = ON` + `EXPLAIN` stores a 77 KB SQL script for the wrong-plan query
(149 KB for the three-table join): `CREATE TABLE`, the rows of `mysql.table_stats`,
`column_stats` (with the JSON histograms) and `index_stats`, 48 `SET GLOBAL` cost variables,
the session optimizer settings, and `@opt_context`, a JSON document with every answer the
storage engine gave (row counts, `records_in_range` results, index read costs). Run on our
second, empty server, the script produces **exactly the main server's plan**, including the
wrong one, on tables with 0 rows; without the context that server chooses differently. What
it cannot do: with the context loaded, a different literal (`'shipped'`), another query, or a
new index (the "what if I add `(status, created_at)`?" question) each produce a warning
*"Failed to match the stats from replay context with the optimizer stats"* and an estimate
from the empty tables. The script also overwrote a cost we had set on the replay server
(0.5 -> 0.76597): replaying changes that server's global settings.

**8. What the hidden features are worth here.** Switched off one at a time: the subquery cache
(500 calls, 3 distinct inputs, hit ratio 99.8%) saves **7.0 s -> 17 ms**; the hash join
(`join_cache_level = 4`, BNLH) instead of a block nested loop **5.2 s -> 0.11 s**; index
condition pushdown 143 -> 21 ms; table elimination removes `customers` from the plan but only
saves ~2 ms because the eliminated lookups were cheap.

## Results

![Estimate vs reality per query](docs/charts/estimate_vs_actual.png)

![Same join, three statistics states](docs/charts/histogram_join.png)

![Selectivity estimates by histogram type](docs/charts/histogram_selectivity.png)

![Range scan vs full scan](docs/charts/cost_crossover.png)

![Optimizer features on and off](docs/charts/features.png)

The tables below are generated from the JSON by `make_report.py`; every chart above has the
same numbers as a table here or in [docs/RESULTS.md](docs/RESULTS.md).

<!-- results:start (generated by make_report.py, do not edit by hand) -->

Measured on MariaDB **13.1.2-MariaDB**, Windows-11-10.0.26200-SP0, 8 logical CPUs, buffer pool 1024 MB (all data in memory). Every time is the **median of 7 runs** after warm-up runs, ± one standard deviation, in milliseconds. Raw numbers: [`results/`](results/), all tables: [docs/RESULTS.md](docs/RESULTS.md).

**1. EXPLAIN against ANALYZE.** `rows` is the optimizer's estimate, `r_rows` what ANALYZE counted (first table of each plan).

| query | first table: access (index) | rows (est.) | r_rows (real) | time ms |
|---|---:|---:|---:|---:|
| `q1_rare_status` | orders: ref (idx_status) | 500 | 500 | 5.6 ± 0.6 |
| `q2_common_status` | orders: range (idx_created) | 10,400 | 10,400 | 21.7 ± 1.2 |
| `q3_join_small_country` | c: ref (idx_country) | 1,000 | 1,000 | 19.2 ± 0.4 |
| `q4_three_way_join` | o: ALL (-) | 500,000 | 500,000 | 230 ± 17.8 |
| `q5_group_by` | orders: ALL (-) | 500,000 | 500,000 | 432 ± 65.1 |
| `q6_pending_oldest` | orders: index (idx_created) | 171 | 485,010 | 925 ± 24.3 |
| `q7_table_elimination` | o: ref (idx_status) | 500 | 500 | 5.6 ± 0.5 |
| `q8_subquery_cache` | o: ref (idx_status) | 500 | 500 | 13.2 ± 0.8 |

**2. Histograms change the join order.** Query `q4`-style join, `orders.total >= 1000` (0.5% of orders, column not indexed) and N product categories.

| categories | no statistics | statistics, no histogram | JSON_HB histogram |
|---|---:|---:|---:|
| 1 | 456 ± 5.1<br>`p:ref(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 449 ± 10.5<br>`p:ref(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 243 ± 14.7<br>`o:ALL > i:ref(idx_order) > p:eq_ref(idx_category)` |
| 2 | 918 ± 16.3<br>`p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 906 ± 12.5<br>`p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 229 ± 7.6<br>`o:ALL > i:ref(idx_order) > p:eq_ref(PRIMARY)` |
| 4 | 1,841 ± 31.7<br>`p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 1,784 ± 9.8<br>`p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 236 ± 17.4<br>`o:ALL > i:ref(idx_order) > p:eq_ref(PRIMARY)` |
| 8 | 3,644 ± 83.2<br>`p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 3,670 ± 101<br>`p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` | 242 ± 15.0<br>`o:ALL > i:ref(idx_order) > p:eq_ref(PRIMARY)` |

Estimated share of `orders` rows (%) for one predicate, by statistics type:

| predicate | real | no stats | min/max only | SINGLE_PREC | DOUBLE_PREC | JSON_HB |
|---|---:|---:|---:|---:|---:|---:|
| `total >= 1000` | 0.49 | 100.0 | 80.1 | 0.39 | 0.78 | 0.58 |
| `total < 10` | 15.9 | 100.0 | 0.10 | 31.4 | 16.4 | 15.9 |
| `total BETWEEN 50 AND 60` | 5.06 | 100.0 | 0.20 | 10.2 | 5.47 | 5.05 |
| `total > 150` | 14.2 | 100.0 | 97.1 | 16.5 | 14.1 | 14.2 |

**3. Cost settings move the range-scan/full-scan switch.** `SELECT SUM(total) FROM orders WHERE created_at >= ?`, the newest N% of orders. On this machine a range scan stays faster up to about **18%**; with default costs the optimizer switches to a full scan already at **8%**.

| variable | value | scope | optimizer switches to full scan at % |
|---|---:|---:|---:|
| `optimizer_where_cost` | 0.01 | session | 8 |
| `optimizer_where_cost` | 0.032 | session | 8 |
| `optimizer_where_cost` | 0.1 | session | 12 |
| `optimizer_where_cost` | 0.5 | session | 22 |
| `optimizer_where_cost` | 2.0 | session | 34 |
| `optimizer_scan_setup_cost` | 10 | session | 8 |
| `optimizer_scan_setup_cost` | 1000 | session | 8 |
| `optimizer_scan_setup_cost` | 100000 | session | 18 |
| `innodb.optimizer_row_lookup_cost` | 0.2 | global + FLUSH TABLES | 20 |
| `innodb.optimizer_row_lookup_cost` | 0.3 | global + FLUSH TABLES | 16 |
| `innodb.optimizer_row_lookup_cost` | 0.76597 | global + FLUSH TABLES | 8 |
| `innodb.optimizer_row_lookup_cost` | 1.5 | global + FLUSH TABLES | 6 |
| `innodb.optimizer_disk_read_ratio` | 0.0 | global + FLUSH TABLES | 8 |
| `innodb.optimizer_disk_read_ratio` | 0.02 | global + FLUSH TABLES | 8 |
| `innodb.optimizer_disk_read_ratio` | 0.5 | global + FLUSH TABLES | 8 |
| `innodb.optimizer_disk_read_ratio` | 1.0 | global + FLUSH TABLES | 8 |

Calibrated `innodb.optimizer_row_lookup_cost = 0.2`: the 10% query goes from `ALL` 173 ± 11.7 ms to `range` 112 ± 5.7 ms.

**4. A query the optimizer gets wrong.** `SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10`

| plan | rows to read (est.) | rows read (real) | time ms |
|---|---:|---:|---:|
| optimizer: walk `idx_created` in date order | 171 | 485,010 | 992 ± 21.0 |
| FORCE INDEX (idx_status) | 29,114 | 14,850 | 35.7 ± 5.2 |
| fix: index `(status, created_at)` | - | 10 | 0.6 ± 0.0 |

The optimizer's plan is **27.8x slower** than the best alternative (our threshold for "wrong" is 1.5x).

**5. Optimizer Context Recorder.** Recorded on the main server, replayed on a second, empty server.

| query | context bytes | plan on main server | replayed on empty server | rows there | empty server, no context |
|---|---:|---:|---:|---:|---:|
| wrong plan | 77,342 | `orders:index(idx_created)` | `orders:index(idx_created)` | 0 | `orders:ref(idx_status)` |
| three table join | 148,962 | `o:ALL > i:ref(idx_order) > p:eq_ref(PRIMARY)` | `o:ALL > i:ref(idx_order) > p:eq_ref(PRIMARY)` | 0 | `p:range(idx_category) > i:ref(idx_product) > o:eq_ref(PRIMARY)` |

**6. Features under the hood, switched off one at a time.**

| feature | on (ms) | off (ms) | off / on |
|---|---:|---:|---:|
| table elimination | 7.6 ± 0.7 | 9.3 ± 1.3 | 1.2x |
| subquery cache | 17.1 ± 1.6 | 7,023 ± 2,459 | 411.7x |
| index condition pushdown | 21.2 ± 2.2 | 143 ± 24.7 | 6.8x |
| hash join | 111 ± 30.0 | 5,198 ± 211 | 46.9x |

**Repeat run.** A second complete run after a server restart (2026-12-04T18:21:33, median of 7 runs). 8 of 8 plans are the same; single query times differ by up to 39%. Per-query times: [docs/RESULTS.md](docs/RESULTS.md#repeat-run).

| experiment | run 1 | run 2 |
|---|---:|---:|
| wrong plan slowdown | 27.8x | 26.3x |
| cost: measured crossover % | 18 | 18 |
| cost: optimizer switch % | 8 | 8 |
| replay gives same plan | True | True |

<!-- results:end -->

## Run it yourself

### Requirements

- MariaDB **13.1** (developed and measured on **13.1.2**). Experiments 1-4 and 6 also run on 11.0+;
  experiment 5 needs 13.1 because the Context Recorder is new there.
- Python 3.10+ (developed on 3.12), packages in `requirements.txt` (PyMySQL, matplotlib), pytest for the tests.
- About 1.5 GB of disk and 2 GB of RAM for the two servers.

### With Docker: one command

```bash
git clone https://github.com/MKIUREGIAN/mjs-database_project.git
cd mjs-database_project
./setup.sh --run        # servers, venv, data, tests, all experiments, report  (~12 min)
```

`setup.sh` copies `.env.example` to `.env`, starts two MariaDB 13.1.2 containers
from `compose.yaml` (main on port 33306 with a 1 GB buffer pool, an **empty** replay
server on 33307), installs the Python packages into `.venv`, loads the data and runs
the tests. Without `--run` it stops after the tests. The same steps are in the `Makefile`
(`make all`).

### Without Docker (how we ran it on Windows)

Download the MariaDB 13.1.2 ZIP (Windows) or bintar (Linux) from
<https://archive.mariadb.org/mariadb-13.1.2/>, unpack it, then:

```bash
bin/mariadb-install-db --datadir=./data33306 --port=33306 --password=<your-password>
bin/mariadb-install-db --datadir=./data33307 --port=33307 --password=<your-password>
bin/mariadbd --defaults-file=./data33306/my.ini --innodb-buffer-pool-size=1G &   # main
bin/mariadbd --defaults-file=./data33307/my.ini &                                # replay, stays empty
```

Put the password into `.env` (copy `.env.example`), then:

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python load_data.py        # creates database `shop`, ~2.1M rows, about 40 s
python -m pytest           # 25 tests
python run_all.py --machine my-pc        # ~10 min, writes results/my-pc/results.json
python make_report.py --machine my-pc    # charts, docs/RESULTS.md, this README's results block
```

`python run_all.py --repeats 3` is quicker; `--only 4,5` runs only some experiments.

### Loading the data

`load_data.py` runs three files:

| file | what it does |
|---|---|
| `sql/01_schema.sql` | `DROP DATABASE IF EXISTS shop`, creates the four tables and indexes |
| `sql/02_data.sql` | generates all rows from MariaDB's Sequence engine (`seq_1_to_500000`): no RAND(), identical on every machine |
| `sql/03_stats.sql` | `ANALYZE TABLE ... PERSISTENT FOR ALL` with JSON_HB histograms, the starting state of the experiments |

No data files to download: the data *is* the SQL.

## Step through it by hand

The `examples/` folder has one file per idea, written to be pasted into the
`mariadb` client (`mariadb -h127.0.0.1 -P33306 -uroot -p shop`), with a comment
on what to look for after each statement:

| file | what you will see |
|---|---|
| [`01-explain-basics.sql`](examples/01-explain-basics.sql) | const, ref, range, ALL; the same query shape using different indexes for different values |
| [`02-analyze-vs-explain.sql`](examples/02-analyze-vs-explain.sql) | `rows` vs `r_rows` for a good and a bad estimate, and ANALYZE FORMAT=JSON |
| [`03-histograms.sql`](examples/03-histograms.sql) | `filtered` going from 100% to 80% to 0.58% and the join order flipping |
| [`04-cost-settings.sql`](examples/04-cost-settings.sql) | `information_schema.optimizer_costs`, a session and an engine cost, the FLUSH TABLES trap |
| [`05-context-recorder.sql`](examples/05-context-recorder.sql) | record on one server, replay on another |
| [`06-optimizer-trace.sql`](examples/06-optimizer-trace.sql) | the trace that explains the wrong plan, and the index that fixes it |

## Data model and why it looks like this

```
customers (100,000)            orders (500,000)                     order_items (1,500,000)      products (5,000)
  id        PK          ┌──<  id           PK                ┌──<   id          PK         ┌──  id        PK
  country   idx         │    customer_id   idx_customer ─────┘│     order_id    idx_order ─┘│   category  idx_category
  segment   (no index)  └──  status        idx_status         │     product_id  idx_product ─┘   price
                             channel       idx_channel        │     qty
                             created_at    idx_created
                             total         (no index)
```

All four tables are InnoDB. The design choices exist to give the optimizer real decisions:

- **`status` has a skewed and time-correlated distribution.** 94% `delivered`, 4% `shipped`,
  2% `cancelled`, 500 `disputed`, and 14,850 `pending` orders that are *all* among the newest 3%.
  The skew makes the choice between `idx_status` and `idx_created` depend on the literal
  (finding 5). The time correlation is real-world (pending means "not shipped yet") and is
  exactly what the optimizer cannot know: it assumes columns are independent (finding 1).
- **`total` is deliberately not indexed** and has a long tail: 99.5% of orders between 5 and
  200, 0.5% at 1,000 or more. An unindexed column is invisible to the optimizer except through
  engine-independent statistics, so it isolates what histograms add (findings 2 and 3).
- **`created_at` grows with `id`** (one order every 126 s over two years), like an
  auto-increment table in production. "The newest N%" is then a clean range, which makes the
  range-vs-full-scan crossover measurable (finding 4).
- **`customers.country` is skewed** (50% DE, 1% LU) so join order depends on the country.
- **Three order items per order and 20 product categories** give a three-table join whose
  best order depends on the selectivity of `total` (finding 2).
- **Deterministic generation** with `seq_1_to_N`, modular arithmetic and `CRC32()` instead of `RAND()`: everyone who
  loads the repository gets byte-identical data, which `tests/test_database.py` checks.
- **Size**: about 177 MB including indexes (see docs/RESULTS.md for per-table sizes). Large enough that a bad plan costs a second,
  small enough to load in under a minute and to fit in a 1 GB buffer pool, so all timings are
  in-memory timings (stated as a limitation below).

## Method

- **Machine**: one laptop, Windows 11, MariaDB 13.1.2 (official ZIP build), 1 GB buffer
  pool, client and server on the same machine. Machine details are recorded in every
  `results.json` (`meta`).
- **Timing**: wall-clock time in the Python client (`time.perf_counter`) around
  execute + fetch-all. Each measurement is **2 untimed warm-up runs, then 7 timed runs**
  (`lab/timing.py`); we report the median, min, max and standard deviation. The warm-up means
  every number is a warm-cache, in-memory number.
- **Plans** come from `EXPLAIN` (estimates) and `ANALYZE` (the same plan, executed, with
  `r_rows`, `r_filtered`). `ANALYZE FORMAT=JSON` adds subquery cache statistics.
- **"Wrong plan"**: the optimizer's plan counts as wrong only if it is at least **1.5x
  slower** than the best alternative we could force with a hint (`SLOWER_FACTOR` in
  `lab/experiments.py`).
- **Controlled variables**: experiments change one thing at a time (one statistics state,
  one cost variable) and put the server back afterwards (session variables reset, InnoDB costs
  restored from the values read at the start, test index dropped). `tests/test_report.py`
  checks that the InnoDB costs at the end equal those at the start.
- **The Results block is generated from `results/laptop-win11/results.json` by `make_report.py`.** The Findings section contains written interpretations of the measured results. `tests/test_report.py` checks that the generated Results block matches the committed data.

## Why MariaDB, and why these features

The assignment is about *reading and steering an optimizer with evidence*. MariaDB
is a good place to learn that, because it exposes more of its optimizer than most
databases, and every tool this workbench uses is built in:

| need | MariaDB feature | used in |
|---|---|---|
| predicted vs real rows, per table | `ANALYZE SELECT` (`r_rows`, `r_filtered`), `ANALYZE FORMAT=JSON` (`r_total_time_ms`, `r_engine_stats`, subquery cache hit ratio) | exp 1, 2, 4, 6 |
| statistics on columns without an index | engine-independent statistics in `mysql.column_stats`, `ANALYZE TABLE ... PERSISTENT FOR`, `use_stat_tables`, `optimizer_use_condition_selectivity` | exp 2 |
| a choice of histogram | `histogram_type` = `SINGLE_PREC_HB`, `DOUBLE_PREC_HB`, `JSON_HB` (10.8+), `histogram_size` | exp 2 |
| the cost model as data | `information_schema.OPTIMIZER_COSTS`, session costs (`optimizer_where_cost`, `optimizer_scan_setup_cost`), per-engine costs (`innodb.optimizer_row_lookup_cost`, ...) from the 11.0 cost-model rewrite | exp 3 |
| why a plan was chosen | `optimizer_trace` | exp 4 |
| a plan you can send to someone else | Optimizer Context Recorder: `optimizer_record_context`, `information_schema.OPTIMIZER_CONTEXT`, `optimizer_replay_context` (13.1) | exp 5 |
| features to switch off and measure | `optimizer_switch` (`table_elimination`, `subquery_cache`, `index_condition_pushdown`), `join_cache_level` (hash join) | exp 6 |
| reproducible data with no files | the Sequence engine (`seq_1_to_500000`) | `sql/02_data.sql` |

MySQL 8 has `EXPLAIN ANALYZE` and histograms, PostgreSQL has `EXPLAIN (ANALYZE)` and
extended statistics, but neither has a cost model you can read from a table and change
per engine, nor a recorder that turns the optimizer's whole input into a script you can
replay on an empty server. Those two are what experiments 3 and 5 are built on.

**When this is *not* the right tool**: if a query is slow because it reads a lot of data
that it really needs, no plan fixes it, and `ANALYZE` will just confirm `rows ≈ r_rows`.
And if the data is cold on disk, our in-memory measurements of the cost crossover do not
transfer: recalibrating the costs only makes sense against measurements from your own server.

## Limitations

- **One machine, in-memory, single client.** All timings are warm-cache numbers on a
  Windows laptop with the whole data set in the buffer pool and no concurrent load. A
  server reading from disk would move the range/full-scan crossover (experiment 3); that
  is the point of the cost constants, but we did not measure it. The repeat run checks
  stability on the same machine, not across machines. CI runs every experiment on Linux
  (GitHub Actions) at 3 repeats, but those runners are shared, so we do not report their times.
- **Client-side timing** includes network round trip on localhost and fetching the result
  in Python. For the fast queries (a few ms) that overhead is a visible part of the number,
  so we do not compare fast queries with each other. The smallest difference we build a
  conclusion on is the calibrated 10% query (173 ± 11.7 vs 112 ± 5.7 ms), about five
  standard deviations apart; the others are 7x or more.
- **Synthetic data.** The skew and correlations were designed on purpose. They are realistic
  in kind (pending orders are recent; amounts have a long tail) but the exact sizes are ours.
- **The cost calibration is for this query shape.** Lowering
  `innodb.optimizer_row_lookup_cost` fixed the 10% range query, but it changes every InnoDB
  plan on the server. We did not test what it does to other queries.
- **Context Recorder (13.1.2)**: replay answers only the question that was recorded. A
  different literal, another query or a new index gives a warning and an estimate based on the
  empty replay tables. The script also runs `SET GLOBAL` for 48 cost variables on the replay
  server, so do not replay on a server other people use.
- **Not covered**: index merge, rowid filters, partition pruning, `optimizer_join_limit_pref_ratio`,
  semi-join strategies beyond what the subquery query shows.

## Repository map

```
.
├── README.md                 this file
├── DEVELOPERREADME.md        how the code is structured, for editing it
├── docs/
│   ├── reading-plans.md      how to read EXPLAIN / ANALYZE, for first-time readers
│   ├── RESULTS.md            every measured table (generated)
│   └── charts/               the charts in this README (generated)
├── sql/
│   ├── 01_schema.sql         4 InnoDB tables
│   ├── 02_data.sql           deterministic data from seq_1_to_N
│   └── 03_stats.sql          JSON_HB histograms
├── examples/                 01..06, paste into the mariadb client
├── lab/                      the Python harness (queries, plans, timing, experiments, recorder, report)
├── load_data.py              step 1: build the database
├── run_all.py                step 2: run the experiments -> results/<machine>/results.json
├── make_report.py            step 3: charts, docs/RESULTS.md, README results block
├── results/laptop-win11/     the measured results behind this README
├── tests/                    pure, report-consistency and database tests
├── compose.yaml, setup.sh, Makefile, .env.example     setup
└── .github/workflows/ci.yml  CI: two MariaDB 13.1.2 containers, load, test, smoke run
```

## Team

| name | role |
|---|---|
| Mark-Aleks Kiuregian | schema and data design, histogram and cost experiments |
| Javad Sultanov | Python harness, wrong-plan and Context Recorder experiments, CI |
| Sami Mamba Biyengui | report and charts, SQL walkthroughs, beginner's guide to plans, feature experiment |

Constructor University, Databases (MDE-CO-07-B), MariaDB student database projects 2026-09.
License: MIT, see [LICENSE](LICENSE).

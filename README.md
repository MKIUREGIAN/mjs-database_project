A project for area 7, "The optimizer, opened up" for the [MariaDB student database projects, 2026-09](https://mariadb.org/bachelor_hackathon_2026-09/).

# The Optimizer, Opened Up: a query workbench for MariaDB 13.1

We built a small web-shop database (2.1 million rows) where **the plan matters**:
the same query can take 1 ms or 1 s, depending on which plan the optimizer picks.
On top of it we run six experiments. They show how MariaDB's optimizer makes its
choices, where it gets them wrong, and how to check this with measurements
instead of guessing:

1. **EXPLAIN vs ANALYZE** for eight queries: the rows the optimizer expected next to the rows it really read.
2. **Histograms**: no statistics, statistics without a histogram, and three histogram types.
3. **Cost settings**: which setting changes the choice between range scan and full scan, and which ones do nothing.
4. **A query the optimizer gets wrong**: we measure it and explain it with the optimizer trace.
5. **The Optimizer Context Recorder** (new in 13.1): we copy the wrong plan to a second server that has *no data*, and show where this stops working.
6. **Hidden features**: table elimination, subquery cache, index condition pushdown and hash join. We turn each one off and measure the difference.

Never read a query plan before? Start with **[docs/reading-plans.md](docs/reading-plans.md)**.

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

The optimizer reads the date index starting from the oldest order. It expects
to find 10 pending orders after **171** index entries. In reality it reads
**485,010**. The reason: all pending orders are recent (an order stays pending
until it ships), but the optimizer thinks they are spread evenly over time.
Using the `status` index instead is more than 25 times faster. An index on
`(status, created_at)` is more than 1000 times faster. The details are in
[finding 1](#findings).

![Oldest 10 pending orders, four ways](docs/charts/wrong_plan.png)

## Findings

All numbers come from `results/laptop-win11/` (median of 7 runs). We did a second
full run after restarting the server, and it gives the same conclusions (see the
end of [Results](#results)).

**1. The optimizer picks the wrong index for `ORDER BY ... LIMIT` (about 28x slower).**
There are two ways to get the 10 oldest pending orders:
(a) find all pending orders with `idx_status` and sort them, or
(b) read `idx_created` from the oldest order and stop at the 10th pending one.
The optimizer trace (`examples/06`) shows how it decided. It estimates 29,114
pending rows (really 14,850), which is 5.8% of the table. So it expects to hit
10 pending orders after 10 / 0.058 = **171** rows of the date index. ANALYZE
shows that it actually reads **485,010** rows, because all pending orders are
at the very end of the date order. That costs about 1 s instead of about 36 ms.

The cause is the *independence assumption*: the optimizer keeps statistics per
column, so it cannot know that "pending" and "recent" belong together. No
histogram and no cost setting fixes this. What works is
`IGNORE INDEX FOR ORDER BY (idx_created)` (as fast as forcing `idx_status`), or
better, an index on `(status, created_at)` that handles the filter and the
order at once: **under 1 ms**. The same assumption also shows up in q1 and q2,
but there it does no harm: for q1 the optimizer thinks 64% of disputed orders
are recent (really 100%), for q2 it thinks about 100% of recent orders are
delivered (really 0%).

**2. A histogram on a column without an index changes the join order and makes the join up to 15x faster.**
`orders.total >= 1000` is true for 0.5% of orders. Without statistics the
optimizer assumes that all rows match (`filtered = 100%`). With statistics but
no histogram it only knows the min and max, so it guesses
(max - 1000) / (max - min) = **80%**. In both cases it starts the join with
`products`, looks up about 150,000 orders and then throws away 99.5% of them.
With a JSON_HB histogram it estimates **0.58%** (really 0.50%). Now it starts
with one scan of `orders` and joins only the ~2,500 orders that match. For 2
categories the time goes from 906 ms to 229 ms, for 8 categories from 3.7 s to
0.24 s. The bad plan gets slower with every extra category, the good plan stays
the same ([chart](#results)). Statistics without a histogram were no better
than no statistics at all.

**3. Histogram types are not equally good.** We tested four range conditions on
`total`. JSON_HB was always within 0.1 percentage points of the real value, and
DOUBLE_PREC_HB within 0.5 points. SINGLE_PREC_HB was off by 2x for `total < 10`
(31.4% instead of 15.9%), because it stores the bucket bounds with only one byte
of precision. With only min and max, the estimates were off by up to **150x**,
both too high and too low (0.1% for a condition that matches 15.9%). The default
`histogram_type` in 13.1 is JSON_HB, and this shows why.

**4. With default costs, the optimizer gives up on the range scan too early on our machine.**
We forced both plans for "the newest N% of orders". The range scan on
`idx_created` stays faster up to about **18%** of the table, but the optimizer
already switches to a full scan at **8%**. Between those two points it picks a
plan that is up to ~1.9x slower (at 8%: 173 ms full scan vs 91 ms range scan).
The cost model expects some reads to go to disk. On our machine all data is in
memory, so looking up a row by primary key is cheaper than the model thinks.
If we lower `innodb.optimizer_row_lookup_cost` from 0.766 to **0.2**, the switch
moves to 20%, and the 10% query goes from a 173 ms full scan to a 112 ms range
scan. `optimizer_where_cost` also moves the switch (0.5 -> 22%), but it does that
by making *every* row more expensive to check, which is not the real problem.
`optimizer_scan_setup_cost` only changed something at a silly value of 100,000,
and `innodb.optimizer_disk_read_ratio` did not move the switch at all for any
value from 0 to 1.

**5. The same query can use different indexes for different values.** q1
(`status = 'disputed'`) uses `idx_status` (500 rows). q2 (`status = 'delivered'`,
recent dates) uses `idx_created`. Both are the right choice, because the
optimizer looks into the index for the actual value. So the plan you see for one
value is not *the* plan of the query.

**6. Two traps when you change engine costs.**
(a) `SET GLOBAL innodb.optimizer_row_lookup_cost = 0.3` did nothing, even on a
new connection, until we ran `FLUSH TABLES`. Engine costs are copied into a
table when the table is opened.
(b) `SET GLOBAL innodb.optimizer_row_lookup_cost = DEFAULT` sets **0.130839**,
the general default, and not InnoDB's own value **0.76597**. Our first version
"reset" the costs like this, and later experiments ran with a 6x cheaper row
lookup without us noticing. Now the code saves the values from
`information_schema.optimizer_costs` at the start and puts exactly those back
(`restore_innodb_costs` in `lab/experiments.py`).

**7. The Context Recorder can copy a plan to a server with no data, but only that one plan.**
With `optimizer_record_context = ON`, an `EXPLAIN` saves a SQL script: 77 KB for
the wrong-plan query, 149 KB for the three-table join. The script has the
`CREATE TABLE`, the rows of `mysql.table_stats`, `column_stats` (with the JSON
histograms) and `index_stats`, 48 `SET GLOBAL` cost settings, the session
optimizer settings, and `@opt_context`, a JSON document with every answer the
storage engine gave (row counts, `records_in_range` results, index read costs).
When we run this script on our second, empty server, it gives **exactly the same
plan as the main server**, including the wrong one, on tables with 0 rows.
Without the context, that server picks a different plan.

What it cannot do: with the context loaded, a different value (`'shipped'`), a
different query, or a new index (the "what if I add `(status, created_at)`?"
question) each give the warning *"Failed to match the stats from replay context
with the optimizer stats"*, and the estimate falls back to the empty tables. The
script also overwrote a cost we had set on the replay server (0.5 -> 0.76597):
replaying changes that server's global settings.

**8. What the hidden features are worth here.** We switched each one off on its
own. With the subquery cache (500 calls, 3 different inputs, hit ratio 99.8%)
the query takes **17 ms instead of 7.0 s**. Hash join (`join_cache_level = 4`,
BNLH) instead of block nested loop: **0.11 s instead of 5.2 s**. Index
condition pushdown: 21 ms instead of 143 ms. Table elimination removes
`customers` from the plan, but only saves about 2 ms, because those lookups
were cheap anyway.

## Results

![Estimate vs reality per query](docs/charts/estimate_vs_actual.png)

![Same join, three statistics states](docs/charts/histogram_join.png)

![Selectivity estimates by histogram type](docs/charts/histogram_selectivity.png)

![Range scan vs full scan](docs/charts/cost_crossover.png)

![Optimizer features on and off](docs/charts/features.png)

The tables below are made from the JSON files by `make_report.py`. Every chart
above has the same numbers in a table here or in [docs/RESULTS.md](docs/RESULTS.md).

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

- MariaDB **13.1** (we used **13.1.2**). Experiments 1-4 and 6 also work on 11.0 or newer.
  Experiment 5 needs 13.1, because the Context Recorder is new in that version.
- Python 3.10 or newer (we used 3.12) with the packages in `requirements.txt` (PyMySQL,
  matplotlib), and pytest for the tests.
- About 1.5 GB of disk and 2 GB of RAM for the two servers.

### With Docker: one command

```bash
git clone https://github.com/MKIUREGIAN/mjs-database_project.git
cd mjs-database_project
./setup.sh --run        # servers, venv, data, tests, all experiments, report  (~12 min)
```

`setup.sh` copies `.env.example` to `.env` and starts two MariaDB 13.1.2
containers from `compose.yaml`: the main server on port 33306 with a 1 GB buffer
pool, and an **empty** replay server on port 33307. Then it installs the Python
packages into `.venv`, loads the data and runs the tests. Without `--run` it
stops after the tests. The `Makefile` has the same steps (`make all`).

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

`python run_all.py --repeats 3` is faster, and `--only 4,5` runs only some of the experiments.

### Loading the data

`load_data.py` runs three files:

| file | what it does |
|---|---|
| `sql/01_schema.sql` | deletes the `shop` database if it exists, then creates the four tables and their indexes |
| `sql/02_data.sql` | makes all rows with MariaDB's Sequence engine (`seq_1_to_500000`). There is no RAND(), so everyone gets the same data |
| `sql/03_stats.sql` | `ANALYZE TABLE ... PERSISTENT FOR ALL` with JSON_HB histograms. This is the starting point of the experiments |

There are no data files to download: the SQL itself makes the data.

## Step through it by hand

The `examples/` folder has one file per topic. You paste it into the `mariadb`
client (`mariadb -h127.0.0.1 -P33306 -uroot -p shop`) and compare the output with
the table below and with the [Findings](#findings):

| file | what you will see |
|---|---|
| [`01-explain-basics.sql`](examples/01-explain-basics.sql) | const, ref, range, ALL; the same kind of query using different indexes for different values |
| [`02-analyze-vs-explain.sql`](examples/02-analyze-vs-explain.sql) | `rows` vs `r_rows` for a good and a bad estimate, and ANALYZE FORMAT=JSON |
| [`03-histograms.sql`](examples/03-histograms.sql) | `filtered` going from 100% to 80% to 0.58%, and the join order flipping |
| [`04-cost-settings.sql`](examples/04-cost-settings.sql) | `information_schema.optimizer_costs`, a session cost and an engine cost, the FLUSH TABLES trap |
| [`05-context-recorder.sql`](examples/05-context-recorder.sql) | record on one server, replay on the other |
| [`06-optimizer-trace.sql`](examples/06-optimizer-trace.sql) | the trace that explains the wrong plan, and the index that fixes it |

To replay the recorded context (example 05) on the empty server, save the script
to a file and run it there. `tail -n +2` drops the first line, which is the
EXPLAIN output (in PowerShell: `| Select-Object -Skip 1 | Set-Content context.sql`):

```bash
mariadb -h127.0.0.1 -P33306 -uroot -p shop -N --raw -e "SET optimizer_record_context=ON;
  EXPLAIN SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
  SELECT context FROM information_schema.OPTIMIZER_CONTEXT" | tail -n +2 > context.sql
mariadb -h127.0.0.1 -P33307 -uroot -p -e "DROP DATABASE IF EXISTS shop"   # start from an empty server
mariadb -h127.0.0.1 -P33307 -uroot -p < context.sql
```

The last statement of the script is the EXPLAIN. On the empty server it shows the
same plan as on the main server (`orders | index | idx_created | rows 171`).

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

All four tables use InnoDB. We designed the data so that the optimizer has real choices to make:

- **`status` is uneven and depends on time.** 94% `delivered`, 4% `shipped`, 2% `cancelled`,
  500 `disputed`, and 14,850 `pending` orders, which are *all* among the newest 3%. Because the
  values are so uneven, the choice between `idx_status` and `idx_created` depends on the value
  (finding 5). The link with time is realistic (pending means "not shipped yet"), and it is
  exactly what the optimizer cannot know, because it assumes columns are independent (finding 1).
- **`total` has no index on purpose** and has a long tail: 99.5% of orders are between 5 and
  200, 0.5% are 1,000 or more. The optimizer can only learn about a column without an index
  from engine-independent statistics, so this column shows what histograms add (findings 2 and 3).
- **`created_at` grows with `id`** (one order every 126 s over two years), like an
  auto-increment table in a real shop. "The newest N%" is then a clean range, so we can
  measure where range scan and full scan cross (finding 4).
- **`customers.country` is uneven** (50% DE, 1% LU), so the join order depends on the country.
- **Three order items per order and 20 product categories** give a three-table join where
  the best order depends on how many rows match the condition on `total` (finding 2).
- **The same data everywhere**: we use `seq_1_to_N`, modular arithmetic and `CRC32()`
  instead of `RAND()`, so everyone who loads the repository gets exactly the same rows.
  `tests/test_database.py` checks this.
- **Size**: about 177 MB with indexes (sizes per table are in docs/RESULTS.md). Big enough
  that a bad plan costs a second, small enough to load in under a minute and to fit in a
  1 GB buffer pool. So all our timings are in-memory timings (see Limitations).

## Method

- **Machine**: one laptop, Windows 11, MariaDB 13.1.2 (official ZIP), 1 GB buffer pool,
  client and server on the same machine. The machine details are saved in every
  `results.json` (`meta`).
- **Timing**: we measure the time in Python (`time.perf_counter`) around running the query
  and fetching all rows. Every measurement is **2 warm-up runs that we do not count, then
  7 timed runs** (`lab/timing.py`). We report the median, min, max and standard deviation.
  Because of the warm-up, all numbers are with a warm cache, in memory.
- **Plans** come from `EXPLAIN` (estimates) and `ANALYZE` (the same plan, really run, with
  `r_rows` and `r_filtered`). `ANALYZE FORMAT=JSON` also gives the subquery cache numbers.
- **"Wrong plan"**: we only call the optimizer's plan wrong if it is at least **1.5x
  slower** than the best other plan we could force with a hint (`SLOWER_FACTOR` in
  `lab/experiments.py`).
- **One change at a time**: each experiment changes one thing (one statistics state, one
  cost setting) and puts the server back afterwards: session settings are reset, InnoDB
  costs go back to the values read at the start, and the test index is dropped.
  `tests/test_report.py` checks that the InnoDB costs at the end are the same as at the start.
- **The result tables are not typed by hand.** `make_report.py` makes the results block from
  `results/laptop-win11/results.json`, and `tests/test_report.py` fails if the two don't
  match. The same test also checks the main claims of the Findings section against the JSON.

## Why MariaDB, and why these features

The task is about *reading and steering an optimizer with evidence*. MariaDB is a
good place to learn this, because it shows more of its optimizer than most
databases, and every tool we use is built in:

| need | MariaDB feature | used in |
|---|---|---|
| expected vs real rows, per table | `ANALYZE SELECT` (`r_rows`, `r_filtered`), `ANALYZE FORMAT=JSON` (`r_total_time_ms`, `r_engine_stats`, subquery cache hit ratio) | exp 1, 2, 4, 6 |
| statistics on columns without an index | engine-independent statistics in `mysql.column_stats`, `ANALYZE TABLE ... PERSISTENT FOR`, `use_stat_tables`, `optimizer_use_condition_selectivity` | exp 2 |
| a choice of histogram | `histogram_type` = `SINGLE_PREC_HB`, `DOUBLE_PREC_HB`, `JSON_HB` (10.8+), `histogram_size` | exp 2 |
| the cost model as data | `information_schema.OPTIMIZER_COSTS`, session costs (`optimizer_where_cost`, `optimizer_scan_setup_cost`), costs per engine (`innodb.optimizer_row_lookup_cost`, ...) from the new cost model in 11.0 | exp 3 |
| why a plan was chosen | `optimizer_trace` | exp 4 |
| a plan you can send to someone else | Optimizer Context Recorder: `optimizer_record_context`, `information_schema.OPTIMIZER_CONTEXT`, `optimizer_replay_context` (13.1) | exp 5 |
| features to switch off and measure | `optimizer_switch` (`table_elimination`, `subquery_cache`, `index_condition_pushdown`), `join_cache_level` (hash join) | exp 6 |
| the same data without data files | the Sequence engine (`seq_1_to_500000`) | `sql/02_data.sql` |

MySQL 8 has `EXPLAIN ANALYZE` and histograms, and PostgreSQL has `EXPLAIN (ANALYZE)`
and extended statistics. But neither has a cost model you can read from a table and
change per engine, and neither has a recorder that turns everything the optimizer
used into a script you can replay on an empty server. Experiments 3 and 5 are built
on exactly these two things.

**When this is *not* the right tool**: if a query is slow because it really needs to
read a lot of data, no plan will fix it, and `ANALYZE` will just show `rows ≈ r_rows`.
And if your data is on disk and not in memory, our numbers for where the range scan
stops being faster do not apply to you. Changing the costs only makes sense if you
measure on your own server.

## Limitations

- **One machine, in memory, one client.** All timings are with a warm cache on a Windows
  laptop, with all data in the buffer pool and nothing else running. A server that reads
  from disk would move the range/full-scan switch (experiment 3). That is what the cost
  settings are for, but we did not measure it. The repeat run checks that the results are
  stable on the same machine, not on other machines. CI runs every experiment on Linux
  (GitHub Actions) with 3 repeats, but those machines are shared, so we do not report
  their times.
- **Timing on the client side** includes the round trip over localhost and fetching the
  result in Python. For fast queries (a few ms) this is a noticeable part of the time, so we
  do not compare fast queries with each other. The smallest difference we draw a conclusion
  from is the calibrated 10% query (173 ± 11.7 vs 112 ± 5.7 ms), about five standard
  deviations apart. All other differences are bigger.
- **The data is made up.** We designed the uneven values and the links between columns on
  purpose. They are realistic in kind (pending orders are recent, amounts have a long tail),
  but the exact sizes are ours.
- **The cost calibration is only for this kind of query.** Lowering
  `innodb.optimizer_row_lookup_cost` fixed the 10% range query, but it changes every InnoDB
  plan on the server. We did not test what it does to other queries.
- **Context Recorder (13.1.2)**: replay only answers the question that was recorded. A
  different value, a different query or a new index gives a warning and an estimate based on
  the empty tables. The script also runs `SET GLOBAL` for 48 cost settings on the replay
  server, so do not replay on a server that other people use.
- **Not covered**: index merge, rowid filters, partition pruning,
  `optimizer_join_limit_pref_ratio`, and semi-join strategies beyond what the subquery
  query shows.

## Repository map

```
.
├── README.md                 this file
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

# DEVELOPERREADME: how the code is put together

This file is for us, the team. It explains what each file does, how the parts
call each other, and where to change things. The README is for readers of the
project; this one is for whoever edits it next.

## 1. The big picture

```
sql/01_schema.sql ─┐
sql/02_data.sql   ─┼─ load_data.py ──> MariaDB "shop" (main server, :33306)
sql/03_stats.sql  ─┘                         │
                                             │ pymysql
lab/queries.py   (what to run)               ▼
lab/plans.py     (EXPLAIN/ANALYZE)   ┌── run_all.py ──> results/<machine>/results.json
lab/timing.py    (repeated timing)   │        │
lab/experiments.py (exp 1,2,3,4,6) ──┤        │
lab/recorder.py  (exp 5) ────────────┘        │      replay server (:33307, empty)
                                              │           ▲
                                              │           └── recorder.py runs the context script there
                                              ▼
                                  make_report.py + lab/report.py
                                     ├── docs/charts/*.png
                                     ├── docs/RESULTS.md      (every table)
                                     └── README.md            (block between the results markers)
```

Three steps, each a separate command, each can be re-run on its own:

1. `python load_data.py`: build the database (about 40 s).
2. `python run_all.py`: measure, write JSON (about 10 min with 7 repeats).
3. `python make_report.py`: JSON to tables, charts, README. No database needed.

Because step 3 only reads JSON, you can change how tables or charts look
without re-running anything.

## 2. File by file

### SQL

| file | what it does | edit it when |
|---|---|---|
| `sql/01_schema.sql` | drops and creates `shop` with 4 InnoDB tables and their indexes | you want a new index or column. Keep `idx_created`, `idx_status`, `idx_category`: the experiments depend on them |
| `sql/02_data.sql` | fills the tables from `seq_1_to_N` (Sequence engine). No `RAND()`, so everyone gets identical rows | you want different skew. The comments above each INSERT say which experiment depends on which distribution |
| `sql/03_stats.sql` | collects engine-independent statistics with JSON_HB histograms on all tables | you want another default statistics state |
| `examples/01..06-*.sql` | the same experiments by hand, for the mariadb client, with comments | a query in `lab/queries.py` changes: keep both in sync |

Important data facts (tested in `tests/test_database.py`):

- `status = 'pending'`: 14,850 orders, all with id > 485,000 (the newest 3%). Experiment 4 depends on this.
- `status = 'disputed'`: 500 orders, all `channel = 'marketplace'`.
- `total >= 1000`: exactly 2,500 orders (0.5%), `total` has no index. Experiment 2 depends on this.
- `created_at` = 2024-01-01 + id × 126 s, so "newest N%" is `id > 500000 - N*5000`. Experiment 3 uses this.

### Python package `lab/`

| file | main functions | what they do |
|---|---|---|
| `config.py` | `ROOT`, `HOST`, `MAIN_PORT`, `REPLAY_PORT`, `password()` | reads `.env` (copied from `.env.example`) and environment variables. Nothing secret in code |
| `db.py` | `connect(port, database)` | PyMySQL connection, autocommit on, `MULTI_STATEMENTS` on (needed to run a context script in one call) |
| | `run_file(conn, path)`, `split_sql(text)` | run one of our `.sql` files statement by statement. Our files have no `;` inside strings, so a regex split is enough |
| | `execute`, `rows_as_dicts`, `scalar` | three small shortcuts so experiment code stays readable |
| `queries.py` | `QUERIES` | the 8 queries of experiment 1, each with a `look_for` note that ends up in docs/RESULTS.md |
| | `HISTOGRAM_JOIN`, `SELECTIVITY_PREDICATES`, `RANGE_SCAN`, `WRONG_PLAN_*` | the queries of experiments 2, 3, 4 |
| `plans.py` | `compare(conn, sql)` | runs EXPLAIN and ANALYZE, returns one dict per table: rows, r_rows, ratio, filtered, r_filtered, Extra |
| | `plan_shape(plan)` | `"o:ALL > i:ref(idx_order)"`. Used everywhere to say "same plan / different plan" |
| | `analyze_json`, `explain_json`, `find_key` | FORMAT=JSON output and a helper to dig a key out of it (subquery cache, filtered, trace parts) |
| `timing.py` | `time_query(conn, sql, repeats, warmup)` | runs the query `warmup` times untimed, then `repeats` times timed, returns median, min, max, stdev, cv |
| `experiments.py` | `plan_vs_actual` (exp 1) | `compare` + `time_query` + subquery cache info for each query |
| | `histogram_effect` (exp 2) | `_set_stats_state` puts `orders` into one of: no statistics / statistics without histogram / a histogram type. Then the join at 1, 2, 4, 8 categories, and the selectivity estimate of 4 predicates for each histogram type |
| | `cost_effect` (exp 3) | a) forces range and full scan at 2..40% to find the real crossover; b) finds the optimizer's switch point (`switch_point`) for each session variable value; c) the same for InnoDB engine costs (GLOBAL + FLUSH TABLES); d) calibration: applies the best `row_lookup_cost` and times the 10% query before and after. Restores InnoDB costs in `finally` |
| | `wrong_plan` (exp 4) | times the optimizer's plan against two hinted plans, takes the optimizer trace, then adds the composite index, times again and drops it |
| | `feature_toggles` (exp 6) | for each entry of `FEATURES`: plan + time with the feature on and off |
| `recorder.py` | `record(conn, sql)` | `optimizer_record_context = ON`, EXPLAIN, read the script from `information_schema.OPTIMIZER_CONTEXT` |
| | `run_script(conn, script)` | runs a multi-statement script, returns the EXPLAIN result sets |
| | `capture_and_replay(sql)` | record on main, replay on the empty server, compare plan shapes, also EXPLAIN on the empty server without context |
| | `limits(...)` | loads the context once, then asks other questions (other literal, other query, new index) and collects the warnings |
| `report.py` | `readme_block(results, repeat=None)` | the Markdown block for the README. **The generated Results block in the README is built from these functions.**. With a second run it adds a short repeat-run table |
| | `full_report(results, repeat=None)` | docs/RESULTS.md, with per-query times of both runs at the end |
| | `repeat_rows`, `repeat_conclusions` | run 1 next to run 2: per-query medians, and the headline numbers |
| | `update_readme`, `readme_block_in` | replace / read the part between `<!-- results:start ... -->` and `<!-- results:end -->` |

### Scripts in the root

| file | what it does |
|---|---|
| `load_data.py` | runs `sql/01..03` on the main server. `--no-stats` skips 03 |
| `run_all.py` | runs the experiments, prints a one-line summary each, writes `results/<machine>/results.json`. Options: `--repeats`, `--machine`, `--only 1,4` (a partial run merges into the existing JSON) |
| `make_report.py` | the six charts (`chart_*` functions), docs/RESULTS.md, README block |
| `setup.sh`, `Makefile`, `compose.yaml` | setup for Docker users (see README "Run it yourself") |
| `.github/workflows/ci.yml` | GitHub Actions: two MariaDB 13.1.2 service containers, load data, all tests, a 3-repeat run of every experiment, report build. Results are uploaded as an artifact, not committed |

### Tests

| file | needs a server? | checks |
|---|---|---|
| `tests/test_pure.py` | no | SQL splitting, timing statistics, plan_shape, find_key, context-script parsing, query set sanity |
| `tests/test_report.py` | no | **README block and docs/RESULTS.md equal what `make_report.py` would generate from the committed JSON**, and the claims in the README Findings hold in that JSON |
| `tests/test_database.py` | main (+ replay for the last test) | row counts, deterministic data, the skew facts above, the wrong plan still happens, the histogram still flips the join, replay gives the same plan |

Database tests are skipped, not failed, when no server is reachable (see `tests/conftest.py`).

## 3. Recipes

**Add a query to experiment 1.** Add an entry to `QUERIES` in `lab/queries.py`
with `sql` and `look_for`. Add it to `examples/01` or `02` if it teaches
something. Re-run `python run_all.py --only 1` and `python make_report.py`.

**Change the data skew.** Edit `sql/02_data.sql`, run `python load_data.py`,
then `python -m pytest tests/test_database.py`: the tests tell you which
experiment assumptions you broke. Then re-run everything.

**Add an optimizer feature to experiment 6.** Append a tuple
`(name, query, setting_off, setting_on)` to `FEATURES` in `lab/experiments.py`.

**Try another cost variable.** In `cost_effect`, session variables go in the
first list, engine variables (`innodb.*`) in the second. Engine variables need
`SET GLOBAL` and `FLUSH TABLES`, and must be restored with the saved value, never
`= DEFAULT` (finding 6 in the README).

**Run on another machine and keep both results.**
`python run_all.py --machine other-pc` then `python make_report.py --machine other-pc`.
The README shows whichever machine you built the report from last; `tests/test_report.py`
compares it with `results/laptop-win11/` (and the second run with `results/laptop-win11-run2/`),
so change `RESULTS` and `REPEAT` there if you switch. `make_report.py --repeat <machine>` picks the second run.

**Change a chart.** Only `make_report.py`. Colours are the constants at the top
(three categorical colours, greys for text and grid). Re-run `python make_report.py`, no database needed.

## 4. Conventions

- No user input ever reaches SQL. Values that change (dates in experiment 3) are
  passed as parameters (`%s`). Names that are formatted into SQL (variable names,
  fixed predicates, table names) come from constant lists in the code.
- Every experiment leaves the server as it found it: session variables are set
  back, the composite index is dropped, InnoDB costs are restored from the values
  saved at the start, and `orders` statistics end in the JSON_HB state.
- The root password lives only in `.env` (not committed) or the CI environment.
- Times are milliseconds, medians of `--repeats` runs after warm-up runs, with stdev.

## 5. Team roles

| person | parts |
|---|---|
| Mark-Aleks Kiuregian | schema and data design (`sql/`), experiments 2 and 3 |
| Javad Sultanov | harness (`lab/`, `run_all.py`), experiments 4 and 5, CI |
| Sami Mamba Biyengui | report and charts (`make_report.py`, `lab/report.py`), examples, docs/reading-plans.md, experiment 6 |

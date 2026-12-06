# Reading a plan, for someone who has never read one

This page explains every column you see in `EXPLAIN` and `ANALYZE` output in
this repository, using our own `shop` database. Load it first
(`python load_data.py`), then open the `mariadb` client and type along.

## 1. What a plan is

SQL says *what* you want, not *how* to get it. For

```sql
SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';
```

MariaDB could read all 500,000 orders and check both conditions, or use the
index on `status` and look at the 500 disputed orders only, or use the index on
`created_at` and look at ~290,000 recent orders. The **optimizer** estimates the
cost of every option and picks the cheapest. That choice is the **plan**.

- `EXPLAIN <query>` shows the plan. The query is **not** run. Instant.
- `ANALYZE <query>` runs the query and shows the plan **plus what really happened**.

## 2. The columns, one by one

```
MariaDB [shop]> EXPLAIN SELECT id, total FROM orders WHERE status = 'disputed' AND created_at > '2025-06-01';
+----+-------------+--------+------+------------------------+------------+---------+-------+------+------------------------------------+
| id | select_type | table  | type | possible_keys          | key        | key_len | ref   | rows | Extra                              |
+----+-------------+--------+------+------------------------+------------+---------+-------+------+------------------------------------+
|  1 | SIMPLE      | orders | ref  | idx_status,idx_created | idx_status | 42      | const | 500  | Using index condition; Using where |
+----+-------------+--------+------+------------------------+------------+---------+-------+------+------------------------------------+
```

| column | what it means | in this example |
|---|---|---|
| `id` | which SELECT the row belongs to. Subqueries get their own id. | 1, only one SELECT |
| `select_type` | `SIMPLE`, `PRIMARY` (outer query), `SUBQUERY`, `DEPENDENT SUBQUERY` (re-run per outer row) ... | SIMPLE |
| `table` | the table read in this step. **Rows are listed in the order the tables are read.** | orders |
| `type` | **how** the table is read, see section 3 | `ref`: index lookup on one value |
| `possible_keys` | indexes that could be used | two candidates |
| `key` | the index actually chosen. `NULL` = no index | idx_status |
| `key_len` | bytes of the index used. With a multi-column index this tells you how many columns were used | 42 = VARCHAR(10) in utf8mb4 + 2 |
| `ref` | what is compared with the index: `const` (a literal), or a column of an earlier table in a join | const |
| `rows` | **estimated** rows read from this table (per lookup, in a join) | 500 |
| `Extra` | additional steps, see section 4 | |

`ANALYZE` adds four columns:

| column | meaning |
|---|---|
| `r_rows` | rows **really** read (average per lookup in a join) |
| `filtered` | estimated % of the read rows that pass the WHERE conditions on this table |
| `r_filtered` | % that **really** passed |

(Plain `EXPLAIN` in MariaDB does not print `filtered`; use `ANALYZE` or `EXPLAIN FORMAT=JSON`.)

**The single most useful habit: compare `rows` with `r_rows`, and `filtered` with
`r_filtered`.** If they are close, the optimizer knew what it was doing and a
slow query needs a different index or less data. If they are far apart, the
optimizer chose with wrong numbers, and the fix is to give it better numbers
(statistics, histograms) or to take the decision away from it (an index that
fits the query, or a hint).

## 3. Access types (`type`), best to worst

| type | meaning | example in this repo |
|---|---|---|
| `const` | at most one row, via primary key or unique index | `WHERE id = 250000` |
| `eq_ref` | in a join: exactly one row per row of the previous table (primary key) | `p:eq_ref(PRIMARY)` in the histogram join |
| `ref` | all rows with one value of a non-unique index | `status = 'disputed'` |
| `range` | an index range: `>`, `BETWEEN`, `IN (...)` | `created_at > '2025-12-15'` |
| `index` | **the whole index**, in index order. Usually chosen to avoid a sort. | the wrong plan: `idx_created` for `ORDER BY created_at LIMIT 10` |
| `ALL` | the whole table | `created_at >= '2025-07-01'` (25% of rows) |
| `hash_ALL` | whole table into a hash table for a hash join | experiment 6, `join_cache_level = 4` |

"Worst" is not "wrong": reading 25% of a table through an index means a random
lookup per row, so a plain `ALL` scan in storage order is faster. Experiment 3
measures exactly where that switch is on our machine (about 20%).

## 4. The `Extra` column

| text | meaning |
|---|---|
| `Using where` | a condition is checked after the row was read |
| `Using index` | everything needed is in the index; the table row is never read (covering index) |
| `Using index condition` | **index condition pushdown**: part of the WHERE is checked on the index entry *before* reading the row |
| `Using filesort` | the result is sorted after reading. Not a file, despite the name, unless it is big |
| `Using temporary` | a temporary table, typical for GROUP BY on a non-indexed column |
| `Using join buffer (flat, BNL join)` | block nested loop: rows of the previous table are buffered, this table is scanned once per buffer |
| `Using join buffer (flat, BNLH join)` | the same, but with a hash table: a **hash join** |
| `Using rowid filter` | a second index builds a filter of row ids before the main index is read |

## 5. Reading a join

```
table  type    key          rows   r_rows  filtered  r_filtered
p      range   idx_category  500    500     100       100
i      ref     idx_product   300    300.27  100       100
o      eq_ref  PRIMARY       1      1       80.07     0.47
```

The displayed plan is the **no-histogram plan**. Read it top-down as nested loops: for each of the 500 products, read ~300 order items, and for each item look up its order (1 row) and check `total >= 1000`. That is 150,000 order lookups, of which only 0.47% survive. The optimizer expected 80% to survive (`filtered`), so it underestimated how selective the condition was. With a `JSON_HB` histogram, it estimates the real share much more accurately (about 0.5%) and changes the join order to start from `orders`. The query then takes about a quarter of the time (experiment 2).

## 6. When the plan is wrong: a checklist

1. `ANALYZE` the query. Find the table where `rows`/`r_rows` or `filtered`/`r_filtered` disagree most.
2. Is the column in the condition indexed? If not, the optimizer only knows it from
   **engine-independent statistics**: `ANALYZE TABLE t PERSISTENT FOR COLUMNS (col) INDEXES ()`.
   With `histogram_type = 'JSON_HB'` it also learns the distribution (examples/03).
3. Two conditions that depend on each other (all pending orders are recent)? The
   optimizer multiplies selectivities as if they were independent. No statistic
   fixes that. An index that covers both, e.g. `(status, created_at)`, does (examples/06).
4. Is the plan right for a cold disk but wrong for your all-in-memory server?
   That is the cost model, not the estimates: see `information_schema.optimizer_costs`
   and examples/04.
5. Want to know *why* it chose? `SET optimizer_trace = 'enabled=on'`, run the query,
   `SELECT trace FROM information_schema.optimizer_trace` (examples/06).
6. Need someone else to look at it without your data? Record the context
   (MariaDB 13.1, examples/05) and send the script.

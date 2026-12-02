A project for area 7, "The optimizer, opened up" for the  [MariaDB student database projects, 2026-09](https://mariadb.org/bachelor_hackathon_2026-09/.)
# The Optimizer, Opened Up

## What this project does

This project builds a MariaDB query workbench that shows how the optimizer chooses execution plans, how its estimates compare with reality, and how statistics and cost settings change its decisions.

## What you will learn

- How to read `EXPLAIN`
- How `ANALYZE SELECT` reveals actual rows read with `r_rows`
- How histograms improve row estimates on skewed data
- How optimizer cost settings change the chosen plan
- How to identify and explain a query where the optimizer chooses badly
- How the Optimizer Context Recorder captures and replays a planning context

## MariaDB version

Developed against MariaDB 11.0 or newer. The Optimizer Context Recorder requires MariaDB 13.1 or newer.

## Quick start

```bash
git clone [https://github.com/MKIUREGIAN/mjs-database_project.git](https://github.com/MKIUREGIAN/mjs-database_project.git)
cd mjs-database_project
docker compose up -d --wait
./setup.sh
```

## Schema and data size

| Table | Rows | Purpose |
|---|---:|---|
| `events` | 500,000 | Skewed `region` column and timestamp range |
| `event_tags` | 2,000,000 | Multi-table join planning |
| `daily_summary` | 1,000 | Aggregation and table-elimination examples |

## What to run

```bash
docker compose exec db mariadb -uroot -p optworkbench < sql/queries.sql
docker compose exec db mariadb -uroot -p optworkbench < sql/bad-plan.sql
docker compose exec db mariadb -uroot -p optworkbench < sql/histograms.sql
docker compose exec db mariadb -uroot -p optworkbench < sql/costs.sql
docker compose exec db mariadb -uroot -p optworkbench < sql/context-recorder.sql
python scripts/run_benchmarks.py
python scripts/compare_plans.py
python -m pytest tests/
```

## Results

Put a table here after you run the benchmarks.

| Query | Median time | Min | Max | Runs |
|---|---:|---:|---:|---:|
| Q1 filtered select |  |  |  | 5 |
| Q2 rare region |  |  |  | 5 |
| Q3 join |  |  |  | 5 |
| Q4 aggregate |  |  |  | 5 |
| Q5 subquery |  |  |  | 5 |
| Q6 bad plan |  |  |  | 5 |

## Findings

Write the actual findings after running the experiments. Do not claim results before measuring them.

## Repository map

.
├── backend/                  FastAPI application
│   └── app/
│       ├── api/              routes, schemas, dependencies
│       ├── db/               models, repositories, vector SQL, maintenance
│       ├── generators/       optional LLM generation
│       └── services/         ingestion, chunking, embeddings, search, RAG
├── frontend/                 React + TypeScript application
├── database/schema/          MariaDB schema + VECTOR INDEX DDL
├── data/
│   ├── raw/                  reproducible Wikipedia snapshots
│   ├── ground_truth/         40-question retrieval ground truth
│   ├── prebuilt/             portable JSON + mariadb-client SQL corpus snapshots
│   └── manifest.json         corpus/index configuration
├── experiments/              benchmark/evaluation harnesses
│   └── results/              machine-readable result JSON + Ubuntu cross-machine runs
├── scripts/                  ingest/index/demo/search utilities
├── sql/
│   └── examples.sql          pasteable MariaDB vector-search walkthrough
├── tests/                    backend unit/integration tests + CI fixture
├── examples/
│   ├── 01-explain-basics.sql
│   ├── 02-analyze-vs-explain.sql
│   ├── 03-histograms.sql
│   ├── 04-cost-settings.sql
│   └── 05-context-recorder.sql
│
├── tests/
│   └── test_plans.py
└── results/
    └── benchmarks.json

## Team

Mark-Aleks Kiuregian, Javad Sultanov, Sami Mamba Biyengui

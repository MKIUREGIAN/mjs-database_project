| File | Rows | 
|---|---|
| lab/config.py | Reads .env, defines ports and database name | 
| lab/db.py |pymysql connection, .sql file runner, row helpers | 
| lab/queries.py | The query set and the two special queries|
| lab/plans.py | EXPLAIN and ANALYZE pairing, estimate/actual ratio | 
| lab/timing.py | Repeated timing with warm-up and statistics | 
| lab/experiments.py | The four experiments |
| lab/recorder.py | Context capture on main, replay on the second server |
| lab/report.py | JSON and Markdown writers |
| run_all.py | Runs everything, writes results/ |
| tests/ | Pure tests need no server, database tests skip if it is down |

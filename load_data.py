from lab.db import connect, run_file
from lab.config import ROOT

conn = connect(database=None)
for name in ("01_schema.sql", "02_data.sql", "03_stats.sql"):
    n = run_file(conn, str(ROOT / "sql" / name))
    print(name, n, "statements")
conn.close()

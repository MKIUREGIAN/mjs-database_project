"""Create the shop database and load the data (~2.1 million rows, about 30 s).

    python load_data.py            # schema + data + statistics with histograms
    python load_data.py --no-stats # leave engine-independent statistics empty
"""
import argparse
import time

from lab.config import ROOT
from lab.db import connect, run_file, scalar


parser = argparse.ArgumentParser(description="Create the shop database and load the data.")
parser.add_argument("--no-stats", action="store_true",
                    help="skip sql/03_stats.sql (no engine-independent statistics)")
args = parser.parse_args()

files = ["01_schema.sql", "02_data.sql"]
if not args.no_stats:
    files.append("03_stats.sql")



conn = connect(database=None)
print("connected to MariaDB", scalar(conn, "SELECT VERSION()"))
for name in files:
    t0 = time.time()
    n = run_file(conn, str(ROOT / "sql" / name))
    print(f"  {name}: {n} statements, {time.time() - t0:.1f} s")

for t in ("customers", "products", "orders", "order_items"):
    print(f"  shop.{t}: {scalar(conn, f'SELECT COUNT(*) FROM shop.{t}'):,} rows")
conn.close()

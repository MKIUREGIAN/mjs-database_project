"""Run every experiment and write results/<machine>/results.json.

    python run_all.py                     # full run, 7 timed repeats per query (~10 min)
    python run_all.py --repeats 3         # quicker
    python run_all.py --machine my-laptop # name of the results folder
    python run_all.py --only 1,4          # only some experiments

Then `python make_report.py` turns the JSON into tables, charts and the README block.
"""
import argparse
import datetime
import json
import os
import platform

from lab import experiments, recorder
from lab.config import ROOT
from lab.db import connect, scalar, rows_as_dicts
from lab.queries import WRONG_PLAN_QUERY, HISTOGRAM_JOIN
from lab.report import write_json



def machine_info(conn):
    tables = rows_as_dicts(conn, "SELECT table_name, table_rows, data_length, index_length "
                                 "FROM information_schema.tables WHERE table_schema = 'shop' ORDER BY table_name")
    return {"mariadb": scalar(conn, "SELECT VERSION()"),
            "os": platform.platform(), "cpu": platform.processor() or platform.machine(),
            "cpu_count": os.cpu_count(), "python": platform.python_version(),
            "innodb_buffer_pool_mb": int(scalar(conn, "SELECT @@innodb_buffer_pool_size")) // (1024 * 1024),
            "rows": {t: scalar(conn, f"SELECT COUNT(*) FROM {t}")   # t comes from the fixed tuple
                     for t in ("customers", "products", "orders", "order_items")},
            "tables": tables,
            "started": datetime.datetime.now().isoformat(timespec="seconds")}




def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=7)
    ap.add_argument("--machine", default="laptop-win11")
    ap.add_argument("--only", default="1,2,3,4,5,6")
    args = ap.parse_args()
    only = set(args.only.split(","))

    conn = connect()
    results = {"meta": machine_info(conn)}
    results["meta"]["repeats"] = args.repeats
    results["meta"]["machine"] = args.machine

    if "1" in only:
        print("1 EXPLAIN vs ANALYZE")
        results["plan_vs_actual"] = experiments.plan_vs_actual(conn, args.repeats)
    if "2" in only:
        print("2 histograms")
        results["histograms"] = experiments.histogram_effect(conn, args.repeats)
    if "3" in only:
        print("3 cost settings")
        results["costs"] = experiments.cost_effect(conn, args.repeats)
    if "4" in only:
        print("4 wrong plan")
        results["wrong_plan"] = experiments.wrong_plan(conn, args.repeats)
    if "5" in only:
        print("5 context recorder")
        results["context_recorder"] = {
            "wrong_plan": recorder.capture_and_replay(WRONG_PLAN_QUERY),
            "three_table_join": recorder.capture_and_replay(HISTOGRAM_JOIN.format(cats="3,4")),
            "limits": recorder.limits(
                WRONG_PLAN_QUERY,
                WRONG_PLAN_QUERY.replace("'pending'", "'shipped'"),
                "SELECT COUNT(*) FROM orders WHERE created_at > '2025-06-01'",
                "ALTER TABLE orders ADD INDEX idx_status_created (status, created_at)"),
        }
        for k in ("wrong_plan", "three_table_join"):
            r = results["context_recorder"][k]
            print(f"  {k}: same plan on empty server = {r.get('same_plan')} {r.get('error', '')}")
    if "6" in only:
        print("6 optimizer features on/off")
        results["features"] = experiments.feature_toggles(conn, args.repeats)

    results["meta"]["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    path = ROOT / "results" / args.machine / "results.json"
    if path.exists() and only != {"1", "2", "3", "4", "5", "6"}:
        # partial run: keep the experiments we did not repeat
        old = json.loads(path.read_text())
        old.update(results)
        results = old
    write_json(results, path)
    print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()

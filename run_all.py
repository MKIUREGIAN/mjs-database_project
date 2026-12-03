import platform
from lab.db import connect, scalar
from lab import experiments, report

conn = connect()
results = {
    "meta": {"mariadb": scalar(conn, "SELECT VERSION()"), "os": platform.platform(),
             "python": platform.python_version(), "repeats": 7, "warmup": 2,
             "rows": {t: scalar(conn, f"SELECT COUNT(*) FROM {t}")
                      for t in ("customers", "products", "orders", "order_items")}},
    "plan_vs_actual": experiments.plan_vs_actual(conn),
    "histograms": experiments.histogram_effect(conn),
    "costs": experiments.cost_effect(conn),
    "wrong_plan": experiments.wrong_plan(conn),
    "context_recorder": experiments.context_recorder(),
}
report.write_json(results)
report.write_markdown(results)
print("wrote results/results.json and results/results.md")

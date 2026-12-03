import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

res = json.load(open("results/results.json"))
names, est, act = [], [], []
for n, r in res["plan_vs_actual"].items():
    p = r["plan"][0]
    if p["rows"] and p["r_rows"] is not None:
        names.append(n.split("_")[0]); est.append(p["rows"]); act.append(p["r_rows"])
x = range(len(names))
plt.figure(figsize=(8, 4))
plt.bar([i - 0.2 for i in x], est, 0.4, label="estimated (EXPLAIN rows)")
plt.bar([i + 0.2 for i in x], act, 0.4, label="actual (ANALYZE r_rows)")
plt.xticks(list(x), names); plt.yscale("log"); plt.ylabel("rows (log)"); plt.legend()
plt.tight_layout(); plt.savefig("results/estimate_vs_actual.png", dpi=150)
print("wrote results/estimate_vs_actual.png")

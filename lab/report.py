import json
import os


def write_json(results, path="results/results.json"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(results, f, indent=2, default=str)


def write_markdown(results, path="results/results.md"):
    L = ["| Query | est. rows | actual rows | ratio | median s | min s | max s | stdev s |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, r in results["plan_vs_actual"].items():
        p, t = r["plan"][0], r["timing"]
        ratio = f"{p['ratio']:.1f}" if p["ratio"] is not None else "n/a"
        L.append(f"| {name} | {p['rows']} | {p['r_rows']} | {ratio} | {t['median']:.4f} | "
                 f"{t['min']:.4f} | {t['max']:.4f} | {t['stdev']:.4f} |")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

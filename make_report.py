"""Read results/<machine>/results.json and produce
    docs/RESULTS.md       every table
    docs/charts/*.png     the charts shown in the README
    README.md             the block between the results markers is replaced

    python make_report.py                      # uses results/laptop-win11
    python make_report.py --machine my-laptop
"""
import argparse
import json

import matplotlib
matplotlib.use("Agg")   # no window, just files
import matplotlib.pyplot as plt

from lab.config import ROOT
from lab.report import readme_block, full_report, update_readme, histogram_summary, STATE_NAMES


# Colours: three categorical slots, text and grid in greys (see DEVELOPERREADME, "Charts").
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False})



def save(fig, name):
    path = ROOT / "docs" / "charts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print("wrote", path.relative_to(ROOT))





def chart_estimates(r):
    names = list(r["plan_vs_actual"])
    est = [r["plan_vs_actual"][q]["plan"][0]["rows"] or 1 for q in names]
    real = [max(r["plan_vs_actual"][q]["plan"][0]["r_rows"] or 0, 1) for q in names]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = range(len(names))
    ax.bar([i - 0.2 for i in x], est, 0.38, color=BLUE, label="rows (EXPLAIN estimate)")
    ax.bar([i + 0.2 for i in x], real, 0.38, color=ORANGE, label="r_rows (ANALYZE, real)")
    ax.set_yscale("log")
    ax.set_xticks(list(x), [q.split("_")[0] for q in names])
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("rows, first table of the plan (log)")
    ax.set_title("Estimate vs reality per query", loc="left", color=TEXT)
    i6 = names.index("q6_pending_oldest")
    ax.set_ylim(top=max(real) * 40)
    ax.annotate(f"q6: {est[i6]:,.0f} expected,\n{real[i6]:,.0f} read", (i6 + 0.2, real[i6]),
                xytext=(i6 + 0.7, real[i6] * 4), color=TEXT, fontsize=9,
                arrowprops={"arrowstyle": "-", "color": MUTED})
    ax.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.1))
    save(fig, "estimate_vs_actual.png")



def chart_histograms(r):
    hs = histogram_summary(r)
    cats = sorted(hs)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for state, color, marker in (("no_eits", ORANGE, "o"), ("eits_no_histogram", BLUE, "s"), ("JSON_HB", AQUA, "D")):
        y = [hs[c][state]["timing"]["median_ms"] for c in cats]
        err = [hs[c][state]["timing"]["stdev_ms"] for c in cats]
        ax.errorbar(cats, y, yerr=err, color=color, marker=marker, markersize=6, linewidth=2, capsize=3,
                    label=STATE_NAMES[state])
        ax.annotate(f"{y[-1]:,.0f} ms", (cats[-1], y[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", color=TEXT, fontsize=9)
    ax.set_xticks(cats)
    ax.set_xlabel("product categories in the filter")
    ax.set_ylabel("median time, ms")
    ax.set_title("Same join, three statistics states", loc="left", color=TEXT)
    ax.set_xlim(0.5, cats[-1] + 1.6)
    ax.legend(loc="upper left")
    save(fig, "histogram_join.png")

def chart_selectivity(r):
    sel = r["histograms"]["selectivity"]
    preds = list(dict.fromkeys(s["predicate"] for s in sel))
    states = ["eits_no_histogram", "SINGLE_PREC_HB", "JSON_HB"]
    colors = {"eits_no_histogram": BLUE, "SINGLE_PREC_HB": ORANGE, "JSON_HB": AQUA}
    fig, ax = plt.subplots(figsize=(8, 3.8))
    w = 0.2
    for i, p in enumerate(preds):
        real = [s["real_pct"] for s in sel if s["predicate"] == p][0]
        ax.plot([i - 0.42, i + 0.42], [real, real], color=TEXT, linewidth=2, label="real share" if i == 0 else None)
        for k, st in enumerate(states):
            est = [s["estimated_pct"] for s in sel if s["predicate"] == p and s["state"] == st][0]
            ax.bar(i + (k - 1) * (w + 0.03), max(est, 0.05), w, color=colors[st],
                   label=STATE_NAMES[st] if i == 0 else None)
    ax.set_yscale("log")
    ax.set_xticks(range(len(preds)), preds)
    ax.set_ylabel("estimated % of orders (log)")
    ax.set_title("Selectivity estimates on the non-indexed column orders.total", loc="left", color=TEXT)
    ax.legend(loc="upper center", ncol=2, fontsize=8, bbox_to_anchor=(0.5, -0.12))
    save(fig, "histogram_selectivity.png")



def chart_costs(r):
    c = r["costs"]
    x = [m["pct"] for m in c["measured"]]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.plot(x, [m["range_ms"] for m in c["measured"]], color=BLUE, linewidth=2, marker="o", markersize=5,
            label="range scan on idx_created (forced)")
    ax.plot(x, [m["full_ms"] for m in c["measured"]], color=ORANGE, linewidth=2, marker="s", markersize=5,
            label="full table scan (forced)")
    top = max(m["range_ms"] for m in c["measured"])
    ax.set_ylim(0, top * 1.15)
    for value, label, color in ((c["default_switch_pct"], "optimizer switches\nto full scan\n(default costs)", MUTED),
                                (c["measured_crossover_pct"], "real crossover\n(measured)", TEXT)):
        ax.axvline(value, color=color, linestyle="--", linewidth=1)
        ax.text(value + 0.4, top * 1.12, label, color=TEXT, fontsize=9, va="top")
    cal = c["calibration"]
    cal_switch = [e["switch_pct"] for e in c["engine"] if e["variable"] == "innodb.optimizer_row_lookup_cost"
                  and e["value"] == cal["row_lookup_cost"]][0]
    ax.axvline(cal_switch, color=AQUA, linestyle=":", linewidth=1.5)
    ax.text(cal_switch + 0.4, top * 0.04, f"optimizer switch with\ninnodb.optimizer_row_lookup_cost\n= {cal['row_lookup_cost']}",
            color=TEXT, fontsize=9, va="bottom")
    ax.set_xlabel("newest % of orders selected by created_at >= ?")
    ax.set_ylabel("median time, ms")
    ax.set_title("Where a range scan stops paying off", loc="left", color=TEXT)
    ax.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.14))
    save(fig, "cost_crossover.png")


def chart_wrong_plan(r):
    w = r["wrong_plan"]
    labels = ["optimizer's choice\n(idx_created, in date order)", "FORCE INDEX\n(idx_status)",
              "IGNORE INDEX FOR\nORDER BY (idx_created)", "index\n(status, created_at)"]
    t = [w["alternatives"]["optimizer's choice"]["timing"], w["alternatives"]["FORCE INDEX (idx_status)"]["timing"],
         w["alternatives"]["IGNORE INDEX FOR ORDER BY (idx_created)"]["timing"], w["with_composite_index"]["timing"]]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    y = [x["median_ms"] for x in t]
    ax.barh(range(4), y, 0.55, color=[ORANGE, BLUE, BLUE, AQUA], xerr=[x["stdev_ms"] for x in t],
            error_kw={"ecolor": MUTED, "capsize": 3})
    ax.set_xscale("log")
    ax.set_yticks(range(4), labels)
    ax.invert_yaxis()
    for i, v in enumerate(y):
        ax.text((v + t[i]["stdev_ms"]) * 1.3, i, f"{v:,.1f} ms", va="center", color=TEXT, fontsize=9)
    ax.set_xlim(right=max(y) * 6)
    ax.set_xlabel("median time, ms (log)")
    ax.set_title("Oldest 10 pending orders: four ways", loc="left", color=TEXT)
    ax.grid(axis="y", visible=False)
    save(fig, "wrong_plan.png")



def chart_features(r):
    f = r["features"]
    names = [x["feature"].replace("_", " ") for x in f]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    yy = range(len(f))
    on = [x["on"]["timing"]["median_ms"] for x in f]
    off = [x["off"]["timing"]["median_ms"] for x in f]
    ax.barh([i - 0.2 for i in yy], on, 0.38, color=AQUA, label="feature on")
    ax.barh([i + 0.2 for i in yy], off, 0.38, color=ORANGE, label="feature off")
    for i in yy:
        ax.text(on[i] * 1.15, i - 0.2, f"{on[i]:,.1f} ms", va="center", fontsize=8, color=TEXT)
        ax.text(off[i] * 1.15, i + 0.2, f"{off[i]:,.0f} ms", va="center", fontsize=8, color=TEXT)
    ax.set_xscale("log")
    ax.set_xlim(right=max(off) * 8)
    ax.set_yticks(list(yy), names)
    ax.invert_yaxis()
    ax.set_xlabel("median time, ms (log)")
    ax.set_title("Optimizer features switched off one at a time", loc="left", color=TEXT)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.2))
    save(fig, "features.png")





def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="laptop-win11")
    ap.add_argument("--repeat", default="laptop-win11-run2", help="second run to compare with, if it exists")
    args = ap.parse_args()
    r = json.loads((ROOT / "results" / args.machine / "results.json").read_text())
    p2 = ROOT / "results" / args.repeat / "results.json"
    r2 = json.loads(p2.read_text()) if p2.exists() and args.repeat != args.machine else None

    for chart in (chart_estimates, chart_histograms, chart_selectivity, chart_costs, chart_wrong_plan, chart_features):
        chart(r)

    (ROOT / "docs" / "RESULTS.md").write_text(full_report(r, r2), encoding="utf-8")
    print("wrote docs/RESULTS.md")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    readme.write_text(update_readme(text, readme_block(r, r2)), encoding="utf-8")
    print("updated the results block in README.md")


if __name__ == "__main__":
    main()

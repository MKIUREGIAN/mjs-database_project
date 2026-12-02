import subprocess
import sys
import re

MARIADB_CMD = ["mariadb", "-u", "root", "optworkbench"]

QUERIES = {
    "q1_region_eu": "SELECT id, region, ts, value FROM events WHERE region = 'EU' AND ts > '2026-01-01';",
    "q2_region_us": "SELECT id, region, ts, value FROM events WHERE region = 'US' AND ts > '2026-01-01';",
    "q3_join": "SELECT e.id, e.region, t.tag, t.weight FROM events e JOIN event_tags t ON t.event_id = e.id WHERE e.region = 'EU' AND e.ts > '2026-01-01' AND t.tag = 'gamma';",
    "q6_bad_plan": "SELECT id, region, ts, value FROM events WHERE region = 'US' AND ts BETWEEN '2025-06-01' AND '2025-06-07';",
}


def run(sql):
    result = subprocess.run(MARIADB_CMD + ["-e", sql], capture_output=True, text=True)
    return result.stdout


def parse_explain(output):
    """Parse tabular EXPLAIN output, return list of row dicts."""
    rows = []
    for line in output.strip().splitlines():
        if line.startswith("id") or line.startswith("*"):
            continue
        parts = line.split("	")
        if len(parts) >= 11:
            rows.append({
                "id": parts[0], "select_type": parts[1], "table": parts[2],
                "type": parts[3], "possible_keys": parts[4], "key": parts[5],
                "key_len": parts[6], "ref": parts[7], "rows": parts[8],
                "filtered": parts[9], "Extra": parts[10],
            })
    return rows


def main():
    for name, sql in QUERIES.items():
        print(f"
{'='*60}")
        print(f"Query: {name}")
        print(f"{'='*60}")

        explain_out = run(f"EXPLAIN {sql}")
        analyze_out = run(f"ANALYZE {sql}")

        print("
--- EXPLAIN (estimated) ---")
        print(explain_out)

        print("
--- ANALYZE SELECT (actual) ---")
        print(analyze_out)

        est_rows = parse_explain(explain_out)
        act_rows = parse_explain(analyze_out)

        print("
--- Estimation error (rows vs r_rows) ---")
        for e, a in zip(est_rows, act_rows):
            try:
                e_r = float(e["rows"])
                a_r = float(a["r_rows"])
                ratio = a_r / e_r if e_r > 0 else float("inf")
                print(f"  {e['table']}: est={e_r:.0f} actual={a_r:.0f} ratio={ratio:.2f}x")
            except (ValueError, KeyError):
                pass


if __name__ == "__main__":
    main()

import subprocess
import time
import json
import sys
import os
import platform

MARIADB_CMD = ["mariadb", "-u", "root", "optworkbench"]
REPEATS = 5
WARMUP = 1

QUERIES = {
    "q1_region_eu": """
        SELECT id, region, ts, value FROM events
        WHERE region = 'EU' AND ts > '2026-01-01';
    """,
    "q2_region_us": """
        SELECT id, region, ts, value FROM events
        WHERE region = 'US' AND ts > '2026-01-01';
    """,
    "q3_join": """
        SELECT e.id, e.region, t.tag, t.weight
        FROM events e
        JOIN event_tags t ON t.event_id = e.id
        WHERE e.region = 'EU' AND e.ts > '2026-01-01' AND t.tag = 'gamma';
    """,
    "q4_aggregate": """
        SELECT category, COUNT(*) AS n, SUM(value) AS total
        FROM events
        WHERE ts > '2026-01-01'
        GROUP BY category;
    """,
    "q5_subquery": """
        SELECT id, region, ts FROM events
        WHERE id IN (
            SELECT event_id FROM event_tags WHERE tag = 'delta' AND weight > 50
        );
    """,
    "q6_bad_plan": """
        SELECT id, region, ts, value FROM events
        WHERE region = 'US' AND ts BETWEEN '2025-06-01' AND '2025-06-07';
    """,
}


def run_sql(sql):
    """Execute a single SQL statement and return stdout."""
    result = subprocess.run(
        MARIADB_CMD + ["-e", sql],
        capture_output=True, text=True, timeout=300,
    )
    if result.returncode != 0:
        print(f"SQL error: {result.stderr}", file=sys.stderr)
    return result.stdout


def get_mariadb_version():
    out = run_sql("SELECT VERSION();")
    for line in out.strip().splitlines():
        if line and not line.startswith("VERSION()"):
            return line.strip()
    return "unknown"


def benchmark(query_sql, repeats=REPEATS):
    """Run a query `repeats` times, return list of seconds."""
    # warm-up
    run_sql(query_sql)
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        run_sql(query_sql)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
    return times


def main():
    version = get_mariadb_version()
    results = {
        "mariadb_version": version,
        "machine": platform.node(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "repeats": REPEATS,
        "queries": {},
    }

    for name, sql in QUERIES.items():
        times = benchmark(sql)
        times_sorted = sorted(times)
        n = len(times_sorted)
        median = times_sorted[n // 2]
        results["queries"][name] = {
            "times_sec": times,
            "median_sec": median,
            "min_sec": min(times),
            "max_sec": max(times),
        }
        print(f"{name}: median={median:.4f}s min={min(times):.4f}s max={max(times):.4f}s")

    out_path = os.path.join(os.path.dirname(__file__), "..", "results", "benchmarks.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"
Results written to {out_path}")


if __name__ == "__main__":
    main()

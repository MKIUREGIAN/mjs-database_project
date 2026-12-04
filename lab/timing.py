"""Repeated timing. Every number in the README is a median of several runs,
reported together with min, max and standard deviation."""
import statistics
import time

REPEATS = 7   # timed runs per query
WARMUP = 2    # untimed runs first, so the buffer pool is warm and every run sees the same cache state


def summarize(times):
    med = statistics.median(times)
    sd = statistics.stdev(times) if len(times) > 1 else 0.0
    return {"runs": len(times), "times_ms": [round(t, 3) for t in times],
            "median_ms": med, "min_ms": min(times), "max_ms": max(times),
            "stdev_ms": sd, "cv": (sd / med) if med else 0.0}


def time_query(conn, sql, repeats=REPEATS, warmup=WARMUP, args=None):
    cur = conn.cursor()
    for _ in range(warmup):
        cur.execute(sql, args)
        cur.fetchall()
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        cur.execute(sql, args)
        cur.fetchall()
        times.append((time.perf_counter() - t0) * 1000)
    return summarize(times)

import statistics
import time


def summarize(times):
    return {"runs": len(times), "times": times,
            "median": statistics.median(times), "min": min(times), "max": max(times),
            "stdev": statistics.stdev(times) if len(times) > 1 else 0.0}


def time_query(conn, sql, repeats=7, warmup=2):
    cur = conn.cursor()
    for _ in range(warmup):
        cur.execute(sql)
        cur.fetchall()
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        cur.execute(sql)
        cur.fetchall()
        times.append(time.perf_counter() - t0)
    return summarize(times)

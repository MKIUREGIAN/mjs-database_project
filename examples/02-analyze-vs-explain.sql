USE optworkbench;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts > '2026-01-01';

ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts > '2026-01-01';

USE optworkbench;

SELECT 'Q1: filtered select on skewed region' AS step;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

SELECT 'Q2: filtered select on rare region US' AS step;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts > '2026-01-01';

ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'US' AND ts > '2026-01-01';

SELECT 'Q3: multi-table join, join order matters' AS step;

EXPLAIN SELECT e.id, e.region, t.tag, t.weight
FROM events e
JOIN event_tags t ON t.event_id = e.id
WHERE e.region = 'EU' AND e.ts > '2026-01-01' AND t.tag = 'gamma';

ANALYZE SELECT e.id, e.region, t.tag, t.weight
FROM events e
JOIN event_tags t ON t.event_id = e.id
WHERE e.region = 'EU' AND e.ts > '2026-01-01' AND t.tag = 'gamma';

SELECT 'Q4: aggregate GROUP BY category' AS step;

EXPLAIN SELECT category, COUNT(*) AS n, SUM(value) AS total
FROM events
WHERE ts > '2026-01-01'
GROUP BY category;

ANALYZE SELECT category, COUNT(*) AS n, SUM(value) AS total
FROM events
WHERE ts > '2026-01-01'
GROUP BY category;

SELECT 'Q5: subquery with IN' AS step;

EXPLAIN SELECT id, region, ts
FROM events
WHERE id IN (
    SELECT event_id FROM event_tags WHERE tag = 'delta' AND weight > 50
);

ANALYZE SELECT id, region, ts
FROM events
WHERE id IN (
    SELECT event_id FROM event_tags WHERE tag = 'delta' AND weight > 50
);

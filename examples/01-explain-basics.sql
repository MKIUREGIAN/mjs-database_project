USE optworkbench;

EXPLAIN SELECT * FROM events WHERE id = 250000;

EXPLAIN SELECT * FROM events WHERE ts > '2026-01-01';

EXPLAIN SELECT * FROM events WHERE region = 'EU' AND ts = '2025-06-01 12:00:00';

EXPLAIN SELECT e.id, t.tag
FROM events e
JOIN event_tags t ON t.event_id = e.id
WHERE e.region = 'EU';

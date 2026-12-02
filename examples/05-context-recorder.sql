USE optworkbench;

SHOW VARIABLES LIKE 'optimizer_record_context';

SET SESSION optimizer_record_context = 1;
EXPLAIN SELECT id, region, ts, value FROM events WHERE region = 'EU' AND ts > '2026-01-01';

SELECT * FROM information_schema.OPTIMIZER_CONTEXT LIMIT 5;

SET @ctx = (SELECT context_json FROM information_schema.OPTIMIZER_CONTEXT ORDER BY recorded_at DESC LIMIT 1);
SET SESSION optimizer_replay_context = @ctx;
EXPLAIN SELECT id, region, ts, value FROM events WHERE region = 'EU' AND ts > '2026-01-01';

SET SESSION optimizer_record_context = 0;
SET SESSION optimizer_replay_context = '';

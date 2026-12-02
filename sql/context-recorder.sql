USE optworkbench;

SELECT 'Check Optimizer Context Recorder support' AS step;

SHOW VARIABLES LIKE 'optimizer_record_context';
SHOW VARIABLES LIKE 'optimizer_replay_context';

-- If variables exist (MariaDB 13.1+), demonstrate capture and replay:
SELECT 'Capture planning context for Q1' AS step;

SET SESSION optimizer_record_context = 1;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

-- The context is now in INFORMATION_SCHEMA.OPTIMIZER_CONTEXT
SELECT * FROM information_schema.OPTIMIZER_CONTEXT LIMIT 5;

-- Store it in a user variable for replay
SET @ctx = (
    SELECT context_json
    FROM information_schema.OPTIMIZER_CONTEXT
    ORDER BY recorded_at DESC
    LIMIT 1
);

SELECT 'Replay context on another server (same session, different stats)' AS step;

SET SESSION optimizer_replay_context = @ctx;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'EU' AND ts > '2026-01-01';

-- Reset
SET SESSION optimizer_record_context = 0;
SET SESSION optimizer_replay_context = '';

SELECT 'Context Recorder demonstrated' AS step;

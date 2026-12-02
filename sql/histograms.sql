USE optworkbench;

SELECT 'Before histograms: optimizer assumes uniform distribution' AS step;

SELECT column_name, hist_size, hist_type, min_value, max_value, nulls_ratio, avg_frequency
FROM mysql.column_stats
WHERE db_name = 'optworkbench' AND table_name = 'events';

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'US';

ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'US';

SELECT 'Collecting histogram on events(region)' AS step;

ANALYZE TABLE events PERSISTENT FOR COLUMNS (region) INDEXES ();

SELECT column_name, hist_size, hist_type, min_value, max_value, nulls_ratio, avg_frequency
FROM mysql.column_stats
WHERE db_name = 'optworkbench' AND table_name = 'events' AND column_name = 'region';

SELECT 'After histogram: optimizer sees the skew' AS step;

EXPLAIN SELECT id, region, ts, value
FROM events
WHERE region = 'US';

ANALYZE SELECT id, region, ts, value
FROM events
WHERE region = 'US';

ANALYZE TABLE events PERSISTENT FOR COLUMNS (ts) INDEXES ();

SELECT 'Histograms collected on region and ts' AS step;

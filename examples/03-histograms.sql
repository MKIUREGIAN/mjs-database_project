USE optworkbench;

-- Before histogram
EXPLAIN SELECT id, region, ts, value FROM events WHERE region = 'US';

-- Collect histogram
ANALYZE TABLE events PERSISTENT FOR COLUMNS (region) INDEXES ();

-- After histogram
EXPLAIN SELECT id, region, ts, value FROM events WHERE region = 'US';
ANALYZE SELECT id, region, ts, value FROM events WHERE region = 'US';

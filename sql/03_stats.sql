-- 03_stats.sql
-- Engine-independent statistics (EITS) with JSON_HB histograms for every
-- column of every table. This is the "recommended" starting state.
-- Experiment 2 deliberately takes it away again to show what changes.
--
-- The SET statements are session-only; they control how ANALYZE TABLE
-- collects the histograms. The histograms themselves are stored in
-- mysql.column_stats and are used by every later session.

USE shop;
SET SESSION histogram_type = 'JSON_HB';
SET SESSION histogram_size = 254;
ANALYZE TABLE customers PERSISTENT FOR ALL;
ANALYZE TABLE products PERSISTENT FOR ALL;
ANALYZE TABLE orders PERSISTENT FOR ALL;
ANALYZE TABLE order_items PERSISTENT FOR ALL;

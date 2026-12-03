USE shop;
SET SESSION use_stat_tables = 'PREFERABLY_FOR_QUERIES';
SET SESSION histogram_type = 'JSON_HB';
SET SESSION histogram_size = 254;
SET SESSION optimizer_use_condition_selectivity = 4;
ANALYZE TABLE orders PERSIST FOR ALL;

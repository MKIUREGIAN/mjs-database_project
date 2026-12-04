-- 02_data.sql
-- Deterministic data. Every value is computed from the row number produced by
-- MariaDB's Sequence engine (seq_1_to_N), so two people who load this file get
-- exactly the same rows. There is no RAND() anywhere.

USE shop;

-- 100,000 customers. country is skewed: DE 50%, FR 20%, US 15%, IN 10%, BR 4%, LU 1%.
-- segment: 1% 'vip', 9% 'business', 90% 'private'.
INSERT INTO customers (id, country, segment)
SELECT seq,
       CASE WHEN seq MOD 100 < 50 THEN 'DE'
            WHEN seq MOD 100 < 70 THEN 'FR'
            WHEN seq MOD 100 < 85 THEN 'US'
            WHEN seq MOD 100 < 95 THEN 'IN'
            WHEN seq MOD 100 < 99 THEN 'BR'
            ELSE 'LU' END,
       CASE WHEN seq MOD 100 = 7 THEN 'vip'
            WHEN seq MOD 10 = 3 THEN 'business'
            ELSE 'private' END
FROM seq_1_to_100000;

-- 5,000 products in 20 categories.
INSERT INTO products (id, category, price)
SELECT seq, seq MOD 20, ROUND(1 + (seq * 13 MOD 20000) / 100, 2)
FROM seq_1_to_5000;

-- 500,000 orders over two years (2024-01-01 .. 2025-12-31), one every 126 seconds,
-- so created_at grows with id like a real auto-increment table.
--   status:  'disputed'  500 rows, ONLY in the newest 10% of orders (id > 450000)
--            'pending'   14,850 rows (3%), ONLY the newest orders (id > 485000):
--                        an order is pending until it ships, so pending = recent.
--                        This correlation is what fools the optimizer in experiment 4.
--            'cancelled' 2%, 'shipped' 4%, otherwise 'delivered'
--   channel: all disputed orders come from 'marketplace'; the rest is web/app/store/marketplace
--   total:   long tail. About 0.5% of orders (picked by CRC32, so not tied to status or
--            channel) are 1000 or more, all others are between 5 and 200.
INSERT INTO orders (id, customer_id, status, channel, created_at, total)
SELECT seq,
       CRC32(CONCAT('customer', seq)) MOD 100000 + 1,
       CASE WHEN seq > 450000 AND seq MOD 100 = 0 THEN 'disputed'
            WHEN seq > 485000 THEN 'pending'
            WHEN seq MOD 50 = 1 THEN 'cancelled'
            WHEN seq MOD 25 = 2 THEN 'shipped'
            ELSE 'delivered' END,
       CASE WHEN seq > 450000 AND seq MOD 100 = 0 THEN 'marketplace'
            ELSE ELT(seq MOD 4 + 1, 'web', 'app', 'store', 'marketplace') END,
       TIMESTAMP('2024-01-01') + INTERVAL (seq * 126) SECOND,
       CASE WHEN CRC32(CONCAT('big', seq)) MOD 200 = 0 THEN 1000 + CRC32(CONCAT('amount', seq)) MOD 4000
            ELSE ROUND(5 + POW((seq * 7243 MOD 10000) / 10000, 2) * 195, 2) END
FROM seq_1_to_500000;

-- 1,500,000 order items, three per order, products scattered over all 5,000 products.
INSERT INTO order_items (id, order_id, product_id, qty)
SELECT seq, (seq - 1) DIV 3 + 1, CRC32(CONCAT('product', seq)) MOD 5000 + 1, seq MOD 5 + 1
FROM seq_1_to_1500000;

-- Why CRC32() for customer_id and product_id: it is deterministic (same value
-- everywhere) but scatters the ids. A first version used (seq * 31 MOD 5000),
-- and because every other column is also "seq MOD something", big orders then
-- only ever contained products of categories 0, 2 and 11, and no LU customer
-- ever had a shipped order. The joins returned empty results for reasons that
-- had nothing to do with the optimizer. CRC32 breaks those accidental patterns.

-- Plain ANALYZE TABLE: refresh InnoDB's own index statistics.
-- Engine-independent statistics and histograms are collected later, on purpose,
-- by sql/03_stats.sql and by the histogram experiment.
ANALYZE TABLE customers, products, orders, order_items;

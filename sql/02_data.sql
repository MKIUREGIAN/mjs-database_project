-- 02_data.sql
-- Deterministic data. Every value is computed from the row number produced by
-- MariaDB's Sequence engine (seq_1_to_N), so two people who load this file get
-- exactly the same rows. There is no RAND() anywhere.
USE shop;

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


INSERT INTO products (id, category, price)
SELECT seq, seq MOD 20, ROUND(1 + (seq * 13 MOD 20000) / 100, 2)
FROM seq_1_to_5000;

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
INSERT INTO order_items (id, order_id, product_id, qty)
SELECT seq, (seq - 1) DIV 3 + 1, CRC32(CONCAT('product', seq)) MOD 5000 + 1, seq MOD 5 + 1
FROM seq_1_to_1500000;
ANALYZE TABLE customers, products, orders, order_items;

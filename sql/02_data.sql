USE shop;

INSERT INTO customers
SELECT seq, ELT(seq MOD 5 + 1, 'DE','FR','US','IN','BR') FROM seq_1_to_100000;

INSERT INTO products
SELECT seq, seq MOD 20, ROUND((seq * 13 MOD 20000) / 100, 2) FROM seq_1_to_5000;

INSERT INTO orders
SELECT seq,
  (seq * 7919 MOD 100000) + 1,
  CASE WHEN seq MOD 1000 = 0 THEN 'disputed'
       WHEN seq MOD 50 = 1 THEN 'cancelled'
       WHEN seq MOD 25 = 2 THEN 'shipped'
       ELSE 'delivered' END,
  CASE WHEN seq MOD 1000 = 0 THEN 'marketplace'
       WHEN seq MOD 10 = 3 THEN 'marketplace'
       ELSE ELT(seq MOD 3 + 1, 'web', 'app', 'store') END,
  TIMESTAMP('2024-01-01') + INTERVAL (seq * 7919 MOD 730) DAY
                          + INTERVAL (seq * 104729 MOD 86400) SECOND,
  ROUND((seq * 37 MOD 50000) / 100, 2)
FROM seq_1_to_500000;

INSERT INTO order_items (order_id, product_id, qty)
SELECT (seq MOD 500000) + 1, (seq * 31 MOD 5000) + 1, seq MOD 5 + 1
FROM seq_1_to_1500000;

ANALYZE TABLE customers, products, orders, order_items;

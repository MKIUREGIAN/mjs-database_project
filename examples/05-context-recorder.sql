USE shop;
SET SESSION optimizer_record_context = ON;
EXPLAIN SELECT id, customer_id, total FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 10;
SET SESSION optimizer_record_context = OFF;

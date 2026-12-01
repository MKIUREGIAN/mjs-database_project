CREATE DATABASE IF NOT EXISTS shop;
USE shop;

CREATE OR REPLACE TABLE customers (
  id      INT UNSIGNED NOT NULL PRIMARY KEY,
  name    VARCHAR(40)  NOT NULL,
  country CHAR(2)      NOT NULL,      -- skewed on purpose, NOT indexed: only a histogram can describe it
  segment TINYINT      NOT NULL       -- 1..4, NOT indexed
) ENGINE=InnoDB;

CREATE OR REPLACE TABLE products (
  id          INT UNSIGNED NOT NULL PRIMARY KEY,
  brand_id    SMALLINT     NOT NULL,
  category_id SMALLINT     NOT NULL,  -- fully determined by brand_id (10 brands per category)
  price       DECIMAL(8,2) NOT NULL
) ENGINE=InnoDB;

CREATE OR REPLACE TABLE orders (
  id          INT UNSIGNED NOT NULL PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  region      TINYINT      NOT NULL,  -- 1..10
  warehouse   TINYINT      NOT NULL,  -- 1..20, fully determines region (correlated columns)
  status      VARCHAR(10)  NOT NULL,  -- done / refunded / new
  priority    TINYINT      NOT NULL,  -- 1..4, skewed, NOT indexed
  amount      DECIMAL(10,2) NOT NULL,
  created_at  DATETIME     NOT NULL,  -- grows with id: old orders have small ids
  KEY idx_customer (customer_id),
  KEY idx_created (created_at),
  KEY idx_status (status),
  KEY idx_region (region),
  KEY idx_warehouse (warehouse),
  KEY idx_cust_region (customer_id, region)
) ENGINE=InnoDB;

CREATE OR REPLACE TABLE order_items (
  id         INT UNSIGNED NOT NULL PRIMARY KEY,
  order_id   INT UNSIGNED NOT NULL,
  product_id INT UNSIGNED NOT NULL,
  qty        TINYINT      NOT NULL,
  unit_price SMALLINT     NOT NULL,
  KEY idx_order (order_id),
  KEY idx_product (product_id)
) ENGINE=InnoDB;

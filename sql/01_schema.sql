-- 01_schema.sql
-- A small web-shop schema. Four InnoDB tables, about 2.1 million rows in total
-- once sql/02_data.sql has run. The indexes are chosen so that the optimizer
-- has real choices to make (see README "Data model and why it looks like this").
DROP DATABASE IF EXISTS shop;
CREATE DATABASE shop;
USE shop;

CREATE TABLE customers (
  id       INT UNSIGNED NOT NULL PRIMARY KEY,
  country  CHAR(2)      NOT NULL,
  segment  VARCHAR(10)  NOT NULL,
  KEY idx_country (country)
) ENGINE=InnoDB;

CREATE TABLE products (
  id        INT UNSIGNED     NOT NULL PRIMARY KEY,
  category  TINYINT UNSIGNED NOT NULL,
  price     DECIMAL(8,2)     NOT NULL,
  KEY idx_category (category)
) ENGINE=InnoDB;

CREATE TABLE orders (
  id           INT UNSIGNED  NOT NULL PRIMARY KEY,
  customer_id  INT UNSIGNED  NOT NULL,
  status       VARCHAR(10)   NOT NULL,
  channel      VARCHAR(12)   NOT NULL,
  created_at   DATETIME      NOT NULL,
  total        DECIMAL(10,2) NOT NULL,
  KEY idx_customer (customer_id),
  KEY idx_status (status),
  KEY idx_channel (channel),
  KEY idx_created (created_at)
) ENGINE=InnoDB;

CREATE TABLE order_items (
  id          INT UNSIGNED     NOT NULL PRIMARY KEY,
  order_id    INT UNSIGNED     NOT NULL,
  product_id  INT UNSIGNED     NOT NULL,
  qty         TINYINT UNSIGNED NOT NULL,
  KEY idx_order (order_id),
  KEY idx_product (product_id)
) ENGINE=InnoDB;

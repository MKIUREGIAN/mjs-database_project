DROP DATABASE IF EXISTS shop;
CREATE DATABASE shop;
USE shop;

CREATE TABLE customers (
  id INT UNSIGNED PRIMARY KEY,
  country CHAR(2) NOT NULL,
  KEY idx_country (country)
) ENGINE=InnoDB;

CREATE TABLE products (
  id INT UNSIGNED PRIMARY KEY,
  category TINYINT UNSIGNED NOT NULL,
  price DECIMAL(8,2) NOT NULL,
  KEY idx_category (category)
) ENGINE=InnoDB;

CREATE TABLE orders (
  id INT UNSIGNED PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  status VARCHAR(10) NOT NULL,
  channel VARCHAR(12) NOT NULL,
  created_at DATETIME NOT NULL,
  total DECIMAL(10,2) NOT NULL,
  KEY idx_customer (customer_id),
  KEY idx_status (status),
  KEY idx_channel (channel),
  KEY idx_created (created_at)
) ENGINE=InnoDB;

CREATE TABLE order_items (
  id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  order_id INT UNSIGNED NOT NULL,
  product_id INT UNSIGNED NOT NULL,
  qty TINYINT UNSIGNED NOT NULL,
  KEY idx_order (order_id),
  KEY idx_product (product_id)
) ENGINE=InnoDB;

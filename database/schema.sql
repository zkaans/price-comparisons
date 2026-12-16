CREATE DATABASE IF NOT EXISTS pricewise
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_turkish_ci;

USE pricewise;

CREATE TABLE users (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE categories (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE stores (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE,
  base_url VARCHAR(255) NOT NULL
);

CREATE TABLE products (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  category_id INT UNSIGNED NOT NULL,
  name VARCHAR(255) NOT NULL,
  brand VARCHAR(100) NULL,
  model_code VARCHAR(100) NULL UNIQUE,
  image_url VARCHAR(500) NULL,
  description TEXT NULL,
  specs JSON NULL,
  min_price DECIMAL(14, 2) NULL CHECK (min_price IS NULL OR min_price > 0),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_products_category
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
  FULLTEXT INDEX idx_products_name (name),
  INDEX idx_products_category_price (category_id, min_price)
);

CREATE TABLE product_listings (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  product_id BIGINT UNSIGNED NULL,
  store_id INT UNSIGNED NOT NULL,
  external_id VARCHAR(120) NOT NULL,
  url VARCHAR(1000) NOT NULL,
  current_price DECIMAL(14, 2) NOT NULL CHECK (current_price > 0),
  in_stock BOOLEAN NOT NULL DEFAULT TRUE,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  last_checked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_store_external (store_id, external_id),
  INDEX idx_listings_product_price (product_id, current_price),
  CONSTRAINT fk_listings_product
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL,
  CONSTRAINT fk_listings_store
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE RESTRICT
);

CREATE TABLE price_history (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  listing_id BIGINT UNSIGNED NOT NULL,
  price DECIMAL(14, 2) NOT NULL CHECK (price > 0),
  recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_price_history_listing_date (listing_id, recorded_at),
  CONSTRAINT fk_price_history_listing
    FOREIGN KEY (listing_id) REFERENCES product_listings(id) ON DELETE CASCADE
);

CREATE TABLE orders (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL,
  total_amount DECIMAL(22, 2) NOT NULL CHECK (total_amount > 0),
  status ENUM('PENDING', 'CONFIRMED', 'SHIPPED', 'DELIVERED', 'CANCELLED') NOT NULL DEFAULT 'PENDING',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_orders_user_date (user_id, created_at),
  CONSTRAINT fk_orders_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE order_items (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  listing_id BIGINT UNSIGNED NOT NULL,
  quantity INT UNSIGNED NOT NULL CHECK (quantity > 0),
  unit_price DECIMAL(14, 2) NOT NULL CHECK (unit_price > 0),
  CONSTRAINT fk_order_items_order
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  CONSTRAINT fk_order_items_listing
    FOREIGN KEY (listing_id) REFERENCES product_listings(id) ON DELETE RESTRICT
);

CREATE TABLE price_alerts (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL,
  product_id BIGINT UNSIGNED NOT NULL,
  target_price DECIMAL(14, 2) NOT NULL CHECK (target_price > 0),
  is_triggered BOOLEAN NOT NULL DEFAULT FALSE,
  -- NULL when triggered so MySQL UNIQUE allows re-creating an alert after trigger while blocking duplicate pending triples
  pending_key TINYINT AS (IF(is_triggered = 0, 1, NULL)) STORED,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_pending_alert (user_id, product_id, target_price, pending_key),
  INDEX idx_alerts_product_active (product_id, is_triggered, target_price),
  CONSTRAINT fk_alerts_user
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_alerts_product
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

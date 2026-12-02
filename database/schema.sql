-- Mellow Coffee schema for MySQL 8.0.23 or newer.
-- Run once against an empty mellow_coffee database, before seed.sql.
CREATE DATABASE IF NOT EXISTS mellow_coffee
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE mellow_coffee;
SET NAMES utf8mb4;

CREATE TABLE users (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('customer', 'kitchen', 'admin') NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE = InnoDB;

CREATE TABLE customers (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL UNIQUE,
    name VARCHAR(80) NOT NULL,
    phone VARCHAR(24),
    CONSTRAINT fk_customers_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE = InnoDB;

CREATE TABLE employees (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL UNIQUE,
    employee_no VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(80) NOT NULL,
    gender VARCHAR(12),
    phone VARCHAR(24),
    position VARCHAR(40) NOT NULL,
    CONSTRAINT fk_employees_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE = InnoDB;

CREATE TABLE categories (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE
) ENGINE = InnoDB;

CREATE TABLE products (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    category_id BIGINT UNSIGNED NOT NULL,
    name VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(255) NOT NULL DEFAULT '',
    price DECIMAL(10,2) NOT NULL,
    image_path VARCHAR(255),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    INDEX idx_products_category_active (category_id, active),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id),
    CONSTRAINT chk_products_price CHECK (price > 0)
) ENGINE = InnoDB;

CREATE TABLE ingredients (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    unit VARCHAR(12) NOT NULL,
    stock DECIMAL(12,3) NOT NULL DEFAULT 0,
    low_threshold DECIMAL(12,3) NOT NULL DEFAULT 0,
    CONSTRAINT chk_ingredients_stock CHECK (stock >= 0 AND low_threshold >= 0)
) ENGINE = InnoDB;

CREATE TABLE recipes (
    product_id BIGINT UNSIGNED NOT NULL,
    ingredient_id BIGINT UNSIGNED NOT NULL,
    quantity DECIMAL(12,3) NOT NULL,
    PRIMARY KEY (product_id, ingredient_id),
    CONSTRAINT fk_recipes_product FOREIGN KEY (product_id) REFERENCES products(id),
    CONSTRAINT fk_recipes_ingredient FOREIGN KEY (ingredient_id) REFERENCES ingredients(id),
    CONSTRAINT chk_recipes_quantity CHECK (quantity > 0)
) ENGINE = InnoDB;

CREATE TABLE orders (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(35) NOT NULL UNIQUE,
    customer_id BIGINT UNSIGNED NOT NULL,
    status ENUM('pending', 'preparing', 'ready', 'completed') NOT NULL DEFAULT 'pending',
    total_amount DECIMAL(14,2) NOT NULL DEFAULT 0,
    prepared_by BIGINT UNSIGNED,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    started_at DATETIME(6),
    prepared_at DATETIME(6),
    completed_at DATETIME(6),
    INDEX idx_orders_customer_created (customer_id, created_at DESC),
    INDEX idx_orders_status_created (status, created_at),
    INDEX idx_orders_employee_prepared (prepared_by, prepared_at),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT fk_orders_employee FOREIGN KEY (prepared_by) REFERENCES employees(id),
    CONSTRAINT chk_orders_total CHECK (total_amount >= 0),
    CONSTRAINT chk_orders_state_fields CHECK (
        (status = 'pending' AND prepared_by IS NULL AND started_at IS NULL
         AND prepared_at IS NULL AND completed_at IS NULL) OR
        (status = 'preparing' AND prepared_by IS NOT NULL AND started_at IS NOT NULL
         AND prepared_at IS NULL AND completed_at IS NULL) OR
        (status = 'ready' AND prepared_by IS NOT NULL AND started_at IS NOT NULL
         AND prepared_at IS NOT NULL AND completed_at IS NULL) OR
        (status = 'completed' AND prepared_by IS NOT NULL AND started_at IS NOT NULL
         AND prepared_at IS NOT NULL AND completed_at IS NOT NULL)
    ),
    CONSTRAINT chk_orders_time_order CHECK (
        (started_at IS NULL OR started_at >= created_at) AND
        (prepared_at IS NULL OR prepared_at >= started_at) AND
        (completed_at IS NULL OR completed_at >= prepared_at)
    )
) ENGINE = InnoDB;

CREATE TABLE order_items (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL,
    product_id BIGINT UNSIGNED NOT NULL,
    product_name VARCHAR(80) NOT NULL,
    quantity SMALLINT UNSIGNED NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    UNIQUE KEY uq_order_items_order_product (order_id, product_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES products(id),
    CONSTRAINT chk_order_items_values CHECK (quantity BETWEEN 1 AND 99 AND unit_price > 0)
) ENGINE = InnoDB;

CREATE TABLE order_status_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL,
    previous_status ENUM('pending', 'preparing', 'ready', 'completed'),
    current_status ENUM('pending', 'preparing', 'ready', 'completed') NOT NULL,
    employee_id BIGINT UNSIGNED,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX idx_order_status_logs_order_time (order_id, created_at),
    CONSTRAINT fk_order_status_logs_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT fk_order_status_logs_employee FOREIGN KEY (employee_id) REFERENCES employees(id)
) ENGINE = InnoDB;

CREATE TABLE inventory_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ingredient_id BIGINT UNSIGNED NOT NULL,
    order_id BIGINT UNSIGNED,
    movement_type ENUM('order', 'restock') NOT NULL,
    quantity_change DECIMAL(12,3) NOT NULL,
    stock_before DECIMAL(12,3) NOT NULL,
    stock_after DECIMAL(12,3) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    INDEX idx_inventory_logs_ingredient_time (ingredient_id, created_at),
    CONSTRAINT fk_inventory_logs_ingredient FOREIGN KEY (ingredient_id) REFERENCES ingredients(id),
    CONSTRAINT fk_inventory_logs_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT chk_inventory_logs_movement CHECK (
        stock_before >= 0 AND stock_after >= 0
        AND stock_after = stock_before + quantity_change
        AND ((movement_type = 'order' AND order_id IS NOT NULL AND quantity_change < 0)
          OR (movement_type = 'restock' AND order_id IS NULL AND quantity_change > 0))
    )
) ENGINE = InnoDB;

CREATE TABLE reviews (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT UNSIGNED NOT NULL UNIQUE,
    rating TINYINT UNSIGNED NOT NULL,
    comment VARCHAR(500) NOT NULL DEFAULT '',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_reviews_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT chk_reviews_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE = InnoDB;

CREATE SQL SECURITY DEFINER VIEW v_employee_info AS
SELECT employee_no, name, gender, phone, position
FROM employees;

CREATE SQL SECURITY DEFINER VIEW v_low_stock AS
SELECT id AS ingredient_id, name, unit, stock, low_threshold
FROM ingredients
WHERE stock <= low_threshold;

DELIMITER $$

CREATE FUNCTION fn_line_total(p_quantity INT, p_unit_price DECIMAL(10,2))
RETURNS DECIMAL(12,2)
DETERMINISTIC
NO SQL
RETURN p_quantity * p_unit_price$$

CREATE TRIGGER trg_order_opened
AFTER INSERT ON orders
FOR EACH ROW
BEGIN
    INSERT INTO order_status_logs (order_id, previous_status, current_status, employee_id, created_at)
    VALUES (NEW.id, NULL, NEW.status, NEW.prepared_by, NEW.created_at);
END$$

CREATE TRIGGER trg_order_transition_guard
BEFORE UPDATE ON orders
FOR EACH ROW
BEGIN
    IF OLD.prepared_by IS NOT NULL AND NOT (NEW.prepared_by <=> OLD.prepared_by) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'prepared_by_locked';
    END IF;

    IF NEW.status <> OLD.status AND NOT (
        (OLD.status = 'pending' AND NEW.status = 'preparing') OR
        (OLD.status = 'preparing' AND NEW.status = 'ready') OR
        (OLD.status = 'ready' AND NEW.status = 'completed')
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'invalid_order_transition';
    END IF;
END$$

CREATE TRIGGER trg_order_status_changed
AFTER UPDATE ON orders
FOR EACH ROW
BEGIN
    IF NEW.status <> OLD.status THEN
        INSERT INTO order_status_logs (order_id, previous_status, current_status, employee_id)
        VALUES (NEW.id, OLD.status, NEW.status, NEW.prepared_by);
    END IF;
END$$

CREATE TRIGGER trg_ingredient_restocked
AFTER UPDATE ON ingredients
FOR EACH ROW
BEGIN
    IF NEW.stock > OLD.stock THEN
        INSERT INTO inventory_logs (
            ingredient_id, order_id, movement_type, quantity_change, stock_before, stock_after
        )
        VALUES (NEW.id, NULL, 'restock', NEW.stock - OLD.stock, OLD.stock, NEW.stock);
    END IF;
END$$

CREATE TRIGGER trg_review_completed_order
BEFORE INSERT ON reviews
FOR EACH ROW
BEGIN
    IF COALESCE((SELECT status FROM orders WHERE id = NEW.order_id), '') <> 'completed' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'review_requires_completed_order';
    END IF;
END$$

CREATE PROCEDURE sp_place_order(
    IN p_customer_id BIGINT UNSIGNED,
    IN p_items_json JSON,
    OUT p_order_id BIGINT UNSIGNED
)
SQL SECURITY DEFINER
BEGIN
    DECLARE v_valid_lines INT;
    DECLARE v_distinct_products INT;

    SET p_order_id = NULL;
    IF p_items_json IS NULL OR JSON_TYPE(p_items_json) <> 'ARRAY'
       OR JSON_LENGTH(p_items_json) NOT BETWEEN 1 AND 50 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'invalid_cart';
    END IF;

    SELECT COUNT(*), COUNT(DISTINCT cart.product_id)
      INTO v_valid_lines, v_distinct_products
    FROM JSON_TABLE(p_items_json, '$[*]' COLUMNS (
        line_no FOR ORDINALITY,
        product_id BIGINT UNSIGNED PATH '$.product_id' NULL ON EMPTY NULL ON ERROR,
        quantity INT PATH '$.quantity' NULL ON EMPTY NULL ON ERROR
    )) AS cart
    WHERE cart.product_id > 0
      AND cart.quantity BETWEEN 1 AND 99
      AND JSON_TYPE(JSON_EXTRACT(p_items_json, CONCAT('$[', cart.line_no - 1, '].product_id'))) = 'INTEGER'
      AND JSON_TYPE(JSON_EXTRACT(p_items_json, CONCAT('$[', cart.line_no - 1, '].quantity'))) = 'INTEGER';

    IF v_valid_lines <> JSON_LENGTH(p_items_json) OR v_distinct_products <> v_valid_lines THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'invalid_cart';
    END IF;

    BEGIN
        DECLARE v_order_id BIGINT UNSIGNED;
        DECLARE v_ingredient_id BIGINT UNSIGNED;
        DECLARE v_required DECIMAL(20,3);
        DECLARE v_stock DECIMAL(12,3);
        DECLARE v_ingredient_name VARCHAR(80);
        DECLARE v_error VARCHAR(128);
        DECLARE v_done BOOLEAN DEFAULT FALSE;

        DECLARE demand CURSOR FOR
            SELECT recipe.ingredient_id, SUM(recipe.quantity * item.quantity)
            FROM order_items AS item
            JOIN recipes AS recipe ON recipe.product_id = item.product_id
            WHERE item.order_id = v_order_id
            GROUP BY recipe.ingredient_id
            ORDER BY recipe.ingredient_id;
        DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = TRUE;
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            ROLLBACK;
            RESIGNAL;
        END;

        -- Call with a fresh connection or after committing prior client work.
        START TRANSACTION;

        IF NOT EXISTS (
            SELECT 1 FROM customers AS c JOIN users AS u ON u.id = c.user_id
            WHERE c.id = p_customer_id AND u.role = 'customer' AND u.active = TRUE
        ) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'invalid_customer';
        END IF;

        INSERT INTO orders (order_no, customer_id)
        VALUES (CONCAT('MC-', UPPER(REPLACE(UUID(), '-', ''))), p_customer_id);
        SET v_order_id = LAST_INSERT_ID();

        INSERT INTO order_items (order_id, product_id, product_name, quantity, unit_price)
        SELECT v_order_id, p.id, p.name, cart.quantity, p.price
        FROM JSON_TABLE(p_items_json, '$[*]' COLUMNS (
            product_id BIGINT UNSIGNED PATH '$.product_id',
            quantity INT PATH '$.quantity'
        )) AS cart
        JOIN products AS p ON p.id = cart.product_id AND p.active = TRUE
        WHERE EXISTS (SELECT 1 FROM recipes AS r WHERE r.product_id = p.id);

        IF ROW_COUNT() <> v_valid_lines THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'unavailable_product';
        END IF;

        -- Aggregate shared ingredients and lock their rows in primary-key order.
        OPEN demand;
        consume_stock: LOOP
            FETCH demand INTO v_ingredient_id, v_required;
            IF v_done THEN
                LEAVE consume_stock;
            END IF;

            SET v_stock = NULL;
            SET v_ingredient_name = NULL;
            SELECT stock, name INTO v_stock, v_ingredient_name
            FROM ingredients
            WHERE id = v_ingredient_id
            FOR UPDATE;

            IF v_stock IS NULL OR v_stock < v_required THEN
                SET v_error = CONCAT('insufficient_stock: ', COALESCE(v_ingredient_name, v_ingredient_id));
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_error;
            END IF;

            UPDATE ingredients SET stock = v_stock - v_required WHERE id = v_ingredient_id;
            INSERT INTO inventory_logs (
                ingredient_id, order_id, movement_type, quantity_change, stock_before, stock_after
            )
            VALUES (v_ingredient_id, v_order_id, 'order', -v_required, v_stock, v_stock - v_required);
        END LOOP;
        CLOSE demand;

        UPDATE orders
        SET total_amount = (
            SELECT SUM(fn_line_total(quantity, unit_price)) FROM order_items WHERE order_id = v_order_id
        )
        WHERE id = v_order_id;

        COMMIT;
        SET p_order_id = v_order_id;
    END;
END$$

CREATE PROCEDURE sp_employee_order_count(IN p_start_at DATETIME(6), IN p_end_at DATETIME(6))
SQL SECURITY DEFINER
BEGIN
    IF p_start_at IS NULL OR p_end_at IS NULL OR p_end_at <= p_start_at THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'invalid_date_range';
    END IF;

    SELECT e.employee_no, e.name, COUNT(o.id) AS order_count,
           ROUND(AVG(TIMESTAMPDIFF(SECOND, o.started_at, o.prepared_at)) / 60, 1) AS avg_minutes
    FROM employees AS e
    LEFT JOIN orders AS o ON o.prepared_by = e.id
        AND o.prepared_at >= p_start_at AND o.prepared_at < p_end_at
        AND o.status IN ('ready', 'completed')
    GROUP BY e.id, e.employee_no, e.name
    ORDER BY order_count DESC, e.employee_no;
END$$

DELIMITER ;

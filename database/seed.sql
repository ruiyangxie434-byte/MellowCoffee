-- Sample menu and accounts for a new mellow_coffee database.
-- All three demo accounts use the local demonstration password Mellow123!.
USE mellow_coffee;
SET NAMES utf8mb4;

START TRANSACTION;

INSERT INTO users (id, username, password_hash, role) VALUES
    (1, 'customer', 'pbkdf2:sha256:600000$MellowCusDemo19$70661543fd140f6e925f5d7dd9d8278c12e5f41257a3f1ba86668f2f18b4ff83', 'customer'),
    (2, 'kitchen', 'pbkdf2:sha256:600000$MellowKitDemo42$76970d45dcb36a740a14810c49715a557be80e8fa78e965966ac2e2d0a50b803', 'kitchen'),
    (3, 'admin', 'pbkdf2:sha256:600000$MellowAdmDemo57$b9cfc5266bd8401e31019f25cd6faf6f4d3f3b4dc9e2c4d4b1e3bf5ed37c321b', 'admin');

INSERT INTO customers (id, user_id, name, phone)
VALUES (1, 1, '林晓', '13800000001');

INSERT INTO employees (id, user_id, employee_no, name, gender, phone, position) VALUES
    (1, 2, 'MC-001', '许晨', '女', '13800000002', '咖啡师'),
    (2, 3, 'MC-002', '周岚', '女', '13800000003', '店长');

INSERT INTO categories (id, name) VALUES
    (1, '经典咖啡'), (2, '风味咖啡'), (3, '冷萃与茶饮');

INSERT INTO products (id, category_id, name, description, price, image_path) VALUES
    (1, 1, '美式咖啡', '浓缩与净水调和，风味干净明亮。', 18.00, '/images/coffee-americano.jpg'),
    (2, 1, '经典拿铁', '双份浓缩搭配鲜牛奶，柔和顺口。', 26.00, '/images/coffee-latte.jpg'),
    (3, 1, '卡布奇诺', '醇厚浓缩加上持久而细密的奶泡。', 27.00, '/images/coffee-cappuccino.jpg'),
    (4, 1, '馥芮白', '奶量更紧凑，浓缩风味更集中。', 28.00, '/images/coffee-flat-white.jpg'),
    (5, 2, '巧克力摩卡', '咖啡、牛奶与巧克力酱调和。', 30.00, '/images/coffee-mocha.jpg'),
    (6, 2, '焦糖拿铁', '鲜奶与焦糖糖浆衬托烘焙香气。', 29.00, '/images/coffee-caramel.jpg'),
    (7, 3, '冷萃咖啡', '低温慢萃，冷饮口感清爽。', 24.00, '/images/coffee-cold-brew.jpg'),
    (8, 3, '抹茶拿铁', '抹茶粉与鲜奶融合，口感清甜。', 28.00, '/images/coffee-matcha.jpg');

INSERT INTO ingredients (id, name, unit, stock, low_threshold) VALUES
    (1, '拼配咖啡豆', 'g', 2400, 360),
    (2, '鲜牛奶', 'ml', 6000, 1000),
    (3, '巧克力酱', 'g', 650, 100),
    (4, '焦糖糖浆', 'ml', 240, 250),
    (5, '冷萃基底', 'ml', 1800, 400),
    (6, '抹茶粉', 'g', 0, 60),
    (7, '净水', 'ml', 10000, 1000);

INSERT INTO recipes (product_id, ingredient_id, quantity) VALUES
    (1, 1, 18), (1, 7, 220),
    (2, 1, 18), (2, 2, 200),
    (3, 1, 18), (3, 2, 140),
    (4, 1, 20), (4, 2, 150),
    (5, 1, 18), (5, 2, 180), (5, 3, 25),
    (6, 1, 18), (6, 2, 190), (6, 4, 20),
    (7, 5, 180), (7, 7, 60),
    (8, 2, 180), (8, 6, 8);

COMMIT;

-- Use the same order procedure as the application for the sample orders.
CALL sp_place_order(1, JSON_ARRAY(JSON_OBJECT('product_id', 3, 'quantity', 1)), @finished_order);
SET @sample_created = NOW(6) - INTERVAL 45 MINUTE;

START TRANSACTION;
UPDATE orders SET created_at = @sample_created WHERE id = @finished_order;
UPDATE order_status_logs
SET created_at = @sample_created WHERE order_id = @finished_order AND current_status = 'pending';
UPDATE inventory_logs
SET created_at = @sample_created WHERE order_id = @finished_order;

UPDATE orders SET status = 'preparing', prepared_by = 1, started_at = @sample_created + INTERVAL 2 MINUTE
WHERE id = @finished_order;
UPDATE orders SET status = 'ready', prepared_at = @sample_created + INTERVAL 6 MINUTE
WHERE id = @finished_order;
UPDATE orders SET status = 'completed', completed_at = @sample_created + INTERVAL 8 MINUTE
WHERE id = @finished_order;
UPDATE order_status_logs
SET created_at = CASE current_status
    WHEN 'preparing' THEN @sample_created + INTERVAL 2 MINUTE
    WHEN 'ready' THEN @sample_created + INTERVAL 6 MINUTE
    WHEN 'completed' THEN @sample_created + INTERVAL 8 MINUTE
    ELSE created_at
END
WHERE order_id = @finished_order;

INSERT INTO reviews (order_id, rating, comment, created_at)
VALUES (@finished_order, 5, '奶泡细腻，出餐也很快。', @sample_created + INTERVAL 10 MINUTE);
COMMIT;

CALL sp_place_order(1, JSON_ARRAY(
    JSON_OBJECT('product_id', 1, 'quantity', 1),
    JSON_OBJECT('product_id', 6, 'quantity', 1)
), @open_order);

-- Rollback demonstration after import: order one product 2 and one product 8.
-- Ingredient 6 (抹茶粉) starts at zero while product 2 can be fulfilled.

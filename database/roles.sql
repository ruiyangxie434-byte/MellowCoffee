-- Run after schema.sql as the database administrator.
-- These database roles are separate from customer/kitchen/admin application roles.
CREATE ROLE IF NOT EXISTS 'mellow_coffee_app', 'mellow_coffee_reporting';

GRANT SELECT ON mellow_coffee.* TO 'mellow_coffee_app';
GRANT UPDATE (active) ON mellow_coffee.users TO 'mellow_coffee_app';
GRANT UPDATE (name, phone) ON mellow_coffee.customers TO 'mellow_coffee_app';
GRANT UPDATE (employee_no, name, gender, phone, position)
    ON mellow_coffee.employees TO 'mellow_coffee_app';
GRANT INSERT ON mellow_coffee.reviews TO 'mellow_coffee_app';
GRANT INSERT, UPDATE (category_id, name, description, price, image_path, active)
    ON mellow_coffee.products TO 'mellow_coffee_app';
GRANT INSERT, UPDATE (name, unit, stock, low_threshold)
    ON mellow_coffee.ingredients TO 'mellow_coffee_app';
GRANT INSERT, DELETE ON mellow_coffee.recipes TO 'mellow_coffee_app';
GRANT UPDATE (status, prepared_by, started_at, prepared_at, completed_at)
    ON mellow_coffee.orders TO 'mellow_coffee_app';
GRANT EXECUTE ON PROCEDURE mellow_coffee.sp_place_order TO 'mellow_coffee_app';
GRANT EXECUTE ON PROCEDURE mellow_coffee.sp_employee_order_count TO 'mellow_coffee_app';

GRANT SELECT ON mellow_coffee.v_employee_info TO 'mellow_coffee_reporting';
GRANT SELECT ON mellow_coffee.v_low_stock TO 'mellow_coffee_reporting';
GRANT EXECUTE ON PROCEDURE mellow_coffee.sp_employee_order_count TO 'mellow_coffee_reporting';

-- Example for a separately provisioned local database account:
-- GRANT 'mellow_coffee_app' TO 'mellow_app'@'localhost';
-- SET DEFAULT ROLE 'mellow_coffee_app' TO 'mellow_app'@'localhost';

-- Run once as an administrator after roles.sql. Save the generated password to the local .env.
CREATE USER 'mellow_app'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT 'mellow_coffee_app' TO 'mellow_app'@'localhost';
SET DEFAULT ROLE 'mellow_coffee_app' TO 'mellow_app'@'localhost';

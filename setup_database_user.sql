CREATE DATABASE IF NOT EXISTS ev_charging_system;

CREATE USER IF NOT EXISTS 'ev_app'@'localhost' IDENTIFIED BY 'change_this_password';
GRANT ALL PRIVILEGES ON ev_charging_system.* TO 'ev_app'@'localhost';
FLUSH PRIVILEGES;

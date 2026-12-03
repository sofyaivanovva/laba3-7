CREATE TABLE app_users (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(60) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('manager', 'worker', 'inspector')),
    work_type TEXT CHECK (work_type IN ('plumbing', 'electrical')),
    district TEXT CHECK (district IN ('central', 'north', 'south')),
    CHECK ((role = 'manager' AND work_type IS NOT NULL AND district IS NULL)
        OR (role = 'worker' AND work_type IS NOT NULL AND district IS NOT NULL)
        OR (role = 'inspector' AND work_type IS NULL AND district IS NOT NULL))
);

-- Демонстрационные учётные записи; общий учебный пароль описан в README.
INSERT INTO app_users (username, display_name, role, work_type, district, password_hash) VALUES
    ('manager_plumbing', 'Руководитель сантехников', 'manager', 'plumbing', NULL, 'scrypt:32768:8:1$S5wQ3oEI5Iz3bLXo$f25e148203e2b9b0f2137b7ca68c6e9be38d5fc083905e6baf0c35ea94248c583b2531858e15e7f7d7198e8117e3fc003f3b56d6f53c99e6356602dc82d9f454'),
    ('manager_electrical', 'Руководитель электриков', 'manager', 'electrical', NULL, 'scrypt:32768:8:1$ueCmSFbWCuw21vU0$f61bd2c58e25273733711246b1e0ba30c67ba83d42e8dc7a701469b3c86accfd264f18731cc95e0de31a66203a485e532bee9e1ef37b28e342031e3a3ba2869b'),
    ('worker_plumbing_central', 'Сантехник Центрального района', 'worker', 'plumbing', 'central', 'scrypt:32768:8:1$fweuDvuO9PiVnO7o$a0dec5f781c57c21454813b50ec17bf319c397a4e72f196f56a9f94d07f89cc53fb425f02d319ef4252831a885775c08ba697db73015e5718b4745ad37150021'),
    ('worker_plumbing_north', 'Сантехник Северного района', 'worker', 'plumbing', 'north', 'scrypt:32768:8:1$yfmMlE7iVpNR0Qzd$554ef51d7fbef5df479590378c9bf8eb23c41986ffafbe24ea970cc09ed73d3c9f292aafddad1266319dec4c77b826f7471cdba51eb6dd1501d314e49baa3b97'),
    ('worker_electrical_central', 'Электрик Центрального района', 'worker', 'electrical', 'central', 'scrypt:32768:8:1$S9qsVLqJedwHo58d$9a1a5369e8bf9f78438ff0422c09981da17c63b16872e656e023e2255e1b7d7c4286b3a1e0afbefa8b622ccfa9fe65d4970e640a303c967aa0e1cadcdef05a13'),
    ('inspector_central', 'Проверяющий Центрального района', 'inspector', NULL, 'central', 'scrypt:32768:8:1$X0W11Ya5RbNMYCqh$9821883c7eec596f97ee7a66a387e5aa66ecf4091e513d46cf823a6b36376e4f10e7a9b4c36e7c26be59c250c5af624350d434d0e77b0c3cbf6c0569f4492e8f'),
    ('inspector_north', 'Проверяющий Северного района', 'inspector', NULL, 'north', 'scrypt:32768:8:1$neLYmKgcvX4JbM0Y$b66a2fcfadab873247981c06ac6fc2315f83ccfbeb46dab0b0fff64605a2aa183fae11a2245010aaef361d732d28c1534e583fafc5f1dcd3b9a852be8d088fab');

-- Дополняем примеры всеми сочетаниями вида работ, района и статуса.
INSERT INTO work_requests (title, work_type, district, status)
SELECT 'Учебная заявка: ' || w.label || ', ' || d.label || ', ' || s.label, w.code, d.code, s.code
FROM (VALUES ('plumbing', 'сантехника'), ('electrical', 'электрика')) AS w(code, label)
CROSS JOIN (VALUES ('central', 'Центральный'), ('north', 'Северный'), ('south', 'Южный')) AS d(code, label)
CROSS JOIN (VALUES ('created', 'создана'), ('in_progress', 'в работе'), ('completed', 'выполнена'), ('confirmed', 'подтверждена')) AS s(code, label);

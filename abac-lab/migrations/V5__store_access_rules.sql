CREATE TABLE access_roles (code TEXT PRIMARY KEY, title TEXT NOT NULL);
INSERT INTO access_roles VALUES ('manager', 'Руководитель'), ('worker', 'Исполнитель'), ('inspector', 'Проверяющий');
ALTER TABLE app_users ADD CONSTRAINT fk_app_users_role FOREIGN KEY (role) REFERENCES access_roles (code);
ALTER TABLE app_users ADD COLUMN attributes JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(attributes) = 'object');
ALTER TABLE work_requests ADD COLUMN attributes JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(attributes) = 'object');

CREATE TABLE access_rules (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    action TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    conditions JSONB NOT NULL CHECK (jsonb_typeof(conditions) = 'array' AND jsonb_array_length(conditions) > 0)
);

-- Условия сравнивают атрибуты субъекта, объекта и заданные значения.
INSERT INTO access_rules (name, action, conditions) VALUES
    ('manager_view', 'view', '[{"left": {"subject": "role"}, "op": "eq", "right": {"value": "manager"}}, {"left": {"subject": "work_type"}, "op": "eq", "right": {"object": "work_type"}}]'::jsonb),
    ('worker_view', 'view', '[{"left": {"subject": "role"}, "op": "eq", "right": {"value": "worker"}}, {"left": {"subject": "work_type"}, "op": "eq", "right": {"object": "work_type"}}, {"left": {"subject": "district"}, "op": "eq", "right": {"object": "district"}}]'::jsonb),
    ('worker_in_progress', 'in_progress', '[{"left": {"subject": "role"}, "op": "eq", "right": {"value": "worker"}}, {"left": {"subject": "work_type"}, "op": "eq", "right": {"object": "work_type"}}, {"left": {"subject": "district"}, "op": "eq", "right": {"object": "district"}}, {"left": {"object": "status"}, "op": "eq", "right": {"value": "created"}}]'::jsonb),
    ('worker_completed', 'completed', '[{"left": {"subject": "role"}, "op": "eq", "right": {"value": "worker"}}, {"left": {"subject": "work_type"}, "op": "eq", "right": {"object": "work_type"}}, {"left": {"subject": "district"}, "op": "eq", "right": {"object": "district"}}, {"left": {"object": "status"}, "op": "eq", "right": {"value": "in_progress"}}]'::jsonb),
    ('inspector_view', 'view', '[{"left": {"subject": "role"}, "op": "eq", "right": {"value": "inspector"}}, {"left": {"subject": "district"}, "op": "eq", "right": {"object": "district"}}, {"left": {"object": "status"}, "op": "eq", "right": {"value": "completed"}}]'::jsonb),
    ('inspector_confirmed', 'confirmed', '[{"left": {"subject": "role"}, "op": "eq", "right": {"value": "inspector"}}, {"left": {"subject": "district"}, "op": "eq", "right": {"object": "district"}}, {"left": {"object": "status"}, "op": "eq", "right": {"value": "completed"}}]'::jsonb);

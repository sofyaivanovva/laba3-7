CREATE INDEX ix_work_requests_status ON work_requests (status);

INSERT INTO work_requests (title, work_type, district) VALUES
    ('Заменить кран в помещении', 'plumbing', 'central'),
    ('Починить освещение в подъезде', 'electrical', 'north');

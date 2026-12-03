CREATE TABLE work_requests (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title VARCHAR(120) NOT NULL CHECK (length(trim(title)) > 0),
    work_type VARCHAR(20) NOT NULL CHECK (work_type IN ('plumbing', 'electrical')),
    district VARCHAR(20) NOT NULL CHECK (district IN ('central', 'north', 'south')),
    status VARCHAR(20) NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'in_progress', 'completed', 'confirmed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

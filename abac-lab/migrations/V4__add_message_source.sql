ALTER TABLE work_requests ADD COLUMN source_event_id UUID UNIQUE;
ALTER TABLE work_requests ADD COLUMN source_request_id BIGINT;

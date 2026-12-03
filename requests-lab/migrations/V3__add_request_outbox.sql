CREATE TABLE request_outbox (
    event_id UUID PRIMARY KEY,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
CREATE INDEX ix_request_outbox_pending ON request_outbox (created_at) WHERE published_at IS NULL;

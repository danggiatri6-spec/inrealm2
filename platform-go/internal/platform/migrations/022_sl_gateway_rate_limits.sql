-- Bounded per-gateway rate-limit state for SL region-presence polling.
-- One row per credential avoids unbounded per-avatar/IP key cardinality.
CREATE TABLE IF NOT EXISTS sl_gateway_rate_limits (
    gateway_id UUID PRIMARY KEY REFERENCES sl_gateway_credentials(id) ON DELETE CASCADE,
    window_started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    request_count INTEGER NOT NULL DEFAULT 0 CHECK (request_count >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

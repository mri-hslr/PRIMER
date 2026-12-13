-- PRIMER migration 009: authoritative hint counts and server-side response time.
-- All changes are additive and preserve existing interaction history.

ALTER TABLE question_assignments
    ADD COLUMN IF NOT EXISTS hints_revealed SMALLINT NOT NULL DEFAULT 0;

ALTER TABLE question_assignments
    ADD COLUMN IF NOT EXISTS first_served_at TIMESTAMPTZ;

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS client_hints_used SMALLINT;

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS client_response_time_ms INTEGER;

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS server_timing_valid BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS update_weight DOUBLE PRECISION NOT NULL DEFAULT 1.0;

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS low_confidence BOOLEAN NOT NULL DEFAULT FALSE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'interactions_update_weight_range'
    ) THEN
        ALTER TABLE interactions
            ADD CONSTRAINT interactions_update_weight_range
            CHECK (update_weight >= 0 AND update_weight <= 1);
    END IF;
END $$;

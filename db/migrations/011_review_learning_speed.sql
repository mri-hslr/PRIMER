-- PRIMER migration 011: review memory and estimated learning speed.
ALTER TABLE mastery_state
    ADD COLUMN IF NOT EXISTS peak_p DOUBLE PRECISION;

UPDATE mastery_state SET peak_p = p_known WHERE peak_p IS NULL;
ALTER TABLE mastery_state ALTER COLUMN peak_p SET DEFAULT 0;
ALTER TABLE mastery_state ALTER COLUMN peak_p SET NOT NULL;

CREATE TABLE IF NOT EXISTS student_profile (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    learn_mult DOUBLE PRECISION NOT NULL DEFAULT 1.0
        CHECK (learn_mult >= 0.5 AND learn_mult <= 2.0),
    n_obs INTEGER NOT NULL DEFAULT 0 CHECK (n_obs >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE interactions ADD COLUMN IF NOT EXISTS learn_mult DOUBLE PRECISION NOT NULL DEFAULT 1.0;
ALTER TABLE interactions ADD COLUMN IF NOT EXISTS assignment_id UUID REFERENCES question_assignments(id) ON DELETE SET NULL;
ALTER TABLE interactions ADD COLUMN IF NOT EXISTS features JSONB NOT NULL DEFAULT '{}'::jsonb;

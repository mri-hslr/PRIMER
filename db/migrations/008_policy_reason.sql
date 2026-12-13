-- PRIMER migration 008: optional explanation for an interaction's policy action.
-- Additive only; existing interaction history is left untouched.

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS policy_reason TEXT;

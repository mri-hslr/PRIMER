-- PRIMER migration 010: capture tagged misconceptions from deterministic grading.
-- Additive only; historical interactions remain NULL.

ALTER TABLE interactions
    ADD COLUMN IF NOT EXISTS misconception TEXT;

-- PRIMER migration 006: account status for database-backed authorization.
-- Existing accounts remain active; new accounts use the same safe default.
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

CREATE INDEX IF NOT EXISTS users_active_role_idx
    ON users (role, is_active);

-- PRIMER migration 005: persistent question assignments.

CREATE TABLE IF NOT EXISTS question_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id BIGINT NOT NULL
        REFERENCES users(id) ON DELETE CASCADE,

    question_id UUID NOT NULL
        REFERENCES polynomial_questions(id) ON DELETE RESTRICT,

    concept_id TEXT NOT NULL
        REFERENCES skills(concept_id) ON DELETE RESTRICT,

    difficulty INTEGER NOT NULL
        CHECK (difficulty BETWEEN 0 AND 100),

    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'answered', 'cancelled')),

    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    answered_at TIMESTAMPTZ,

    CHECK (
        (status = 'answered' AND answered_at IS NOT NULL)
        OR
        (status <> 'answered' AND answered_at IS NULL)
    )
);

CREATE UNIQUE INDEX question_assignments_one_active_per_student
    ON question_assignments (user_id)
    WHERE status = 'active';

CREATE INDEX question_assignments_user_history_idx
    ON question_assignments (user_id, assigned_at DESC);

ALTER TABLE interactions
    ADD COLUMN assignment_id UUID
        REFERENCES question_assignments(id) ON DELETE SET NULL;

CREATE UNIQUE INDEX interactions_assignment_id_uq
    ON interactions (assignment_id)
    WHERE assignment_id IS NOT NULL;

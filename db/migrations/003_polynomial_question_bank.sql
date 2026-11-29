-- PRIMER migration 003: full polynomial question bank.
-- JSON question IDs (for example c9.poly.add_sub.0001) go into external_id.
-- The UUID id is the database's internal primary key.

CREATE TABLE IF NOT EXISTS polynomial_questions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_id TEXT NOT NULL UNIQUE,
    concept_id TEXT NOT NULL
        REFERENCES skills(concept_id) ON DELETE RESTRICT,
    difficulty INTEGER NOT NULL
        CHECK (difficulty BETWEEN 0 AND 100),
    question_type TEXT,
    cognitive_level TEXT,
    question_text TEXT NOT NULL,
    answer TEXT NOT NULL,
    answer_format TEXT,
    hints JSONB NOT NULL DEFAULT '[]'::jsonb,
    solution JSONB,
    solution_steps JSONB,
    common_mistakes JSONB NOT NULL DEFAULT '[]'::jsonb,
    wrong_options JSONB NOT NULL DEFAULT '[]'::jsonb,
    check_payload JSONB,
    source_type TEXT NOT NULL DEFAULT 'bank'
        CHECK (source_type IN ('bank', 'generated', 'llm', 'imported')),
    is_probe BOOLEAN NOT NULL DEFAULT FALSE,
    verified_by_code BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS polynomial_questions_concept_difficulty_idx
    ON polynomial_questions (concept_id, difficulty)
    WHERE is_active = TRUE AND is_probe = FALSE;

CREATE INDEX IF NOT EXISTS polynomial_questions_concept_probe_idx
    ON polynomial_questions (concept_id, is_probe, is_active);

CREATE INDEX IF NOT EXISTS polynomial_questions_external_id_idx
    ON polynomial_questions (external_id);

ALTER TABLE interactions
    ADD CONSTRAINT interactions_question_id_fkey
    FOREIGN KEY (question_id)
    REFERENCES polynomial_questions(id)
    ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS interactions_question_id_idx
    ON interactions (question_id);

-- Keep question_external_id as a historical snapshot so interactions remain
-- understandable even if a question is later retired from the active bank.

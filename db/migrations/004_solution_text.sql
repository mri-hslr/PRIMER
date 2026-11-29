-- PRIMER migration 004: align solution storage with the JSON question pools.
-- Source question pools store `solution` as plain text, not a JSON object.

ALTER TABLE polynomial_questions
    ALTER COLUMN solution TYPE TEXT
    USING CASE
        WHEN solution IS NULL THEN NULL
        WHEN jsonb_typeof(solution) = 'string' THEN solution #>> '{}'
        ELSE solution::text
    END;

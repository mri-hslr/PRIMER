-- PRIMER migration 007: mirror the versioned global trained BKT artifact.
-- Source artifact: backend/model_artifacts/bkt_parameters_v1.json
-- Historical parameter rows are retained; only active rows are switched.
-- This migration does not touch learner mastery or interaction records.

UPDATE bkt_parameters AS current
SET is_active = FALSE
FROM skills AS skill
WHERE current.concept_id = skill.concept_id
  AND skill.is_active = TRUE
  AND current.is_active = TRUE
  AND (
      current.p_l0 IS DISTINCT FROM 0.7310555051456016
      OR current.p_t IS DISTINCT FROM 0.05631278115221382
      OR current.p_g IS DISTINCT FROM 0.27415996596787057
      OR current.p_s IS DISTINCT FROM 0.21036818041726274
      OR current.source IS DISTINCT FROM 'fitted'
      OR current.fitted_on_n IS DISTINCT FROM 209716
  );

INSERT INTO bkt_parameters
    (concept_id, p_l0, p_t, p_g, p_s, source, fitted_on_n, is_active)
SELECT
    skill.concept_id,
    0.7310555051456016,
    0.05631278115221382,
    0.27415996596787057,
    0.21036818041726274,
    'fitted',
    209716,
    TRUE
FROM skills AS skill
LEFT JOIN bkt_parameters AS active
    ON active.concept_id = skill.concept_id
   AND active.is_active = TRUE
WHERE skill.is_active = TRUE
  AND active.id IS NULL;

-- PRIMER migration 002: seed all 19 polynomial concepts and prerequisites.
-- The concept IDs and prerequisite edges match content/concepts_maps/c9_poly.json.

INSERT INTO skills (concept_id, name, sort_order, description) VALUES
('c9.poly.intro', 'Introduction to Polynomials', 1, 'Recognize and understand polynomials.'),
('c9.poly.terms_coeff', 'Terms and Coefficients', 2, 'Identify terms, coefficients, and constants.'),
('c9.poly.degree', 'Degree of a Polynomial', 3, 'Determine the degree of a polynomial.'),
('c9.poly.classify_terms', 'Classification by Number of Terms', 4, 'Classify monomials, binomials, and trinomials.'),
('c9.poly.classify_degree', 'Classification by Degree', 5, 'Classify constant, linear, quadratic, and higher-degree polynomials.'),
('c9.poly.value_at_point', 'Value at a Point', 6, 'Evaluate a polynomial at a given value.'),
('c9.poly.zero_of_poly', 'Zero of a Polynomial', 7, 'Understand and identify zeros of a polynomial.'),
('c9.poly.zero_linear', 'Zero of a Linear Polynomial', 8, 'Find zeros of linear polynomials.'),
('c9.poly.add_sub', 'Polynomial Addition and Subtraction', 9, 'Add and subtract polynomials.'),
('c9.poly.multiply', 'Polynomial Multiplication', 10, 'Multiply polynomial expressions.'),
('c9.poly.identities_square', 'Algebraic Identities: Squares', 11, 'Apply square identities.'),
('c9.poly.identities_cubic', 'Algebraic Identities: Cubes', 12, 'Apply cubic identities.'),
('c9.poly.long_division', 'Polynomial Long Division', 13, 'Divide polynomials using long division.'),
('c9.poly.remainder_theorem', 'Remainder Theorem', 14, 'Apply the remainder theorem.'),
('c9.poly.factor_theorem', 'Factor Theorem', 15, 'Apply the factor theorem.'),
('c9.poly.factor_common', 'Common Factorisation', 16, 'Factor expressions by taking common factors.'),
('c9.poly.factor_quadratic', 'Quadratic Factorisation', 17, 'Factor quadratic polynomial expressions.'),
('c9.poly.factor_by_identities', 'Factorisation Using Identities', 18, 'Factor expressions using algebraic identities.'),
('c9.poly.factor_cubic', 'Cubic Factorisation', 19, 'Factor cubic polynomials.')
ON CONFLICT (concept_id) DO UPDATE SET
    name = EXCLUDED.name,
    sort_order = EXCLUDED.sort_order,
    description = EXCLUDED.description;

INSERT INTO skill_prerequisites (concept_id, prerequisite_concept_id) VALUES
('c9.poly.terms_coeff', 'c9.poly.intro'),
('c9.poly.degree', 'c9.poly.intro'),
('c9.poly.classify_terms', 'c9.poly.terms_coeff'),
('c9.poly.classify_degree', 'c9.poly.degree'),
('c9.poly.value_at_point', 'c9.poly.intro'),
('c9.poly.zero_of_poly', 'c9.poly.value_at_point'),
('c9.poly.zero_linear', 'c9.poly.zero_of_poly'),
('c9.poly.zero_linear', 'c9.poly.classify_degree'),
('c9.poly.add_sub', 'c9.poly.terms_coeff'),
('c9.poly.multiply', 'c9.poly.add_sub'),
('c9.poly.identities_square', 'c9.poly.multiply'),
('c9.poly.identities_cubic', 'c9.poly.identities_square'),
('c9.poly.long_division', 'c9.poly.multiply'),
('c9.poly.long_division', 'c9.poly.degree'),
('c9.poly.remainder_theorem', 'c9.poly.value_at_point'),
('c9.poly.remainder_theorem', 'c9.poly.long_division'),
('c9.poly.factor_theorem', 'c9.poly.remainder_theorem'),
('c9.poly.factor_theorem', 'c9.poly.zero_of_poly'),
('c9.poly.factor_common', 'c9.poly.terms_coeff'),
('c9.poly.factor_quadratic', 'c9.poly.factor_common'),
('c9.poly.factor_quadratic', 'c9.poly.multiply'),
('c9.poly.factor_by_identities', 'c9.poly.identities_square'),
('c9.poly.factor_by_identities', 'c9.poly.factor_common'),
('c9.poly.factor_cubic', 'c9.poly.factor_theorem'),
('c9.poly.factor_cubic', 'c9.poly.long_division')
ON CONFLICT (concept_id, prerequisite_concept_id) DO NOTHING;

-- Initial baseline only. These values are not fitted per-concept estimates.
INSERT INTO bkt_parameters
    (concept_id, p_l0, p_t, p_g, p_s, source, fitted_on_n, is_active)
SELECT concept_id, 0.30, 0.20, 0.20, 0.10, 'manual', NULL, TRUE
FROM skills
WHERE concept_id LIKE 'c9.poly.%'
ON CONFLICT DO NOTHING;

import type { WorldConcept, WorldBiome } from "./types"

// Read-only structure snapshot copied from db/migrations/002_seed_skills_and_params.sql.
// Deliberately excludes descriptions, learner identity, status, availability,
// interaction history, estimates, question data, and all other user state.
export const WORLD_GRAPH_SNAPSHOT: WorldConcept[] = [
  { concept_id: "c9.poly.intro", name: "Introduction to Polynomials", prerequisites: [] },
  { concept_id: "c9.poly.terms_coeff", name: "Terms and Coefficients", prerequisites: ["c9.poly.intro"] },
  { concept_id: "c9.poly.degree", name: "Degree of a Polynomial", prerequisites: ["c9.poly.intro"] },
  { concept_id: "c9.poly.classify_terms", name: "Classification by Number of Terms", prerequisites: ["c9.poly.terms_coeff"] },
  { concept_id: "c9.poly.classify_degree", name: "Classification by Degree", prerequisites: ["c9.poly.degree"] },
  { concept_id: "c9.poly.value_at_point", name: "Value at a Point", prerequisites: ["c9.poly.intro"] },
  { concept_id: "c9.poly.zero_of_poly", name: "Zero of a Polynomial", prerequisites: ["c9.poly.value_at_point"] },
  { concept_id: "c9.poly.zero_linear", name: "Zero of a Linear Polynomial", prerequisites: ["c9.poly.zero_of_poly", "c9.poly.classify_degree"] },
  { concept_id: "c9.poly.add_sub", name: "Polynomial Addition and Subtraction", prerequisites: ["c9.poly.terms_coeff"] },
  { concept_id: "c9.poly.multiply", name: "Polynomial Multiplication", prerequisites: ["c9.poly.add_sub"] },
  { concept_id: "c9.poly.identities_square", name: "Algebraic Identities: Squares", prerequisites: ["c9.poly.multiply"] },
  { concept_id: "c9.poly.identities_cubic", name: "Algebraic Identities: Cubes", prerequisites: ["c9.poly.identities_square"] },
  { concept_id: "c9.poly.long_division", name: "Polynomial Long Division", prerequisites: ["c9.poly.multiply", "c9.poly.degree"] },
  { concept_id: "c9.poly.remainder_theorem", name: "Remainder Theorem", prerequisites: ["c9.poly.value_at_point", "c9.poly.long_division"] },
  { concept_id: "c9.poly.factor_theorem", name: "Factor Theorem", prerequisites: ["c9.poly.remainder_theorem", "c9.poly.zero_of_poly"] },
  { concept_id: "c9.poly.factor_common", name: "Common Factorisation", prerequisites: ["c9.poly.terms_coeff"] },
  { concept_id: "c9.poly.factor_quadratic", name: "Quadratic Factorisation", prerequisites: ["c9.poly.factor_common", "c9.poly.multiply"] },
  { concept_id: "c9.poly.factor_by_identities", name: "Factorisation Using Identities", prerequisites: ["c9.poly.identities_square", "c9.poly.factor_common"] },
  { concept_id: "c9.poly.factor_cubic", name: "Cubic Factorisation", prerequisites: ["c9.poly.factor_theorem", "c9.poly.long_division"] },
]

const biomeDefinitions: Array<Omit<WorldBiome, "concepts"> & { prefix: string }> = [
  { id: "foundations", name: "The First Continent", prefix: "c9.poly.intro", longitude: -132, latitude: 23 },
  { id: "values", name: "The Value Sea", prefix: "c9.poly.value_at_point", longitude: -47, latitude: -8 },
  { id: "operations", name: "The Operation Range", prefix: "c9.poly.add_sub", longitude: 38, latitude: 18 },
  { id: "identities", name: "The Pattern Highlands", prefix: "c9.poly.identities_square", longitude: 121, latitude: -14 },
  { id: "theorems", name: "The Theorem Coast", prefix: "c9.poly.remainder_theorem", longitude: 177, latitude: 31 },
  { id: "factorisation", name: "The Factor Wilds", prefix: "c9.poly.factor_common", longitude: 67, latitude: -38 },
]

const biomeForConcept: Record<string, string> = {
  "c9.poly.intro": "foundations", "c9.poly.terms_coeff": "foundations", "c9.poly.degree": "foundations",
  "c9.poly.classify_terms": "foundations", "c9.poly.classify_degree": "foundations",
  "c9.poly.value_at_point": "values", "c9.poly.zero_of_poly": "values", "c9.poly.zero_linear": "values",
  "c9.poly.add_sub": "operations", "c9.poly.multiply": "operations", "c9.poly.long_division": "operations",
  "c9.poly.identities_square": "identities", "c9.poly.identities_cubic": "identities",
  "c9.poly.remainder_theorem": "theorems", "c9.poly.factor_theorem": "theorems",
  "c9.poly.factor_common": "factorisation", "c9.poly.factor_quadratic": "factorisation",
  "c9.poly.factor_by_identities": "factorisation", "c9.poly.factor_cubic": "factorisation",
}

export const WORLD_BIOME_BY_CONCEPT = biomeForConcept

export const WORLD_BIOMES: WorldBiome[] = biomeDefinitions.map((biome) => ({
  id: biome.id,
  name: biome.name,
  longitude: biome.longitude,
  latitude: biome.latitude,
  concepts: WORLD_GRAPH_SNAPSHOT.filter((concept) => biomeForConcept[concept.concept_id] === biome.id).map((concept) => concept.concept_id),
}))

const biomeSlots = new Map<string, number>()
const conceptCoordinates = new Map<string, [number, number, number]>()

for (const concept of WORLD_GRAPH_SNAPSHOT) {
  const biomeId = biomeForConcept[concept.concept_id] ?? "foundations"
  const biome = WORLD_BIOMES.find((entry) => entry.id === biomeId)!
  const slot = biomeSlots.get(biomeId) ?? 0
  biomeSlots.set(biomeId, slot + 1)
  const siblings = WORLD_GRAPH_SNAPSHOT.filter((item) => biomeForConcept[item.concept_id] === biomeId).length
  const spread = (slot - (siblings - 1) / 2) * 12
  const lat = (biome.latitude + spread) * Math.PI / 180
  const lon = (biome.longitude + (slot % 2 ? 7 : -7)) * Math.PI / 180
  conceptCoordinates.set(concept.concept_id, [Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon)])
}

export function coordinatesFor(conceptId: string): [number, number, number] {
  return conceptCoordinates.get(conceptId) ?? [0, 0, 1]
}

import type { LearningConcept } from "@/lib/types"

export type WorldConcept = Pick<LearningConcept, "concept_id" | "name" | "prerequisites"> &
  Partial<Omit<LearningConcept, "concept_id" | "name" | "prerequisites">>

export interface WorldBiome {
  id: string
  name: string
  concepts: string[]
  longitude: number
  latitude: number
}

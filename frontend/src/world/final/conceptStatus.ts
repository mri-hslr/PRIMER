import type { ConceptStatus } from "@/lib/types"
import { readColorToken } from "@/styles/readToken"

const STATUS_COLOR_TOKEN: Record<ConceptStatus, string> = {
  estimated_strong: "--starlight",
  learning: "--lilac",
  needs_reinforcement: "--rose",
  available: "--day",
  not_explored: "--day-muted",
}

export const CONCEPT_STATUS_LABEL: Record<ConceptStatus, string> = {
  estimated_strong: "estimated strong",
  learning: "learning",
  needs_reinforcement: "needs reinforcement",
  available: "available",
  not_explored: "not explored",
}

export const CONCEPT_STATUS_CLASS: Record<ConceptStatus, string> = {
  estimated_strong: "status-strong",
  learning: "status-learning",
  needs_reinforcement: "status-revisit",
  available: "status-available",
  not_explored: "status-unexplored",
}

export function getConceptStatusColor(status: ConceptStatus) {
  return readColorToken(STATUS_COLOR_TOKEN[status])
}

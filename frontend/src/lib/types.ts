export interface User {
  id: number
  email: string
  display_name: string
  role: string
}

export interface AuthResponse {
  token: string
  user: User
}

export type ConceptStatus =
  | "available"
  | "not_explored"
  | "learning"
  | "needs_reinforcement"
  | "estimated_strong"

export interface LearningConcept {
  concept_id: string
  name: string
  description: string | null
  prerequisites: string[]
  status: ConceptStatus
  available: boolean
  estimated_understanding: number | null
  interaction_count: number
  correct_count: number
  last_activity_at: string | null
}

export interface LearningMapResponse {
  concepts: LearningConcept[]
}

export interface Assignment {
  assignment_id: string
  question_id: string
  external_id: string
  concept_id: string
  difficulty: number
  question_text: string
  hints: string[]
}

export interface AnswerResult {
  interaction_id: number
  assignment_id: string
  concept_id: string
  correct: boolean
  estimated_understanding_before: number
  estimated_understanding_after: number
  predicted_probability_correct: number
  action: string
  next_difficulty: string
}

export interface ProgressConcept {
  concept_id: string
  name: string
  estimated_understanding: number | null
  interaction_count: number
  correct_count: number
  last_activity_at: string | null
}

export interface RecentActivity {
  concept_id: string
  concept_name: string
  correct: boolean
  estimated_understanding_after: number | null
  answered_at: string
}

export interface ProgressResponse {
  concepts: ProgressConcept[]
  recent_activity: RecentActivity[]
}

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
  estimated_understanding_now?: number | null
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
  choices?: string[]
  hints_total: number
  hints_revealed: number
  reason?: string
}

export interface SessionSummary {
  session: { id: string; started_at: string; ended_at: string | null; end_reason: string | null }
  concepts: Array<{ concept_id: string; name: string; start_mastery: number | null; end_mastery: number | null; questions: number; accuracy: number; hints_used: number }>
  top_misconceptions: Array<{ tag: string; count: number; text: string | null }>
  practice_next: string[]
  encouragement: string
  questions: number
}

export interface ActiveAssignmentResponse {
  assignment: Assignment | null
  session?: { ended: boolean; end_reason: string; id: string; summary: SessionSummary | null }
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
  hints_used?: number | null
  response_time_ms?: number | null
  update_weight?: number | null
  low_confidence?: boolean
  remediation?: { tag: string; text: string } | null
}

export interface RevealedHint {
  hint: string
  hints_revealed: number
  hints_total: number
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

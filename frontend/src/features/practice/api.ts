import { apiRequest } from "@/lib/api-client"
import type { AnswerResult, Assignment } from "@/lib/types"

export async function fetchActiveAssignment(conceptId?: string, signal?: AbortSignal) {
  const query = conceptId ? `?concept_id=${encodeURIComponent(conceptId)}` : ""
  return apiRequest<{ assignment: Assignment }>(`/api/assignments/active${query}`, {
    signal,
    timeoutMs: 15_000,
  })
}

export function submitAssignmentAnswer(assignmentId: string, answer: string, hintsUsed: number, responseTimeMs: number) {
  return apiRequest<{ result: AnswerResult }>(`/api/assignments/${encodeURIComponent(assignmentId)}/answer`, {
    method: "POST",
    body: JSON.stringify({ answer, hints_used: hintsUsed, response_time_ms: responseTimeMs }),
  })
}

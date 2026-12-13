import { apiRequest } from "@/lib/api-client"
import type { ActiveAssignmentResponse, AnswerResult, RevealedHint } from "@/lib/types"

export async function fetchActiveAssignment(conceptId?: string, signal?: AbortSignal, continueSession = false) {
  const params = new URLSearchParams()
  if (conceptId) params.set("concept_id", conceptId)
  if (continueSession) params.set("continue", "true")
  const query = params.size ? `?${params.toString()}` : ""
  return apiRequest<ActiveAssignmentResponse>(`/api/assignments/active${query}`, {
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

export function revealAssignmentHint(assignmentId: string) {
  return apiRequest<{ hint: RevealedHint }>(`/api/assignments/${encodeURIComponent(assignmentId)}/hint`, {
    method: "POST",
  })
}

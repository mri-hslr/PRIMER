import { apiRequest } from "@/lib/api-client"

export const sendTutorMessage = (message: string, conceptId?: string) =>
  apiRequest<{ reply: string; concept_id: string | null }>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message, concept_id: conceptId ?? null }),
  })

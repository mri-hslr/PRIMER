import { apiRequest } from "@/lib/api-client"
import type { LearningMapResponse } from "@/lib/types"

export const fetchLearningMap = () => apiRequest<LearningMapResponse>("/api/learning-map")

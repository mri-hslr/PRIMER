import { apiRequest } from "@/lib/api-client"
import type { ProgressResponse } from "@/lib/types"

export const fetchProgress = () => apiRequest<ProgressResponse>("/api/progress")

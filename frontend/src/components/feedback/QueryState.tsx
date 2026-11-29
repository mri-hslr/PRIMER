import { AlertCircle, LoaderCircle } from "lucide-react"
import { ApiError } from "@/lib/api-client"

export function LoadingState({ label = "Loading your learning data…" }: { label?: string }) {
  return <div className="query-state" role="status"><LoaderCircle className="spin" size={20} />{label}</div>
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  const message = error instanceof ApiError ? error.message : "Something went wrong while loading this page."
  return <div className="error-state" role="alert"><AlertCircle size={20} /><div><strong>We hit a small snag</strong><p>{message}</p>{retry && <button className="button-secondary" onClick={retry}>Try again</button>}</div></div>
}

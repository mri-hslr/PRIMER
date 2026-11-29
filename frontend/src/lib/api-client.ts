export type ApiErrorBody = { error?: { code?: string; message?: string } }

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
  }
}

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "")

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { token?: string | null; unauthenticated?: boolean; timeoutMs?: number } = {},
): Promise<T> {
  const { token, unauthenticated, headers, timeoutMs, ...init } = options
  const requestHeaders = new Headers(headers)
  if (init.body && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json")
  }
  const accessToken = unauthenticated ? null : token ?? sessionStorage.getItem("primer.accessToken")
  if (accessToken) requestHeaders.set("Authorization", `Bearer ${accessToken}`)

  const controller = new AbortController()
  let timedOut = false
  const forwardAbort = () => controller.abort(init.signal?.reason)
  if (init.signal?.aborted) forwardAbort()
  else init.signal?.addEventListener("abort", forwardAbort, { once: true })
  const timeout = timeoutMs ? window.setTimeout(() => {
    timedOut = true
    controller.abort()
  }, timeoutMs) : undefined

  try {
    const response = await fetch(`${baseUrl}${path}`, { ...init, headers: requestHeaders, signal: controller.signal })
    const contentType = response.headers.get("content-type") ?? ""
    const body: unknown = contentType.includes("application/json") ? await response.json() : null
    if (!response.ok) {
      const error = body as ApiErrorBody | null
      throw new ApiError(
        response.status,
        error?.error?.code ?? "REQUEST_FAILED",
        error?.error?.message ?? "The request could not be completed.",
      )
    }
    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (timedOut) {
      throw new ApiError(408, "REQUEST_TIMEOUT", "This is taking longer than expected. Please try again.")
    }
    if (init.signal?.aborted) throw error
    throw new ApiError(0, "NETWORK_ERROR", "PRIMER could not reach the learning service. Check your connection and try again.")
  } finally {
    if (timeout !== undefined) window.clearTimeout(timeout)
    init.signal?.removeEventListener("abort", forwardAbort)
  }
}

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react"
import { apiRequest } from "@/lib/api-client"
import { queryClient } from "@/lib/query-client"
import { AuthContext } from "@/features/auth/auth-context"
import type { AuthResponse, User } from "@/lib/types"

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem("primer.accessToken"))
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => Boolean(sessionStorage.getItem("primer.accessToken")))
  const restoreGeneration = useRef(0)

  const acceptSession = useCallback((session: AuthResponse) => {
    sessionStorage.setItem("primer.accessToken", session.token)
    setToken(session.token)
    setUser(session.user)
  }, [])

  useEffect(() => {
    let active = true
    const generation = ++restoreGeneration.current
    const storedToken = sessionStorage.getItem("primer.accessToken")
    if (!storedToken) return () => { active = false }
    apiRequest<{ user: User }>("/api/me", { token: storedToken })
      .then(({ user: currentUser }) => { if (active && generation === restoreGeneration.current) setUser(currentUser) })
      .catch(() => {
        if (!active || generation !== restoreGeneration.current) return
        sessionStorage.removeItem("primer.accessToken")
        setToken(null)
        setUser(null)
      })
      .finally(() => { if (active && generation === restoreGeneration.current) setLoading(false) })
    return () => { active = false; if (generation === restoreGeneration.current) restoreGeneration.current += 1 }
  }, [])

  const verifySession = useCallback(async (session: AuthResponse) => {
    const { user: verifiedUser } = await apiRequest<{ user: User }>("/api/me", { token: session.token })
    acceptSession({ ...session, user: verifiedUser })
  }, [acceptSession])

  const login = useCallback(async (email: string, password: string) => {
    const session = await apiRequest<AuthResponse>("/api/login", {
      method: "POST", unauthenticated: true,
      body: JSON.stringify({ email, password }),
    })
    await verifySession(session)
  }, [verifySession])

  const register = useCallback(async (email: string, password: string, displayName: string) => {
    const session = await apiRequest<AuthResponse>("/api/register", {
      method: "POST", unauthenticated: true,
      body: JSON.stringify({ email, password, display_name: displayName }),
    })
    await verifySession(session)
  }, [verifySession])

  const logout = useCallback(() => {
    restoreGeneration.current += 1
    sessionStorage.removeItem("primer.accessToken")
    setToken(null)
    setUser(null)
    queryClient.clear()
  }, [])

  const value = useMemo(() => ({ user, token, loading, login, register, logout }), [user, token, loading, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

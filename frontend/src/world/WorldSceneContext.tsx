/* eslint react-refresh/only-export-components: off */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react"
import { useLocation, useNavigate } from "react-router"
import { useQuery } from "@tanstack/react-query"
import { useAuth } from "@/features/auth/useAuth"
import { fetchLearningMap } from "@/features/explore/api"
import { WORLD_GRAPH_SNAPSHOT } from "@/world/graph"
import type { WorldConcept } from "@/world/types"
import { useMotionPreference } from "@/motion/preference"
import { getSceneAnchorProgress, getSceneIndexAtProgress } from "@/world/motion/narrativeConfig"

export type WorldComposition =
  | "landing"
  | "explore"
  | "practice"
  | "journal"
  | "review"
  | "tutor"
  | "auth"

export type WorldMode = "overview" | "entering" | "immersive" | "exiting"

export type WebGLInfo = {
  status: "probing" | "ready" | "failed" | "lost"
  version: string
  renderer: string
  contextLost: number
  reason: string
}

export type WorldRouteTransition = {
  id: number
  path: string
  destination: Exclude<WorldComposition, "landing" | "auth">
}

type WorldSceneValue = {
  concepts: WorldConcept[]
  demo: boolean
  reducedMotion: boolean
  motionMode: string
  progress: number
  section: number
  composition: WorldComposition
  worldMode: WorldMode
  setWorldMode: (mode: WorldMode) => void
  routeTransition: WorldRouteTransition | null
  requestRouteTransition: (path: string) => void
  completeRouteTransition: (id: number) => void
  sceneReady: boolean
  setSceneReady: (ready: boolean) => void
  finalSectionActive: boolean
  setFinalSectionActive: (active: boolean) => void
  selectedId: string | null
  selectedConcept: WorldConcept | null
  webgl: WebGLInfo
  setProgress: (value: number) => void
  selectConcept: (id: string | null) => void
  setWebGL: (patch: Partial<WebGLInfo>) => void
}

const WorldSceneContext = createContext<WorldSceneValue | null>(null)

export function WorldSceneProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const composition = compositionForPath(location.pathname)
  const { reduced, mode } = useMotionPreference()
  const mapQuery = useQuery({
    queryKey: ["learning-map"],
    queryFn: fetchLearningMap,
    enabled: user?.role === "student" && location.pathname !== "/world",
  })

  const demo = !user || location.pathname === "/world"
  const concepts: WorldConcept[] = demo
    ? WORLD_GRAPH_SNAPSHOT
    : (mapQuery.data?.concepts ?? WORLD_GRAPH_SNAPSHOT)

  const [progress, setProgressState] = useState(() => getSceneAnchorProgress(stationForPath(location.pathname)))
  const [selectedId, selectConcept] = useState<string | null>(() =>
    location.pathname.startsWith("/practice")
      ? new URLSearchParams(location.search).get("concept_id")
      : null,
  )
  const [worldMode, setWorldMode] = useState<WorldMode>("overview")
  const [routeTransition, setRouteTransition] = useState<WorldRouteTransition | null>(null)
  const routeTransitionRef = useRef<WorldRouteTransition | null>(null)
  const routeTransitionId = useRef(0)
  const [sceneReady, setSceneReady] = useState(false)
  const [finalSectionActive, setFinalSectionActive] = useState(false)
  const [webgl, setWebGLState] = useState<WebGLInfo>({
    status: "probing",
    version: "pending",
    renderer: "pending",
    contextLost: 0,
    reason: "",
  })

  const initialPath = useRef(true)
  const previousPath = useRef(location.pathname)
  const returnProgress = useRef(0)
  const latestProgress = useRef(progress)

  const setProgress = useCallback((value: number) => {
    const next = Math.max(0, Math.min(1, value))
    setProgressState((current) => (Math.abs(current - next) < 0.004 ? current : next))
  }, [])

  const setWebGL = useCallback(
    (patch: Partial<WebGLInfo>) => setWebGLState((current) => ({ ...current, ...patch })),
    [],
  )

  const requestRouteTransition = useCallback((path: string) => {
    if (routeTransitionRef.current || path === window.location.pathname) return
    const destination = compositionForPath(path)
    if (destination === "landing" || destination === "auth") return
    const transition: WorldRouteTransition = {
      id: ++routeTransitionId.current,
      path,
      destination: destination as Exclude<WorldComposition, "landing" | "auth">,
    }
    routeTransitionRef.current = transition
    setRouteTransition(transition)
  }, [])

  const completeRouteTransition = useCallback((id: number) => {
    const transition = routeTransitionRef.current
    if (!transition || transition.id !== id) return
    routeTransitionRef.current = null
    setRouteTransition(null)
    navigate(transition.path)
  }, [navigate])

  useEffect(() => {
    latestProgress.current = progress
  }, [progress])

  useEffect(() => {
    if (initialPath.current) {
      initialPath.current = false
      previousPath.current = location.pathname
      return
    }
    if (routeTransitionRef.current) {
      routeTransitionRef.current = null
      setRouteTransition(null)
    }
    if (
      previousPath.current === "/" ||
      previousPath.current === "/explore" ||
      previousPath.current === "/world"
    ) {
      returnProgress.current = latestProgress.current
    }
    const station = stationForPath(location.pathname)
    const isWorldRoute =
      location.pathname === "/" ||
      location.pathname === "/explore" ||
      location.pathname === "/world"

    setWorldMode("overview")
    setFinalSectionActive(false)
    setProgressState(isWorldRoute ? returnProgress.current : getSceneAnchorProgress(station))

    if (location.pathname.startsWith("/practice")) {
      const conceptId = new URLSearchParams(location.search).get("concept_id")
      if (conceptId) selectConcept(conceptId)
    } else {
      selectConcept(null)
    }
    previousPath.current = location.pathname
  }, [location.pathname, location.search])

  useEffect(() => {
    if (import.meta.env.DEV) console.info(`[PRIMER] Motion mode: ${mode}`)
  }, [mode])

  const selectedConcept = useMemo(
    () => concepts.find((concept) => concept.concept_id === selectedId) ?? null,
    [concepts, selectedId],
  )

  const value = useMemo<WorldSceneValue>(
    () => ({
      concepts,
      demo,
      reducedMotion: reduced,
      motionMode: mode,
      progress,
      section: getSceneIndexAtProgress(progress),
      composition,
      worldMode,
      setWorldMode,
      routeTransition,
      requestRouteTransition,
      completeRouteTransition,
      sceneReady,
      setSceneReady,
      finalSectionActive,
      setFinalSectionActive,
      selectedId,
      selectedConcept,
      webgl,
      setProgress,
      selectConcept,
      setWebGL,
    }),
    [
      concepts,
      demo,
      reduced,
      mode,
      progress,
      composition,
      worldMode,
      routeTransition,
      requestRouteTransition,
      completeRouteTransition,
      sceneReady,
      finalSectionActive,
      selectedId,
      selectedConcept,
      webgl,
      setProgress,
      setWebGL,
    ],
  )

  return <WorldSceneContext.Provider value={value}>{children}</WorldSceneContext.Provider>
}

function compositionForPath(path: string): WorldComposition {
  path = path.split(/[?#]/, 1)[0]
  if (path === "/login" || path === "/register") return "auth"
  if (path === "/practice") return "practice"
  if (path === "/progress") return "journal"
  if (path === "/review") return "review"
  if (path === "/tutor") return "tutor"
  if (path === "/explore" || path === "/world") return "explore"
  return "landing"
}

export function useWorldScene() {
  const value = useContext(WorldSceneContext)
  if (!value) throw new Error("useWorldScene must be used inside WorldSceneProvider")
  return value
}

/** Optional during route-shell hot replacement; feature scenes keep the strict hook above. */
export function useOptionalWorldScene() {
  return useContext(WorldSceneContext)
}

function stationForPath(path: string): number {
  if (path === "/" || path === "/world" || path === "/explore" || path === "/login" || path === "/register") return 0
  if (path.startsWith("/practice")) return 1
  if (path === "/progress") return 3
  if (path === "/review") return 4
  if (path === "/tutor") return 5
  return 0
}

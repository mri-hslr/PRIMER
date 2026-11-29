import { Component, useCallback, useEffect, useRef, useState, type ReactNode } from "react"
import { Canvas } from "@react-three/fiber"
import { useWorldScene } from "@/world/WorldSceneContext"
import { WorldSceneContent } from "@/world/PlanetScene"
import { getSceneIndexAtProgress, NARRATIVE_SCENE_COUNT } from "@/world/motion/narrativeConfig"

declare global {
  interface Window {
    __world?: {
      motion: string
      webgl: string
      section: number
      progress: number
      routeTransition: string | null
      cameraPos?: readonly [number, number, number]
      instanceCount?: number
      conceptCount?: number
    }
    __primerWebGLProbe?: { version: string; renderer: string; reason: string }
  }
}

class CanvasBoundary extends Component<{ children: ReactNode; onError: (error: Error) => void }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(error: Error) {
    this.props.onError(error)
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

class SceneErrorBoundary extends Component<{ children: ReactNode; onError: (error: Error) => void }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(error: Error) {
    this.props.onError(error)
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

function CanvasFallback() {
  const { webgl, setWebGL } = useWorldScene()
  useEffect(() => {
    const probe = window.__primerWebGLProbe
    if (probe?.version === "unavailable") {
      setWebGL({ status: "failed", reason: probe.reason || "WebGL context creation failed" })
    } else {
      setWebGL({
        status: "failed",
        reason: `3D scene unavailable (${probe?.version ?? "unknown WebGL"}).`,
      })
    }
  }, [setWebGL])
  return webgl.status === "failed" ? (
    <div className="world-canvas-failure" role="status">
      {webgl.reason}
    </div>
  ) : null
}

export function WorldCanvas() {
  const {
    concepts,
    demo,
    reducedMotion,
    progress,
    selectedId,
    selectConcept,
    setWebGL,
    setSceneReady,
    webgl,
    motionMode,
    composition,
    worldMode,
    finalSectionActive,
    routeTransition,
    completeRouteTransition,
  } = useWorldScene()

  const [mobile, setMobile] = useState(() => typeof window !== "undefined" && window.innerWidth <= 700)
  const [visible, setVisible] = useState(
    () => typeof document === "undefined" || document.visibilityState === "visible",
  )
  const [fps, setFps] = useState(0)
  const [hoveredId, setHoveredId] = useState<string | null>(null)
  const [finePointer, setFinePointer] = useState(
    () => typeof window !== "undefined" && window.matchMedia("(hover:hover) and (pointer:fine)").matches,
  )

  const cursorRef = useRef<HTMLSpanElement | null>(null)
  const labelRef = useRef<HTMLSpanElement | null>(null)
  const fogWashRef = useRef<HTMLDivElement | null>(null)
  const cameraPositionRef = useRef<[number, number, number]>([0, 0.14, 7.8])
  const instanceCountRef = useRef(0)
  const contextLostCount = useRef(webgl.contextLost)
  const rendererReady = useRef(false)
  const contextListenersCleanup = useRef<(() => void) | null>(null)

  useEffect(() => () => {
    contextListenersCleanup.current?.()
    contextListenersCleanup.current = null
  }, [])

  const [debug] = useState(() => {
    if (typeof window === "undefined") return false
    return new URLSearchParams(window.location.search).get("debug") === "1" ||
      window.sessionStorage.getItem("primer.worldDebug") === "1"
  })
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("debug") === "1") {
      window.sessionStorage.setItem("primer.worldDebug", "1")
    }
  }, [])
  const section = getSceneIndexAtProgress(progress)
  const lit = concepts.filter(
    (concept) => concept.status === "learning" || concept.status === "estimated_strong",
  ).length
  const illumination = demo ? 0.28 : Math.min(1, 0.25 + (0.75 * lit) / Math.max(1, concepts.length))

  useEffect(() => {
    const resize = () => setMobile(window.innerWidth <= 700)
    window.addEventListener("resize", resize)
    return () => window.removeEventListener("resize", resize)
  }, [])

  // Direct DOM transform for custom cursor & hover label — avoids 60-120Hz React re-renders
  useEffect(() => {
    const media = window.matchMedia("(hover:hover) and (pointer:fine)")
    const update = () => setFinePointer(media.matches)
    const move = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return
      if (cursorRef.current) {
        cursorRef.current.style.opacity = "1"
        cursorRef.current.style.transform = `translate3d(${event.clientX}px, ${event.clientY}px, 0) translate(-50%, -50%)`
      }
      if (labelRef.current) {
        labelRef.current.style.transform = `translate3d(${event.clientX + 24}px, ${event.clientY - 30}px, 0)`
      }
    }
    window.addEventListener("pointermove", move, { passive: true })
    media.addEventListener("change", update)
    return () => {
      window.removeEventListener("pointermove", move)
      media.removeEventListener("change", update)
    }
  }, [])

  useEffect(() => {
    contextLostCount.current = webgl.contextLost
  }, [webgl.contextLost])

  useEffect(() => {
    const update = () => setVisible(document.visibilityState === "visible")
    document.addEventListener("visibilitychange", update)
    return () => document.removeEventListener("visibilitychange", update)
  }, [])

  useEffect(() => {
    const canvas = document.createElement("canvas")
    let context: WebGL2RenderingContext | WebGLRenderingContext | null = null
    let version = "unavailable"
    let renderer = "unavailable"
    let reason = "Browser did not provide WebGL or WebGL2."
    try {
      context = canvas.getContext("webgl2", { antialias: false }) as WebGL2RenderingContext | null
      if (context) version = "WebGL2"
      else {
        context = canvas.getContext("webgl", { antialias: false }) as WebGLRenderingContext | null
        if (context) version = "WebGL1"
      }
      if (context) {
        const extension = context.getExtension("WEBGL_debug_renderer_info")
        renderer = extension
          ? context.getParameter(extension.UNMASKED_RENDERER_WEBGL)
          : context.getParameter(context.RENDERER)
        reason = ""
        context.getExtension("WEBGL_lose_context")?.loseContext()
      }
    } catch (error) {
      reason = error instanceof Error ? error.message : String(error)
    }
    window.__primerWebGLProbe = { version, renderer: String(renderer), reason }
    if (!rendererReady.current) {
      setWebGL({ status: context ? "probing" : "failed", version, renderer: String(renderer), reason })
    }
    return () => {
      window.__primerWebGLProbe = undefined
    }
  }, [setWebGL])

  const handleCreated = useCallback(
    ({ gl }: { gl: import("three").WebGLRenderer }) => {
      const context = gl.getContext()
      const extension = context.getExtension("WEBGL_debug_renderer_info")
      const renderer = extension
        ? context.getParameter(extension.UNMASKED_RENDERER_WEBGL)
        : context.getParameter(context.RENDERER)
      const version = context instanceof WebGL2RenderingContext ? "WebGL2" : "WebGL1"
      rendererReady.current = true
      setWebGL({ status: "ready", version, renderer: String(renderer), reason: "" })
      contextListenersCleanup.current?.()
      const onContextLost = (event: Event) => {
        event.preventDefault()
        contextLostCount.current += 1
        setWebGL({ status: "lost", contextLost: contextLostCount.current, reason: "WebGL context was lost." })
      }
      const onContextRestored = () => setWebGL({ status: "ready", reason: "" })
      gl.domElement.addEventListener("webglcontextlost", onContextLost)
      gl.domElement.addEventListener("webglcontextrestored", onContextRestored)
      contextListenersCleanup.current = () => {
        gl.domElement.removeEventListener("webglcontextlost", onContextLost)
        gl.domElement.removeEventListener("webglcontextrestored", onContextRestored)
      }
    },
    [setWebGL],
  )

  const captureError = useCallback(
    (error: Error) => {
      const reason = error.message || "Unknown Canvas initialization error"
      setWebGL({ status: "failed", reason })
      console.error("[PRIMER] Canvas error", error)
    },
    [setWebGL],
  )

  const handleSelect = useCallback(
    (id: string) => {
      if (composition === "landing" || composition === "explore") {
        window.dispatchEvent(new CustomEvent("primer:world-enter"))
        selectConcept(id)
      }
    },
    [composition, selectConcept],
  )

  const handleEnterExplore = useCallback(() => {
    if (composition === "landing" || composition === "explore") {
      window.dispatchEvent(new CustomEvent("primer:world-enter"))
    }
  }, [composition])

  const handleSceneReady = useCallback(() => setSceneReady(true), [setSceneReady])
  const handleCameraTelemetry = useCallback((position: readonly [number, number, number]) => {
    const cameraPosition = cameraPositionRef.current
    cameraPosition[0] = position[0]
    cameraPosition[1] = position[1]
    cameraPosition[2] = position[2]
    if (debug && window.__world) window.__world.cameraPos = cameraPosition
  }, [debug])
  const handleInstanceCount = useCallback((count: number) => {
    instanceCountRef.current = count
    if (debug && window.__world) window.__world.instanceCount = count
  }, [debug])
  const handleFogDensity = useCallback((density: number) => {
    if (fogWashRef.current) {
      // Narrative fog is already an opacity target. Clamp it once so the
      // authored atmosphere remains visible without bleaching the scene.
      const cap = reducedMotion ? 0.2 : 0.38
      fogWashRef.current.style.opacity = String(Math.min(cap, Math.max(0, density)))
    }
  }, [reducedMotion])

  useEffect(() => {
    if (!debug) {
      window.__world = undefined
      return
    }
    window.__world = {
      motion: motionMode,
      webgl: webgl.version,
      section,
      progress,
      routeTransition: routeTransition?.destination ?? null,
      cameraPos: cameraPositionRef.current,
      instanceCount: instanceCountRef.current,
      conceptCount: concepts.length,
    }
  }, [concepts.length, debug, motionMode, progress, routeTransition, section, webgl.version])

  const isFinal = Boolean(finalSectionActive || (composition === "landing" && progress > 0.92))

  return (
    <>
      <div
        className={`world-canvas-fixed scene-${composition}${isFinal ? " scene-final" : ""}${worldMode !== "overview" ? " scene-immersive" : ""}`}
        aria-hidden="true"
      >
        <CanvasBoundary onError={captureError}>
          <Canvas
            className="primer-canvas"
            dpr={mobile ? 1 : [1, 1.5]}
            frameloop={visible ? "demand" : "never"}
            camera={{ position: [0, 0.1, 7.6], fov: 45, near: 0.1, far: 100 }}
            gl={{ antialias: true, alpha: true, premultipliedAlpha: false, powerPreference: "high-performance" }}
            onCreated={handleCreated}
            fallback={<CanvasFallback />}
          >
            <SceneErrorBoundary onError={captureError}>
              <WorldSceneContent
                concepts={concepts}
                selectedId={selectedId}
                progress={progress}
                composition={composition}
                worldMode={worldMode}
                routeTransition={routeTransition}
                demo={demo}
                illumination={illumination}
                reducedMotion={reducedMotion}
                finalSectionActive={finalSectionActive}
                onSelect={handleSelect}
                onEnterExplore={handleEnterExplore}
                onSceneReady={handleSceneReady}
                onRouteTransitionComplete={completeRouteTransition}
                onFogDensity={handleFogDensity}
                onInstanceCount={handleInstanceCount}
                onCameraTelemetry={debug ? handleCameraTelemetry : undefined}
                onHover={setHoveredId}
                onFps={debug ? setFps : undefined}
              />
            </SceneErrorBoundary>
          </Canvas>
        </CanvasBoundary>
      </div>
      <div ref={fogWashRef} className="world-fog-wash" aria-hidden="true" />
      {finePointer && (
        <span
          ref={cursorRef}
          className={`world-custom-cursor${hoveredId ? " is-hovered" : ""}`}
          aria-hidden="true"
          style={{ opacity: 0 }}
        />
      )}
      {finePointer && (
        <span
          ref={labelRef}
          className="world-hover-label"
          aria-hidden="true"
          style={{ opacity: hoveredId ? 1 : 0 }}
        >
          {hoveredId ? concepts.find((concept) => concept.concept_id === hoveredId)?.name : ""}
        </span>
      )}
      {debug && (
        <aside className="world-debug-hud" aria-label="World diagnostics">
          <div>FPS {fps}</div>
          <div>Motion {motionMode}</div>
          <div>
            WebGL {webgl.version} · {webgl.renderer}
          </div>
          <div>
            Scroll {progress.toFixed(3)} · Station {section + 1}/{NARRATIVE_SCENE_COUNT}
          </div>
          <div>Context losses {webgl.contextLost}</div>
          {webgl.reason && <div>Reason {webgl.reason}</div>}
        </aside>
      )}
    </>
  )
}

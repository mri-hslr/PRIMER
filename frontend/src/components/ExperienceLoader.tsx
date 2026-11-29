import { useEffect, useState } from "react"
import { useWorldScene } from "@/world/WorldSceneContext"

const LOADER_TIMEOUT_MS = 6500
type LoaderReadiness = "loading" | "ready" | "failed-with-fallback" | "timed-out-with-fallback"

export function ExperienceLoader() {
  const { webgl, sceneReady, reducedMotion, composition } = useWorldScene()
  const authRoute = composition === "auth"
  const [layoutReady, setLayoutReady] = useState(false)
  const [fontsReady, setFontsReady] = useState(false)
  const [imageReady, setImageReady] = useState(false)
  const [timedOut, setTimedOut] = useState(false)
  const [dismissed, setDismissed] = useState(false)

  useEffect(() => {
    let active = true
    const finish = (setter: (value: boolean) => void) => () => {
      if (active) setter(true)
    }

    const frame = window.requestAnimationFrame(finish(setLayoutReady))
    const timeout = window.setTimeout(finish(setTimedOut), LOADER_TIMEOUT_MS)

    const source = window.matchMedia("(max-width: 700px)").matches
      ? "/assets/space/primer-nebula.webp"
      : "/assets/space/primer-milky-way.webp"

    const image = authRoute ? null : new Image()
    if (image) {
      image.onload = finish(setImageReady)
      image.onerror = finish(setImageReady)
      image.src = source
    }

    Promise.allSettled([
      document.fonts.load('600 48px "Bricolage Grotesque Variable"'),
      document.fonts.load('400 16px "Inter Variable"'),
      document.fonts.ready,
    ]).then(finish(setFontsReady))

    return () => {
      active = false
      window.cancelAnimationFrame(frame)
      window.clearTimeout(timeout)
      if (image) {
        image.onload = null
        image.onerror = null
      }
    }
  }, [authRoute])

  const webglFailed = webgl.status === "failed" || webgl.status === "lost"
  const rendererSettled = authRoute || webgl.status === "ready" || webglFailed
  const sceneSettled = authRoute || sceneReady || webglFailed

  const rawProgress = authRoute
    ? (layoutReady ? 0.4 : 0) + (fontsReady ? 0.6 : 0)
    : (layoutReady ? 0.12 : 0) +
      (fontsReady ? 0.23 : 0) +
      (imageReady ? 0.25 : 0) +
      (rendererSettled ? 0.2 : 0) +
      (sceneSettled ? 0.2 : 0)

  // Readiness signals only move from pending to settled, so progress stays monotonic.
  const readinessState: LoaderReadiness = authRoute
    ? layoutReady && fontsReady
      ? "ready"
      : timedOut
        ? "timed-out-with-fallback"
        : "loading"
    : webglFailed
      ? "failed-with-fallback"
      : layoutReady && fontsReady && imageReady && webgl.status === "ready" && sceneReady
        ? "ready"
        : timedOut
          ? "timed-out-with-fallback"
          : "loading"
  const progress = readinessState === "ready" ? 1 : Math.min(0.94, Math.max(0, rawProgress))
  const complete = readinessState !== "loading"

  useEffect(() => {
    if (!complete) return
    const timer = window.setTimeout(() => setDismissed(true), reducedMotion ? 80 : 380)
    return () => window.clearTimeout(timer)
  }, [complete, reducedMotion])

  if (dismissed) return null

  const message = readinessState === "failed-with-fallback"
    ? "WebGL unavailable · opening 2D fallback"
    : readinessState === "timed-out-with-fallback"
      ? "Continuing while the world finishes loading"
      : authRoute
      ? !layoutReady
      ? "Preparing sign in"
      : "Preparing typography"
    : webgl.status === "failed"
      ? "Opening 2D fallback"
      : !fontsReady
        ? "Preparing typography"
        : !imageReady
          ? "Loading cosmic backdrop"
          : !rendererSettled
            ? "Initializing WebGL"
            : !sceneSettled
              ? "Mapping learning concepts"
              : "Ready"

  const percent = Math.round(progress * 100)

  return (
    <div
      className={`experience-loader${complete ? " is-complete" : ""}${reducedMotion ? " is-reduced-motion" : ""}`}
      data-readiness={readinessState}
      role="status"
      aria-live="polite"
      aria-label={`${message}, ${percent} percent`}
    >
      <div className="experience-loader-backdrop" aria-hidden="true" />
      <div className="experience-loader-inner">
        <div className="experience-loader-header">
          <span className="experience-loader-brand">
            primer<i aria-hidden="true" />
          </span>
          <span className="experience-loader-percent">{percent}%</span>
        </div>
        <div
          className="experience-loader-track"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}
        >
          <span style={{ transform: `scaleX(${progress})` }} />
        </div>
        <p className="experience-loader-message">{message}</p>
      </div>
    </div>
  )
}

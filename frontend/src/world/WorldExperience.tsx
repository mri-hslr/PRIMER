import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { motion } from "motion/react"
import { ArrowRight, ChevronRight, X } from "lucide-react"
import { Link, useNavigate } from "react-router"
import Lenis from "lenis"
import { gsap } from "gsap"
import { ScrollTrigger } from "gsap/ScrollTrigger"
import type { WorldConcept } from "./types"
import { WORLD_BIOME_BY_CONCEPT, WORLD_BIOMES, WORLD_GRAPH_SNAPSHOT } from "./graph"
import { PrimaryButton } from "@/components/primitives"
import { FinalHorizon } from "@/world/final/FinalHorizon"
import { useWorldScene } from "@/world/WorldSceneContext"
import { MOTION } from "@/motion/tokens"
import {
  getSceneAnchorProgress,
  getSceneIndexAtProgress,
  NARRATIVE_SCENES,
  NARRATIVE_SCENE_COUNT,
} from "@/world/motion/narrativeConfig"

gsap.registerPlugin(ScrollTrigger)

function descriptionLine(text: string | null | undefined) {
  return (
    text?.split(/(?<=[.!?])\s+/)[0]?.split(/\s+/).slice(0, 14).join(" ") ??
    "A connected idea in your learning world."
  )
}

function stationName(index: number) {
  return NARRATIVE_SCENES[index]?.label ?? NARRATIVE_SCENES[0].label
}

export function WorldExperience({ concepts, demo = false }: { concepts: WorldConcept[]; demo?: boolean }) {
  const navigate = useNavigate()
  const {
    progress,
    setProgress,
    selectedId,
    selectedConcept,
    selectConcept,
    reducedMotion,
    sceneReady,
    routeTransition,
    finalSectionActive,
    worldMode,
    setWorldMode,
    setFinalSectionActive,
  } = useWorldScene()

  const rootRef = useRef<HTMLDivElement | null>(null)
  const lenisRef = useRef<Lenis | null>(null)
  const initialScrollProgress = useRef(progress)
  const currentProgress = useRef(progress)
  const [isInteracting, setIsInteracting] = useState(false)
  const selectedRef = useRef(selectedId)
  const irisRef = useRef<HTMLDivElement | null>(null)
  const finalSectionRef = useRef<HTMLElement | null>(null)
  const previousStation = useRef(getSceneIndexAtProgress(progress))
  const worldModeRef = useRef(worldMode)
  const savedScrollY = useRef(0)
  const historyEntry = useRef(false)
  const modeTimer = useRef<number | null>(null)
  const previousBodyOverflow = useRef<string | null>(null)
  const exitExploreRef = useRef<HTMLButtonElement | null>(null)
  const returnFocusRef = useRef<HTMLElement | null>(null)
  const station = getSceneIndexAtProgress(progress)

  useEffect(() => {
    currentProgress.current = progress
    selectedRef.current = selectedId
    worldModeRef.current = worldMode
  }, [progress, selectedId, worldMode])

  const selected = selectedConcept ?? concepts.find((concept) => concept.concept_id === selectedId) ?? null
  const litCount = useMemo(
    () => concepts.filter((concept) => concept.status === "learning" || concept.status === "estimated_strong").length,
    [concepts],
  )
  const available =
    concepts.find((concept) => concept.status === "available" && concept.available) ??
    concepts.find((concept) => concept.available) ??
    null
  const revisits = concepts.filter((concept) => concept.status === "needs_reinforcement").slice(0, 3)
  const biome = selected ? WORLD_BIOMES.find((item) => item.id === WORLD_BIOME_BY_CONCEPT[selected.concept_id]) : undefined

  useEffect(() => {
    window.dispatchEvent(
      new CustomEvent("primer:world-interaction", { detail: { active: isInteracting || worldMode !== "overview" } }),
    )
  }, [isInteracting, worldMode])

  useEffect(() => {
    window.dispatchEvent(new CustomEvent("primer:world-final", { detail: { active: finalSectionActive } }))
  }, [finalSectionActive])

  useEffect(() => {
    window.dispatchEvent(new CustomEvent("primer:world-immersive", { detail: { active: worldMode !== "overview" } }))
  }, [worldMode])

  const enterExplore = useCallback(() => {
    if (worldModeRef.current !== "overview") return
    returnFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    savedScrollY.current = window.scrollY
    lenisRef.current?.stop()
    worldModeRef.current = "entering"
    setWorldMode("entering")
    historyEntry.current = true
    window.history.pushState(
      { primerImmersive: true },
      "",
      `${window.location.pathname}${window.location.search}#immersive`,
    )
    if (modeTimer.current !== null) window.clearTimeout(modeTimer.current)
    modeTimer.current = window.setTimeout(() => {
      worldModeRef.current = "immersive"
      setWorldMode("immersive")
      exitExploreRef.current?.focus()
    }, reducedMotion ? 0 : 80)
  }, [reducedMotion, setWorldMode])

  const exitExplore = useCallback(
    (fromHistory = false) => {
      if (worldModeRef.current === "overview" || worldModeRef.current === "exiting") return
      worldModeRef.current = "exiting"
      setWorldMode("exiting")
      selectConcept(null)
      if (historyEntry.current && !fromHistory) {
        historyEntry.current = false
        window.history.back()
      }
      if (modeTimer.current !== null) window.clearTimeout(modeTimer.current)
      modeTimer.current = window.setTimeout(() => {
        worldModeRef.current = "overview"
        if (previousBodyOverflow.current !== null) {
          document.body.style.overflow = previousBodyOverflow.current
          previousBodyOverflow.current = null
        }
        setWorldMode("overview")
        window.scrollTo({ top: savedScrollY.current, behavior: "auto" })
        lenisRef.current?.start()
        lenisRef.current?.scrollTo(savedScrollY.current, { immediate: true })
        const returnTarget = returnFocusRef.current?.isConnected
          ? returnFocusRef.current
          : document.querySelector<HTMLElement>('.world-nav-link[aria-label="Explore"]')
        returnTarget?.focus()
        returnFocusRef.current = null
        historyEntry.current = false
      }, reducedMotion ? 0 : 520)
    },
    [reducedMotion, selectConcept, setWorldMode],
  )

  useEffect(() => {
    const onPopState = () => {
      if (worldModeRef.current !== "overview") exitExplore(true)
    }
    const onEnter = () => enterExplore()
    window.addEventListener("popstate", onPopState)
    window.addEventListener("primer:world-enter", onEnter)
    return () => {
      window.removeEventListener("popstate", onPopState)
      window.removeEventListener("primer:world-enter", onEnter)
    }
  }, [enterExplore, exitExplore])

  useEffect(() => {
    if (worldMode !== "overview") {
      if (previousBodyOverflow.current === null) previousBodyOverflow.current = document.body.style.overflow
      document.body.style.overflow = "hidden"
    } else if (previousBodyOverflow.current !== null) {
      document.body.style.overflow = previousBodyOverflow.current
      previousBodyOverflow.current = null
    }
  }, [worldMode])

  useEffect(() => {
    return () => {
      if (modeTimer.current !== null) window.clearTimeout(modeTimer.current)
      if (previousBodyOverflow.current !== null) document.body.style.overflow = previousBodyOverflow.current
      setFinalSectionActive(false)
      window.dispatchEvent(new CustomEvent("primer:world-interaction", { detail: { active: false } }))
      window.dispatchEvent(new CustomEvent("primer:world-immersive", { detail: { active: false } }))
      window.dispatchEvent(new CustomEvent("primer:world-final", { detail: { active: false } }))
    }
  }, [setFinalSectionActive])

  // Coordinate globe fade-out when the final PRIMER heading enters view
  useEffect(() => {
    const section = finalSectionRef.current
    if (!section) return
    const trigger = ScrollTrigger.create({
      trigger: section,
      start: "top 82%",
      end: "bottom bottom",
      onEnter: () => setFinalSectionActive(true),
      onLeaveBack: () => setFinalSectionActive(false),
    })
    return () => {
      trigger.kill()
      setFinalSectionActive(false)
    }
  }, [setFinalSectionActive])

  useEffect(() => {
    if (previousStation.current === station) return
    previousStation.current = station
    const node = irisRef.current
    if (!node) return
    const context = gsap.context(
      () =>
        gsap.fromTo(
          node,
          { clipPath: "circle(0px at 50% 50%)", opacity: reducedMotion ? 0.08 : 0.16 },
          { clipPath: "circle(150vmax at 50% 50%)", opacity: 0, duration: reducedMotion ? 0.2 : 0.45, ease: "power2.inOut" },
        ),
      node,
    )
    return () => context.revert()
  }, [reducedMotion, station])

  const goToStation = useCallback(
    (index: number, duration = MOTION.world.stationFlight) => {
      const target = getSceneAnchorProgress(index)
      const maxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight)
      const lenis = lenisRef.current
      if (lenis && maxScroll > 0) {
        lenis.scrollTo(maxScroll * target, {
          duration: reducedMotion
            ? MOTION.world.reducedStationFlight
            : Math.max(MOTION.world.reducedStationFlight, duration),
          easing: easeInOutCubic,
        })
      } else {
        setProgress(target)
      }
    },
    [reducedMotion, setProgress],
  )

  useEffect(() => {
    window.__introState = "done"
  }, [])

  // Single coordinated Lenis + gsap.ticker + ScrollTrigger scroll owner
  useEffect(() => {
    const root = rootRef.current
    if (!root) return
    const spacer = root.querySelector<HTMLElement>(".world-scroll-spacer")
    if (!spacer) return

    const lenis = new Lenis({
      autoRaf: false,
      lerp: 0.075,
      wheelMultiplier: 0.76,
      syncTouch: true,
      smoothWheel: true,
    })
    lenisRef.current = lenis

    const maxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight)
    if (initialScrollProgress.current > 0) {
      lenis.scrollTo(maxScroll * initialScrollProgress.current, { immediate: true })
    }

    const tick = (time: number) => lenis.raf(time * 1000)
    const update = (instance: Lenis) => {
      setProgress(reducedMotion ? getSceneAnchorProgress(getSceneIndexAtProgress(instance.progress)) : instance.progress)
      setIsInteracting(Boolean(instance.isScrolling))
      ScrollTrigger.update()
    }

    lenis.on("scroll", update)
    gsap.ticker.add(tick)
    gsap.ticker.lagSmoothing(0)

    const trigger = ScrollTrigger.create({
      trigger: spacer,
      start: "top top",
      end: "bottom bottom",
      snap: {
        snapTo: (value) => NARRATIVE_SCENES.reduce((closest, scene) =>
          Math.abs(scene.anchorProgress - value) < Math.abs(closest - value)
            ? scene.anchorProgress
            : closest,
        NARRATIVE_SCENES[0].anchorProgress),
        delay: MOTION.world.snapDelay,
        duration: MOTION.world.snapDuration,
        ease: "power2.inOut",
      },
    })

    const onStation = (event: Event) => goToStation((event as CustomEvent<{ index: number }>).detail?.index ?? 0)
    const onStep = (event: Event) =>
      goToStation(getSceneIndexAtProgress(currentProgress.current) + ((event as CustomEvent<{ delta: number }>).detail?.delta ?? 0))
    const onEscape = () => {
      if (selectedRef.current) selectConcept(null)
      else if (worldModeRef.current !== "overview") exitExplore()
    }

    window.addEventListener("primer:world-station", onStation)
    window.addEventListener("primer:world-step", onStep)
    window.addEventListener("primer:world-escape", onEscape)
    ScrollTrigger.refresh()

    return () => {
      trigger.kill()
      lenis.off("scroll", update)
      lenis.destroy()
      lenisRef.current = null
      gsap.ticker.remove(tick)
      gsap.ticker.lagSmoothing(500, 33)
      window.removeEventListener("primer:world-station", onStation)
      window.removeEventListener("primer:world-step", onStep)
      window.removeEventListener("primer:world-escape", onEscape)
    }
  }, [exitExplore, goToStation, reducedMotion, selectConcept, setProgress])

  useEffect(() => {
    const lenis = lenisRef.current
    if (!lenis) return
    if (routeTransition || worldMode !== "overview") lenis.stop()
    else lenis.start()
  }, [routeTransition, worldMode])

  useEffect(() => {
    let active = true
    const refresh = () => {
      if (active) ScrollTrigger.refresh()
    }
    if (sceneReady) refresh()
    document.fonts.ready.then(refresh)
    return () => {
      active = false
    }
  }, [sceneReady])

  const choose = (concept: WorldConcept) => {
    enterExplore()
    returnFocusRef.current = rootRef.current?.querySelector<HTMLElement>(".world-nav-link[aria-label='Explore']") ?? null
    selectConcept(concept.concept_id)
  }

  return (
    <main
      className={`descent-world${isInteracting ? " is-scrolling" : ""}${finalSectionActive ? " is-final" : ""}${worldMode !== "overview" ? " is-immersive" : ""}${routeTransition ? " is-route-transitioning" : ""}`}
      ref={rootRef}
      aria-label={worldMode === "overview" ? "PRIMER learning world overview" : "Immersive Explore mode"}
    >
      <div className="world-scroll-spacer" aria-hidden="true" />
      <div className="world-station-copy" aria-live="polite">
        <section className="descent-station station-dark" data-station="0" aria-label="Dark">
          <div className="station-copy station-intro-copy">
            <h1>PRIMER</h1>
          </div>
        </section>

        <section className="descent-station station-first-light" data-station="1" aria-labelledby="station-world-title">
          <div className="station-copy">
            <p className="station-overline">{demo ? "19 connected ideas" : `${litCount} of ${concepts.length} lit`}</p>
            <h1 id="station-world-title">Your world.</h1>
            <p>Every idea has a path.</p>
            {available && (
              <Link className="text-link station-route-link" to={`/practice?concept_id=${encodeURIComponent(available.concept_id)}`}>
                Continue your journey <ArrowRight size={15} />
              </Link>
            )}
            {demo && (
              <Link className="text-link station-register" to="/register">
                Start learning <ArrowRight size={15} />
              </Link>
            )}
          </div>
        </section>

        <section className="descent-station station-sunrise" data-station="2" aria-labelledby="station-sunrise-title">
          <div className="station-copy">
            <h1 id="station-sunrise-title">Your sunrise</h1>
            <p>Ideas take shape with every answer.</p>
            <Link className="text-link station-route-link" to="/progress">Open your journal <ArrowRight size={15} /></Link>
          </div>
        </section>

        <section className="descent-station station-return" data-station="3" aria-labelledby="station-return-title">
          <div className="station-copy">
            <h1 id="station-return-title">Return here.</h1>
            {revisits.length ? (
              <ul className="descent-revisit-list">
                {revisits.map((concept) => (
                  <li key={concept.concept_id}>
                    <span className="revisit-dot" />
                    {concept.name}
                    <button
                      type="button"
                      onClick={() => navigate(`/practice?concept_id=${encodeURIComponent(concept.concept_id)}`)}
                    >
                      Practice <ArrowRight size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <>
                <p>Nothing to revisit yet.</p>
              </>
            )}
            <Link className="text-link station-route-link" to="/review">Review learning <ArrowRight size={15} /></Link>
          </div>
        </section>

        <section className="descent-station station-ask" data-station="4" aria-labelledby="station-ask-title">
          <div className="station-copy">
            <h1 id="station-ask-title">Ask anything.</h1>
            <form
              className="station-ask-form"
              onSubmit={(event) => {
                event.preventDefault()
                const form = new FormData(event.currentTarget)
                const text = String(form.get("question") ?? "").trim()
                navigate(`/tutor${text ? `?q=${encodeURIComponent(text)}` : ""}`)
              }}
            >
              <label className="sr-only" htmlFor="station-question">
                Ask anything
              </label>
              <input id="station-question" name="question" placeholder="Ask anything…" />
              <PrimaryButton aria-label="Open tutor">
                <ArrowRight size={18} />
              </PrimaryButton>
            </form>
            <div className="station-route-actions">
              <Link className="text-link station-route-link" to="/tutor">Open tutor <ArrowRight size={15} /></Link>
              <PrimaryButton onClick={() => navigate("/practice")}>Practice</PrimaryButton>
            </div>
          </div>
        </section>

        <section ref={finalSectionRef} className="descent-station station-final" data-station="5" aria-label="PRIMER horizon">
          <FinalHorizon
            sectionRef={finalSectionRef}
            concepts={concepts}
            demo={demo}
            reducedMotion={reducedMotion}
            finalSectionActive={finalSectionActive}
          />
        </section>
      </div>

      <nav className="station-dots" aria-label="World stations">
        {Array.from({ length: NARRATIVE_SCENE_COUNT }, (_, index) => index).map((index) => (
          <button
            key={index}
            type="button"
            aria-label={`Station ${index + 1}: ${stationName(index)}`}
            aria-current={getSceneIndexAtProgress(progress) === index ? "step" : undefined}
            onClick={() => goToStation(index)}
          />
        ))}
      </nav>

      {worldMode !== "overview" && (
        <button
          ref={exitExploreRef}
          className="planet-exit-explore"
          type="button"
          onClick={() => exitExplore()}
        >
          Exit Explore <span aria-hidden="true">×</span>
        </button>
      )}

      {worldMode !== "overview" && (
        <div className="planet-zoom-controls" aria-label="Planet zoom controls">
          <button
            type="button"
            aria-label="Zoom out"
            onClick={() => window.dispatchEvent(new CustomEvent("primer:world-zoom", { detail: { delta: 0.4 } }))}
          >
            −
          </button>
          <button
            type="button"
            aria-label="Zoom in"
            onClick={() => window.dispatchEvent(new CustomEvent("primer:world-zoom", { detail: { delta: -0.4 } }))}
          >
            +
          </button>
        </div>
      )}

      <button
        className="planet-reset-view"
        type="button"
        onClick={() => {
          if (selectedId) {
            selectConcept(null)
            window.dispatchEvent(new CustomEvent("primer:world-reset"))
          } else if (worldMode !== "overview") {
            window.dispatchEvent(new CustomEvent("primer:world-reset"))
          } else {
            window.dispatchEvent(new CustomEvent("primer:world-reset"))
          }
        }}
      >
        Reset view
      </button>

      {selected && (
        <motion.aside
          className="planet-field-note descent-concept-panel"
          key={selected.concept_id}
          initial={{ opacity: 0, x: 24 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: reducedMotion ? 0.18 : 0.32 }}
          aria-labelledby="planet-concept-title"
        >
          <button
            type="button"
            className="planet-close-note"
            onClick={() => selectConcept(null)}
            aria-label="Close concept panel"
          >
            <X size={18} />
          </button>
          <p className="planet-biome-name">{biome?.name ?? "Learning world"}</p>
          <h2 id="planet-concept-title">{selected.name}</h2>
          <p className={`planet-concept-state state-${selected.status ?? "available"}`}>
            {demo ? "A connected idea" : selected.status?.replaceAll("_", " ")}
          </p>
          {selected.description && <p className="planet-description">{descriptionLine(selected.description)}</p>}
          {selected.prerequisites.length > 0 && (
            <section className="planet-connections">
              <h3>Builds on</h3>
              <ul>
                {selected.prerequisites
                  .map((id) => concepts.find((item) => item.concept_id === id))
                  .filter((item): item is WorldConcept => Boolean(item))
                  .map((item) => (
                    <li key={item.concept_id}>
                      <button type="button" onClick={() => choose(item)}>
                        <span className="river-mark" />
                        {item.name}
                        <ChevronRight size={14} />
                      </button>
                    </li>
                  ))}
              </ul>
            </section>
          )}
          {demo ? (
            <Link className="planet-primary-action" to="/register">
              Start learning <ArrowRight size={16} />
            </Link>
          ) : (
            selected.available && (
              <button
                type="button"
                className="planet-primary-action"
                onClick={() => navigate(`/practice?concept_id=${encodeURIComponent(selected.concept_id)}`)}
              >
                Practice this <ArrowRight size={16} />
              </button>
            )
          )}
        </motion.aside>
      )}

      <div className="accessible-world-list" role="group" aria-label="World concept landmarks">
        {concepts.map((concept) => (
          <button
            key={concept.concept_id}
            type="button"
            aria-label={`${concept.name}, ${demo ? "concept" : concept.status?.replaceAll("_", " ") ?? "available"}`}
            onClick={() => choose(concept)}
          >
            {concept.name}
          </button>
        ))}
      </div>

      <div className="world-progress-readout" aria-live="polite">
        {demo ? `${concepts.length} connected ideas` : `${litCount} of ${concepts.length} lit`}
      </div>
      <div ref={irisRef} className="station-cut-iris" aria-hidden="true" />

    </main>
  )
}

function easeInOutCubic(value: number) {
  return value < 0.5 ? 4 * value * value * value : 1 - Math.pow(-2 * value + 2, 3) / 2
}

export function PublicWorldPage() {
  return <WorldExperience concepts={WORLD_GRAPH_SNAPSHOT} demo />
}

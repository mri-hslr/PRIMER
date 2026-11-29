import { useEffect, type MouseEvent, type RefObject } from "react"
import { ArrowRight } from "lucide-react"
import { Link } from "react-router"
import { gsap } from "gsap"
import { ScrollTrigger } from "gsap/ScrollTrigger"
import type { WorldConcept } from "@/world/types"
import { FinalPrimerHeading } from "@/components/FinalPrimerHeading"
import { MOTION } from "@/motion/tokens"
import { useWorldScene } from "@/world/WorldSceneContext"
import { CONCEPT_STATUS_CLASS, CONCEPT_STATUS_LABEL } from "./conceptStatus"

gsap.registerPlugin(ScrollTrigger)

interface FinalHorizonProps {
  sectionRef: RefObject<HTMLElement | null>
  concepts: WorldConcept[]
  demo: boolean
  reducedMotion: boolean
  finalSectionActive: boolean
}

export function FinalHorizon({ sectionRef, concepts, demo, reducedMotion, finalSectionActive }: FinalHorizonProps) {
  const { requestRouteTransition, worldMode } = useWorldScene()
  const recentAvailable = concepts
    .filter((concept) => concept.available && concept.status === "available" && concept.last_activity_at)
    .sort((left, right) => Date.parse(right.last_activity_at!) - Date.parse(left.last_activity_at!))[0]
  const hasRevisit = concepts.some((concept) => concept.status === "needs_reinforcement")
  const primaryHref = demo ? "/register" : recentAvailable
    ? `/practice?concept_id=${encodeURIComponent(recentAvailable.concept_id)}`
    : concepts.some((concept) => concept.available) ? "/explore" : "/practice"
  const primaryLabel = demo ? "Start learning" : recentAvailable ? "Continue learning" : "Open your planet"

  useEffect(() => {
    const section = sectionRef.current
    if (!section || reducedMotion) return
    const context = gsap.context(() => {
      gsap.fromTo(
        [".horizon-tagline", ".horizon-actions", ".horizon-footer"],
        { autoAlpha: 0, y: 16 },
        {
          autoAlpha: 1,
          y: 0,
          duration: MOTION.reveal,
          ease: MOTION.gsapEase,
          stagger: MOTION.revealStagger,
          scrollTrigger: { trigger: section, start: "top 78%", once: true },
        },
      )
    }, section)
    return () => context.revert()
  }, [reducedMotion, sectionRef])

  const transitionClick = (event: MouseEvent<HTMLAnchorElement>, path: string) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    if (["/login", "/register"].includes(path.split("?")[0])) return
    event.preventDefault()
    requestRouteTransition(path)
  }

  const openPlanet = (event: MouseEvent<HTMLAnchorElement>) => {
    transitionClick(event, primaryHref)
    if (!demo && !recentAvailable && primaryHref === "/explore" && window.location.pathname === "/explore") {
      window.dispatchEvent(new CustomEvent("primer:world-enter"))
    }
  }

  return (
    <>
      <div className="horizon-content">
        <FinalPrimerHeading sectionRef={sectionRef} reducedMotion={reducedMotion} />
        <p className="horizon-tagline">Explore what you know. Discover what you don't.</p>
        <div className="horizon-actions">
          <Link className="horizon-cta horizon-cta-primary" to={primaryHref} onClick={openPlanet}>
            {primaryLabel}<ArrowRight size={17} aria-hidden="true" />
          </Link>
          {demo ? (
            <Link className="horizon-cta horizon-cta-secondary" to="/login">Sign in</Link>
          ) : hasRevisit ? (
            <Link className="horizon-cta horizon-cta-secondary" to="/review" onClick={(event) => transitionClick(event, "/review")}>
              Review what to revisit
            </Link>
          ) : null}
        </div>
      </div>

      <footer className="horizon-footer" aria-label="PRIMER footer">
        <nav className="horizon-footer-nav" aria-label="Footer">
          <div className="horizon-footer-brand">WONDER</div>
          <div className="horizon-footer-links">
            {demo ? (
              <>
                <Link to="/world" aria-label="Explore the world">Explore the world</Link>
                <Link to="/login">Sign in</Link>
                <Link to="/register">Register</Link>
              </>
            ) : (
              <>
                <FooterLink to="/explore" onClick={transitionClick}>Explore</FooterLink>
                <FooterLink to="/practice" onClick={transitionClick}>Practice</FooterLink>
                <FooterLink to="/progress" onClick={transitionClick}>Journal</FooterLink>
                <FooterLink to="/review" onClick={transitionClick}>Review</FooterLink>
                <FooterLink to="/tutor" onClick={transitionClick}>Tutor</FooterLink>
              </>
            )}
          </div>
          <div className="horizon-constellation" aria-label="Learning concepts">
            <div className="horizon-dots">
              {concepts.map((concept) => {
                const status = concept.status ?? "not_explored"
                const label = demo ? `${concept.name}, connected idea` : `${concept.name}, ${CONCEPT_STATUS_LABEL[status]}`
                const className = `horizon-dot${demo ? " status-demo" : ` ${CONCEPT_STATUS_CLASS[status]}`}${!demo && status === "learning" && !reducedMotion ? " is-twinkling" : ""}`
                return !demo && status === "available" && concept.available ? (
                  <Link
                    key={concept.concept_id}
                    className={className}
                    to={`/practice?concept_id=${encodeURIComponent(concept.concept_id)}`}
                    title={label}
                    aria-label={label}
                    onClick={(event) => transitionClick(event, `/practice?concept_id=${encodeURIComponent(concept.concept_id)}`)}
                  />
                ) : (
                  <span key={concept.concept_id} className={className} title={label} aria-label={label} role="img" />
                )
              })}
            </div>
          </div>
        </nav>
      </footer>
      <span className="sr-only" aria-live="polite">{finalSectionActive ? "PRIMER horizon" : ""}</span>
      <span className="sr-only">{worldMode === "overview" ? "Planet overview" : "Planet immersive mode"}</span>
    </>
  )
}

function FooterLink({ to, onClick, children }: {
  to: string
  onClick: (event: MouseEvent<HTMLAnchorElement>, path: string) => void
  children: string
}) {
  return <Link to={to} onClick={(event) => onClick(event, to)}>{children}</Link>
}

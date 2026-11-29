import { AnimatePresence, motion } from "motion/react"
import { NavLink, useLocation, useNavigate } from "react-router"
import { useCallback, useEffect, useState, type MouseEvent, type ReactNode } from "react"
import { useAuth } from "@/features/auth/useAuth"
import { useMotionPreference } from "@/motion/preference"
import { MOTION } from "@/motion/tokens"
import { useOptionalWorldScene } from "@/world/WorldSceneContext"

const navItems = [
  { to: "/explore", label: "Explore" },
  { to: "/practice", label: "Practice" },
  { to: "/progress", label: "Journal" },
  { to: "/review", label: "Review" },
  { to: "/tutor", label: "Tutor" },
]

function routeTransitionVariants(pathname: string, reduced: boolean) {
  if (reduced) {
    return {
      initial: { opacity: 0 },
      animate: { opacity: 1, transition: { duration: 0.16 } },
      exit: { opacity: 0, transition: { duration: 0.12 } },
    }
  }
  if (pathname === "/tutor") {
    return {
      initial: { opacity: 0, x: 24, scale: 0.985 },
      animate: { opacity: 1, x: 0, scale: 1, transition: { duration: MOTION.route.enter, delay: MOTION.route.tutorDelay, ease: MOTION.ease } },
      exit: { opacity: 0, x: 18, transition: { duration: MOTION.route.exit, ease: MOTION.ease } },
    }
  }
  if (pathname.startsWith("/practice")) {
    return {
      initial: { opacity: 0, scale: 0.97, y: 12 },
      animate: { opacity: 1, scale: 1, y: 0, transition: { duration: MOTION.route.enter, delay: MOTION.route.enterDelay, ease: MOTION.ease } },
      exit: { opacity: 0, scale: 1.02, transition: { duration: MOTION.route.exit, ease: MOTION.ease } },
    }
  }
  return {
    initial: { opacity: 0, y: 8 },
    animate: { opacity: 1, y: 0, transition: { duration: MOTION.route.enter, delay: MOTION.route.enterDelay, ease: MOTION.ease } },
    exit: { opacity: 0, y: -6, transition: { duration: MOTION.route.exit, ease: MOTION.ease } },
  }
}

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const { reduced } = useMotionPreference()
  const worldScene = useOptionalWorldScene()
  const routeTransition = worldScene?.routeTransition ?? null
  const fallbackRoute = useCallback((path: string) => navigate(path), [navigate])
  const requestRouteTransition = worldScene?.requestRouteTransition ?? fallbackRoute
  const [worldImmersive, setWorldImmersive] = useState(false)
  const [worldFinal, setWorldFinal] = useState(false)
  const [scrollHidden, setScrollHidden] = useState(() =>
    ["/", "/world", "/explore", "/progress", "/login", "/register"].includes(location.pathname) && window.scrollY > 110,
  )

  const fixedNav = ["/", "/world", "/explore", "/progress", "/login", "/register"].includes(location.pathname)
  const signOut = () => {
    logout()
    navigate("/login", { replace: true })
  }

  const handleRouteLink = (event: MouseEvent<HTMLAnchorElement>, path: string) => {
    if (
      event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
      event.shiftKey || event.altKey || event.currentTarget.target === "_blank" ||
      location.pathname === path
    ) return
    // Let React Router handle the link if the scene provider is being replaced by Vite HMR.
    if (!worldScene) return
    event.preventDefault()
    requestRouteTransition(path)
  }

  useEffect(() => {
    const updateImmersive = (event: Event) => setWorldImmersive(Boolean((event as CustomEvent<{ active: boolean }>).detail?.active))
    const updateFinal = (event: Event) => setWorldFinal(Boolean((event as CustomEvent<{ active: boolean }>).detail?.active))
    window.addEventListener("primer:world-immersive", updateImmersive)
    window.addEventListener("primer:world-final", updateFinal)
    return () => {
      window.removeEventListener("primer:world-immersive", updateImmersive)
      window.removeEventListener("primer:world-final", updateFinal)
    }
  }, [])

  useEffect(() => {
    if (!fixedNav) {
      const frame = window.requestAnimationFrame(() => setScrollHidden(false))
      return () => window.cancelAnimationFrame(frame)
    }
    let previousY = window.scrollY
    const initialFrame = window.requestAnimationFrame(() => setScrollHidden(previousY > 110))
    const update = () => {
      const nextY = window.scrollY
      if (Math.abs(nextY - previousY) > 6) setScrollHidden(nextY > 110)
      previousY = nextY
    }
    window.addEventListener("scroll", update, { passive: true })
    return () => {
      window.cancelAnimationFrame(initialFrame)
      window.removeEventListener("scroll", update)
    }
  }, [fixedNav, location.pathname])

  useEffect(() => {
    if (!routeTransition) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = "hidden"
    return () => {
      document.body.style.overflow = previousOverflow
    }
  }, [routeTransition])

  useEffect(() => {
    const routes = ["/explore", "/practice", "/progress", "/review", "/tutor"]
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target
      if (
        target instanceof HTMLElement &&
        (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
      ) {
        return
      }
      if (worldImmersive && event.key !== "Escape") return
      if (event.key === "Escape") {
        if (location.pathname.startsWith("/practice")) requestRouteTransition("/explore")
        else window.dispatchEvent(new CustomEvent("primer:world-escape"))
        return
      }
      if (
        (location.pathname === "/explore" || location.pathname === "/world" || location.pathname === "/") &&
        ["ArrowDown", "PageDown", " ", "ArrowUp", "PageUp"].includes(event.key)
      ) {
        event.preventDefault()
        const delta = ["ArrowDown", "PageDown", " "].includes(event.key) ? 1 : -1
        window.dispatchEvent(new CustomEvent("primer:world-step", { detail: { delta } }))
        return
      }
      if (!/^[1-5]$/.test(event.key) || event.metaKey || event.ctrlKey || event.altKey) return
      event.preventDefault()
      const index = Number(event.key) - 1
      if (location.pathname === "/explore" || location.pathname === "/world") {
        window.dispatchEvent(new CustomEvent("primer:world-station", { detail: { index } }))
      } else {
        requestRouteTransition(routes[index])
      }
    }
    window.addEventListener("keydown", onKeyDown)
    return () => window.removeEventListener("keydown", onKeyDown)
  }, [location.pathname, navigate, requestRouteTransition, worldImmersive])

  const variants = routeTransitionVariants(location.pathname, reduced)

  return (
    <div className={`primer-app${routeTransition ? " is-route-transitioning" : ""}`}>
      <header
        inert={(fixedNav && scrollHidden && !worldFinal) || worldImmersive || Boolean(routeTransition)}
        className={`world-nav${fixedNav ? " is-fixed" : " is-flow"}${(fixedNav && scrollHidden && !worldFinal) || worldImmersive ? " is-hidden" : ""}`}
      >
        <nav
          className="world-nav-links"
          aria-label="Learning navigation"
          inert={(fixedNav && scrollHidden && !worldFinal) || worldImmersive}
        >
          {navItems.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              aria-label={label}
              onClick={(event) => handleRouteLink(event, to)}
              className={({ isActive }) => `world-nav-link${isActive ? " is-active" : ""}`}
            >
              {({ isActive }) => (
                <>
                  <span>{label}</span>
                  {isActive && (
                    <motion.i
                      layoutId="primer-nav-underline"
                      className="world-nav-underline"
                      transition={{ type: "spring", stiffness: 520, damping: 42 }}
                    />
                  )}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="world-nav-user">
          {user ? (
            <button
              type="button"
              onClick={signOut}
              aria-label={`Sign out ${user.display_name}`}
              title="Sign out"
            >
              {user.display_name.trim().charAt(0).toUpperCase() || "S"}
            </button>
          ) : (
            <NavLink className="world-nav-signin" to="/login">
              Sign in
            </NavLink>
          )}
        </div>
      </header>
      <main className="main-area" id="main-content" inert={Boolean(routeTransition)}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={location.pathname}
            className="route-transition"
            initial={variants.initial}
            animate={variants.animate}
            exit={variants.exit}
          >
            {children}
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  )
}

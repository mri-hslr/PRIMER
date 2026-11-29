import { useEffect, useRef, useState } from "react"
import { gsap } from "gsap"
import { ScrollTrigger } from "gsap/ScrollTrigger"

gsap.registerPlugin(ScrollTrigger)

interface Particle {
  ox: number
  oy: number
  x: number
  y: number
  vx: number
  vy: number
  size: number
  alpha: number
  gold: boolean
}

interface FinalPrimerHeadingProps {
  sectionRef: React.RefObject<HTMLElement | null>
  reducedMotion: boolean
}

export function FinalPrimerHeading({ sectionRef, reducedMotion }: FinalPrimerHeadingProps) {
  const wrapRef = useRef<HTMLDivElement | null>(null)
  const headingRef = useRef<HTMLHeadingElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [isVisible, setIsVisible] = useState(false)
  const pointerRef = useRef<{ x: number; y: number; active: boolean }>({ x: -9999, y: -9999, active: false })

  // Left-to-right masked reveal driven by ScrollTrigger
  useEffect(() => {
    const section = sectionRef.current
    const wrap = wrapRef.current
    if (!section || !wrap) return

    const context = gsap.context(() => {
      if (reducedMotion) {
        gsap.set(wrap, { clearProps: "all", opacity: 1 })
        return
      }

      gsap.fromTo(
        wrap,
        { clipPath: "inset(0 100% 0 0)", x: -16, opacity: 0.35 },
        {
          clipPath: "inset(0 0% 0 0)",
          x: 0,
          opacity: 1,
          ease: "power2.out",
          scrollTrigger: {
            trigger: section,
            start: "top 86%",
            end: "top 32%",
            scrub: 0.55,
          },
        },
      )
    }, section)

    return () => context.revert()
  }, [reducedMotion, sectionRef])

  // Gate particle simulation loop to viewport visibility
  useEffect(() => {
    const section = sectionRef.current
    if (!section || reducedMotion) return
    const observer = new IntersectionObserver(
      ([entry]) => setIsVisible(entry.isIntersecting),
      { threshold: 0.08 },
    )
    observer.observe(section)
    return () => observer.disconnect()
  }, [reducedMotion, sectionRef])

  // Lightweight 2D particle displacement over the wordmark
  useEffect(() => {
    if (reducedMotion || !isVisible) return
    const canvas = canvasRef.current
    const heading = headingRef.current
    if (!canvas || !heading) return
    const ctx = canvas.getContext("2d")
    if (!ctx) return

    let particles: Particle[] = []
    let width = 0
    let height = 0

    const buildParticles = () => {
      const rect = heading.getBoundingClientRect()
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
      width = Math.max(260, Math.round(rect.width + 64))
      height = Math.max(120, Math.round(rect.height + 48))
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

      // Offscreen rasterization of "primer"
      const offscreen = document.createElement("canvas")
      offscreen.width = width
      offscreen.height = height
      const octx = offscreen.getContext("2d", { willReadFrequently: true })
      if (!octx) return

      const computed = getComputedStyle(heading)
      const fontSize = Number.parseFloat(computed.fontSize) || 140
      octx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--starlight").trim()
      octx.font = `600 ${fontSize}px "Bricolage Grotesque Variable", "Inter Variable", sans-serif`
      octx.textAlign = "center"
      octx.textBaseline = "middle"
      octx.fillText("PRIMER", width / 2, height / 2)

      const data = octx.getImageData(0, 0, width, height).data
      const step = width > 640 ? 6 : 5
      const next: Particle[] = []

      for (let y = 0; y < height; y += step) {
        for (let x = 0; x < width; x += step) {
          const alpha = data[(y * width + x) * 4 + 3]
          if (alpha > 110) {
            const isGold = (x + y) % 7 === 0
            next.push({
              ox: x,
              oy: y,
              x,
              y,
              vx: 0,
              vy: 0,
              size: isGold ? 1.35 : 1.05,
              alpha: isGold ? 0.24 : 0.1,
              gold: isGold,
            })
          }
        }
      }
      // Cap total particles for guaranteed 60fps
      if (next.length > 1200) {
        const stride = Math.ceil(next.length / 1200)
        particles = next.filter((_, index) => index % stride === 0)
      } else {
        particles = next
      }
    }

    buildParticles()
    const resizeObserver = new ResizeObserver(buildParticles)
    resizeObserver.observe(heading)

    const radius = 84
    const radiusSq = radius * radius
    const particleAccent = getComputedStyle(document.documentElement).getPropertyValue("--lilac").trim()
    const particleBase = getComputedStyle(document.documentElement).getPropertyValue("--starlight").trim()

    const tick = () => {
      ctx.clearRect(0, 0, width, height)
      const pointer = pointerRef.current

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i]
        if (pointer.active) {
          const dx = p.x - pointer.x
          const dy = p.y - pointer.y
          const distSq = dx * dx + dy * dy
          if (distSq < radiusSq && distSq > 0.01) {
            const dist = Math.sqrt(distSq)
            const force = (1 - dist / radius) * 3.2
            p.vx += (dx / dist) * force
            p.vy += (dy / dist) * force
          }
        }

        // Spring back to origin
        p.vx += (p.ox - p.x) * 0.085
        p.vy += (p.oy - p.y) * 0.085
        p.vx *= 0.82
        p.vy *= 0.82
        p.x += p.vx
        p.y += p.vy

        ctx.globalAlpha = p.alpha
        ctx.fillStyle = p.gold ? particleAccent : particleBase
        ctx.fillRect(p.x - p.size * 0.5, p.y - p.size * 0.5, p.size, p.size)
      }
      ctx.globalAlpha = 1

    }

    gsap.ticker.add(tick)

    return () => {
      gsap.ticker.remove(tick)
      resizeObserver.disconnect()
    }
  }, [isVisible, reducedMotion])

  useEffect(() => {
    const wrap = wrapRef.current
    const canvas = canvasRef.current
    if (!wrap || !canvas || reducedMotion || window.matchMedia("(pointer: coarse)").matches) return
    let frame = 0
    let nextX = 0
    let nextY = 0
    const move = (event: PointerEvent) => {
      nextX = event.clientX
      nextY = event.clientY
      if (frame) return
      frame = window.requestAnimationFrame(() => {
        frame = 0
        const wrapRect = wrap.getBoundingClientRect()
        const canvasRect = canvas.getBoundingClientRect()
        wrap.style.setProperty("--mx", `${((nextX - wrapRect.left) / wrapRect.width) * 100}%`)
        wrap.style.setProperty("--my", `${((nextY - wrapRect.top) / wrapRect.height) * 100}%`)
        pointerRef.current = { x: nextX - canvasRect.left, y: nextY - canvasRect.top, active: true }
      })
    }
    const leave = () => {
      pointerRef.current.active = false
      wrap.style.removeProperty("--mx")
      wrap.style.removeProperty("--my")
    }
    wrap.addEventListener("pointermove", move)
    wrap.addEventListener("pointerleave", leave)
    wrap.addEventListener("pointercancel", leave)
    return () => {
      wrap.removeEventListener("pointermove", move)
      wrap.removeEventListener("pointerleave", leave)
      wrap.removeEventListener("pointercancel", leave)
      if (frame) window.cancelAnimationFrame(frame)
    }
  }, [reducedMotion])

  return (
    <div
      ref={wrapRef}
      className="final-primer-reveal"
    >
      <h1 ref={headingRef} id="station-final-title" className="final-primer-wordmark">
        PRIMER
      </h1>
      {!reducedMotion && (
        <canvas
          ref={canvasRef}
          className="final-primer-particles"
          aria-hidden="true"
        />
      )}
    </div>
  )
}

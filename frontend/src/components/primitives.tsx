import { useLayoutEffect, useRef, type ButtonHTMLAttributes, type HTMLAttributes, type LabelHTMLAttributes, type ReactNode } from "react"
import { motion, useMotionValue, useSpring } from "motion/react"
import { Link, type LinkProps } from "react-router"
import { gsap } from "gsap"
import { ScrollTrigger } from "gsap/ScrollTrigger"
import { SplitText } from "gsap/SplitText"
import { MOTION } from "@/motion/tokens"
import { useMotionPreference } from "@/motion/preference"

gsap.registerPlugin(ScrollTrigger, SplitText)

export function Page({ children, className = "", ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`page ${className}`.trim()} {...props}>{children}</div>
}

export function Hero({ title, children, className = "" }: { title: string; children?: ReactNode; className?: string }) {
  const headingRef = useRef<HTMLHeadingElement | null>(null)
  const { reduced } = useMotionPreference()
  useLayoutEffect(() => {
    const heading = headingRef.current
    if (!heading) return
    if (reduced) {
      const context = gsap.context(() => gsap.from(heading, { opacity: 0, duration: 0.25 }), heading)
      return () => context.revert()
    }
    const split = new SplitText(heading, { type: "lines", mask: "lines" })
    const context = gsap.context(() => {
      gsap.from(split.lines, {
        yPercent: 105,
        duration: MOTION.reveal,
        stagger: MOTION.revealStagger,
        ease: MOTION.gsapEase,
        scrollTrigger: { trigger: heading, start: "top 88%", once: true },
      })
    }, heading)
    return () => {
      context.revert()
      split.revert()
    }
  }, [reduced])
  return <header className={`page-hero ${className}`.trim()}><h1 ref={headingRef}>{title}</h1>{children && <p>{children}</p>}</header>
}

export function Section({ children, className = "", ...props }: HTMLAttributes<HTMLElement>) {
  const ref = useRef<HTMLElement | null>(null)
  const { reduced } = useMotionPreference()
  useLayoutEffect(() => {
    const node = ref.current
    if (!node) return
    if (reduced) {
      const context = gsap.context(() => gsap.from(node, { opacity: 0, duration: 0.25 }), node)
      return () => context.revert()
    }
    const splits: SplitText[] = []
    const context = gsap.context(() => {
      gsap.fromTo(
        node,
        { clipPath: "inset(0 0 12% 0)", y: 28 },
        {
          clipPath: "inset(0 0 0% 0)",
          y: 0,
          duration: MOTION.reveal,
          ease: MOTION.gsapEase,
          scrollTrigger: { trigger: node, start: "top 86%", once: true },
        },
      )
      node.querySelectorAll<HTMLElement>("h1, h2").forEach((heading) => {
        const split = new SplitText(heading, { type: "lines", mask: "lines" })
        splits.push(split)
        gsap.from(split.lines, {
          yPercent: 105,
          duration: MOTION.reveal,
          stagger: MOTION.revealStagger,
          ease: MOTION.gsapEase,
          scrollTrigger: { trigger: heading, start: "top 88%", once: true },
        })
      })
    }, node)
    return () => {
      context.revert()
      splits.forEach((split) => split.revert())
    }
  }, [reduced])
  return <section ref={ref} className={`page-section ${className}`.trim()} {...props}>{children}</section>
}

export function Reveal({ children, className = "", ...props }: HTMLAttributes<HTMLDivElement>) {
  const ref = useRef<HTMLDivElement | null>(null)
  const { reduced } = useMotionPreference()
  useLayoutEffect(() => {
    const node = ref.current
    if (!node) return
    if (reduced) {
      const context = gsap.context(() => gsap.from(node, { opacity: 0, duration: 0.25 }), node)
      return () => context.revert()
    }
    const splits: SplitText[] = []
    const context = gsap.context(() => {
      node.querySelectorAll<HTMLElement>("h1,h2,h3").forEach((heading) => {
        const split = new SplitText(heading, { type: "lines", mask: "lines" })
        splits.push(split)
        gsap.from(split.lines, {
          yPercent: 105,
          duration: MOTION.reveal,
          stagger: MOTION.revealStagger,
          ease: MOTION.gsapEase,
          scrollTrigger: { trigger: heading, start: "top 88%", once: true },
        })
      })
      node.querySelectorAll<HTMLElement>("p").forEach((paragraph) => {
        gsap.from(paragraph, {
          opacity: 0,
          y: 16,
          duration: MOTION.reveal,
          ease: MOTION.gsapEase,
          scrollTrigger: { trigger: paragraph, start: "top 92%", once: true },
        })
      })
    }, node)
    return () => {
      context.revert()
      splits.forEach((split) => split.revert())
    }
  }, [reduced])
  return <div ref={ref} className={className} {...props}>{children}</div>
}

export function TextLink({ children, className = "", ...props }: LinkProps) {
  return <Link className={`text-link ${className}`.trim()} {...props}>{children}</Link>
}

type PrimaryButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onDrag" | "onDragStart" | "onDragEnd">
export function PrimaryButton({ children, className = "", onPointerMove, onPointerLeave, ...props }: PrimaryButtonProps) {
  const x = useMotionValue(0)
  const y = useMotionValue(0)
  const springX = useSpring(x, MOTION.buttonSpring)
  const springY = useSpring(y, MOTION.buttonSpring)
  return (
    <motion.button
      style={{ x: springX, y: springY }}
      className={`button-primary ${className}`.trim()}
      onPointerMove={(event) => {
        onPointerMove?.(event)
        if (event.pointerType !== "mouse") return
        const rect = event.currentTarget.getBoundingClientRect()
        x.set((event.clientX - rect.left - rect.width / 2) * 0.13)
        y.set((event.clientY - rect.top - rect.height / 2) * 0.2)
      }}
      onPointerLeave={(event) => {
        x.set(0)
        y.set(0)
        onPointerLeave?.(event)
      }}
      whileTap={{ scale: 0.97 }}
      {...(props as React.ComponentProps<typeof motion.button>)}
    >
      {children}
    </motion.button>
  )
}

export function Field({ label, className = "", children, ...props }: LabelHTMLAttributes<HTMLLabelElement> & { label: string }) {
  return <label className={`field ${className}`.trim()} {...props}><span>{label}</span>{children}</label>
}

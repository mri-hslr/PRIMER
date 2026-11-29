import { useEffect, useState } from "react"

export function useMotionPreference() {
  const [systemReduced, setSystemReduced] = useState(() => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches)
  const forcedFull = typeof window !== "undefined" && new URLSearchParams(window.location.search).get("motion") === "full"

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)")
    const update = () => setSystemReduced(media.matches)
    media.addEventListener("change", update)
    return () => media.removeEventListener("change", update)
  }, [])

  return { reduced: systemReduced && !forcedFull, mode: forcedFull ? "full" : systemReduced ? "reduced" : "full" as const }
}

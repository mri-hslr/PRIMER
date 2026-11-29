/* eslint react-refresh/only-export-components: off */
import { readColorToken } from "@/styles/readToken"

const DAY_COLOR = readColorToken("--day")
const STARLIGHT_COLOR = readColorToken("--starlight")
const VIOLET_COLOR = readColorToken("--planet-violet")
import type { SceneVisualState } from "./LandingScene"
import { sampleNarrativeVisuals } from "@/world/motion/narrativeConfig"

export function getExploreSceneVisuals(
  progress: number,
  immersive: boolean,
  finalSectionActive = false,
): SceneVisualState {
  if (immersive) {
    return {
      ambientIntensity: 0.78,
      keyLightIntensity: 0.85,
      fillLightIntensity: 0.42,
      planetOpacity: 1,
      nodeReveal: 1,
      arcReveal: 1,
      starOpacity: 0.56,
    }
  }
  const narrative = sampleNarrativeVisuals(progress, finalSectionActive)
  // Authenticated Explore is a learning map even while its camera follows the
  // narrative framing. Keep every concept and prerequisite visible there.
  return { ...narrative, nodeReveal: 1, arcReveal: 1 }
}

export function ExploreScene({ visuals }: { visuals: SceneVisualState }) {
  return (
    <>
      <ambientLight intensity={visuals.ambientIntensity} color={DAY_COLOR} />
      <directionalLight position={[-4, 5, 7]} intensity={visuals.keyLightIntensity} color={STARLIGHT_COLOR} />
      <directionalLight position={[5, -3, -4]} intensity={visuals.fillLightIntensity} color={VIOLET_COLOR} />
    </>
  )
}

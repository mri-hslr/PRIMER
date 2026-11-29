/* eslint react-refresh/only-export-components: off */
import { readColorToken } from "@/styles/readToken"

const DAY_COLOR = readColorToken("--day")
const STARLIGHT_COLOR = readColorToken("--starlight")
const VIOLET_COLOR = readColorToken("--planet-violet")
import { sampleNarrativeVisuals } from "@/world/motion/narrativeConfig"

export interface SceneVisualState {
  ambientIntensity: number
  keyLightIntensity: number
  fillLightIntensity: number
  planetOpacity: number
  nodeReveal: number
  arcReveal: number
  starOpacity: number
}

export function getLandingSceneVisuals(progress: number, finalSectionActive: boolean): SceneVisualState {
  return sampleNarrativeVisuals(progress, finalSectionActive)
}

export function LandingScene({ visuals }: { visuals: SceneVisualState }) {
  return (
    <>
      <ambientLight intensity={visuals.ambientIntensity} color={DAY_COLOR} />
      <directionalLight position={[-4, 5, 7]} intensity={visuals.keyLightIntensity} color={STARLIGHT_COLOR} />
      <directionalLight position={[5, -3, -4]} intensity={visuals.fillLightIntensity} color={VIOLET_COLOR} />
    </>
  )
}

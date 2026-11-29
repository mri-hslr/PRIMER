/* eslint react-refresh/only-export-components: off */
import { readColorToken } from "@/styles/readToken"

const DAY_COLOR = readColorToken("--day")
const VIOLET_COLOR = readColorToken("--planet-violet")
const ROSE_COLOR = readColorToken("--rose")
import type { SceneVisualState } from "./LandingScene"

export function getJournalSceneVisuals(): SceneVisualState {
  return {
    ambientIntensity: 0.7,
    keyLightIntensity: 0.66,
    fillLightIntensity: 0.34,
    planetOpacity: 0.82,
    nodeReveal: 0.9,
    arcReveal: 0.8,
    starOpacity: 0.48,
  }
}

export function JournalScene({ visuals }: { visuals: SceneVisualState }) {
  return (
    <>
      <ambientLight intensity={visuals.ambientIntensity} color={DAY_COLOR} />
      <directionalLight position={[4, 4, 6]} intensity={visuals.keyLightIntensity} color={ROSE_COLOR} />
      <directionalLight position={[-4, -3, -4]} intensity={visuals.fillLightIntensity} color={VIOLET_COLOR} />
    </>
  )
}

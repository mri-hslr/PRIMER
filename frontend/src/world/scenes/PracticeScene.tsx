/* eslint react-refresh/only-export-components: off */
import { readColorToken } from "@/styles/readToken"

const DAY_COLOR = readColorToken("--day")
const VIOLET_COLOR = readColorToken("--planet-violet")
const LILAC_COLOR = readColorToken("--lilac")
import type { SceneVisualState } from "./LandingScene"

export function getPracticeSceneVisuals(): SceneVisualState {
  return {
    ambientIntensity: 0.68,
    keyLightIntensity: 0.62,
    fillLightIntensity: 0.32,
    planetOpacity: 0.72,
    nodeReveal: 0.85,
    arcReveal: 0.7,
    starOpacity: 0.44,
  }
}

export function PracticeScene({ visuals }: { visuals: SceneVisualState }) {
  return (
    <>
      <ambientLight intensity={visuals.ambientIntensity} color={DAY_COLOR} />
      <directionalLight position={[-4, 4, 6]} intensity={visuals.keyLightIntensity} color={LILAC_COLOR} />
      <directionalLight position={[4, -2, -3]} intensity={visuals.fillLightIntensity} color={VIOLET_COLOR} />
    </>
  )
}

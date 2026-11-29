/* eslint react-refresh/only-export-components: off */
import { readColorToken } from "@/styles/readToken"

const DAY_COLOR = readColorToken("--day")
const VIOLET_COLOR = readColorToken("--planet-violet")
const LILAC_COLOR = readColorToken("--lilac")
import type { SceneVisualState } from "./LandingScene"

export function getReviewSceneVisuals(): SceneVisualState {
  return {
    ambientIntensity: 0.64,
    keyLightIntensity: 0.56,
    fillLightIntensity: 0.3,
    planetOpacity: 0.66,
    nodeReveal: 0.8,
    arcReveal: 0.65,
    starOpacity: 0.42,
  }
}

export function ReviewScene({ visuals }: { visuals: SceneVisualState }) {
  return (
    <>
      <ambientLight intensity={visuals.ambientIntensity} color={DAY_COLOR} />
      <directionalLight position={[-3, 5, 6]} intensity={visuals.keyLightIntensity} color={LILAC_COLOR} />
      <directionalLight position={[4, -2, -4]} intensity={visuals.fillLightIntensity} color={VIOLET_COLOR} />
    </>
  )
}

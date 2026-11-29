/* eslint react-refresh/only-export-components: off */
import { readColorToken } from "@/styles/readToken"

const DAY_COLOR = readColorToken("--day")
const STARLIGHT_COLOR = readColorToken("--starlight")
const LAVENDER_COLOR = readColorToken("--lavender")
import type { SceneVisualState } from "./LandingScene"

export function getTutorSceneVisuals(): SceneVisualState {
  return {
    ambientIntensity: 0.76,
    keyLightIntensity: 0.72,
    fillLightIntensity: 0.4,
    planetOpacity: 0.9,
    nodeReveal: 0.88,
    arcReveal: 0.78,
    starOpacity: 0.5,
  }
}

export function TutorScene({ visuals }: { visuals: SceneVisualState }) {
  return (
    <>
      <ambientLight intensity={visuals.ambientIntensity} color={DAY_COLOR} />
      <directionalLight position={[-4, 4, 7]} intensity={visuals.keyLightIntensity} color={STARLIGHT_COLOR} />
      <directionalLight position={[4, -2, -3]} intensity={visuals.fillLightIntensity} color={LAVENDER_COLOR} />
    </>
  )
}

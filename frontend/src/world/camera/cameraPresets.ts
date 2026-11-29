import type { WorldComposition } from "@/world/WorldSceneContext"
import { NARRATIVE_SCENES, NARRATIVE_SCENE_COUNT, NARRATIVE_SEGMENT_COUNT } from "@/world/motion/narrativeConfig"

export type CameraPose = {
  readonly position: readonly [number, number, number]
  readonly lookAt: readonly [number, number, number]
}

export const STORY_STATION_COUNT = NARRATIVE_SCENE_COUNT
export const STORY_SEGMENT_COUNT = NARRATIVE_SEGMENT_COUNT
export const STORY_CAMERA_POSES: readonly CameraPose[] = NARRATIVE_SCENES.map(({ beats }) => ({
  position: beats[0].cameraPosition,
  lookAt: beats[0].lookTarget,
}))

export const DESTINATION_CAMERA_POSES: Readonly<Record<Exclude<WorldComposition, "landing">, CameraPose>> = {
  explore: { position: [0, 0.35, 4.6], lookAt: [0, 0.1, 0] },
  practice: { position: [-2.6, 0.65, 5.8], lookAt: [-0.7, 0.1, 0] },
  journal: { position: [2.5, 0.35, 5.5], lookAt: [0.95, 0, 0] },
  review: { position: [-2.2, -0.45, 6.2], lookAt: [0, 0, 0] },
  tutor: { position: [1.85, 0.28, 4.45], lookAt: [0.95, 0.08, 0] },
  auth: { position: [0, 0, 8.2], lookAt: [0, 0, 0] },
}

export type CameraControlMode =
  | "landing-scroll"
  | "manual-exploration"
  | "immersive-selection"
  | "route-transition"
  | "destination"

export function resolveCameraControlMode(input: {
  transitioning: boolean
  canExplore: boolean
  immersive: boolean
  selected: boolean
}): CameraControlMode {
  if (input.transitioning) return "route-transition"
  if (input.canExplore && input.immersive && input.selected) return "immersive-selection"
  if (input.canExplore && input.immersive) return "manual-exploration"
  if (input.canExplore && input.selected) return "immersive-selection"
  if (input.canExplore) return "landing-scroll"
  return "destination"
}

export function easeCameraTravel(progress: number): number {
  const t = Math.max(0, Math.min(1, progress))
  return t * t * (3 - 2 * t)
}

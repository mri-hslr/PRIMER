import type { Vector3 } from "three"

export type NarrativeSceneId =
  | "arrival"
  | "first_light"
  | "sunrise"
  | "return"
  | "ask"
  | "primer_horizon"

export type NarrativeDomComposition =
  | "landing-hero"
  | "station-left"
  | "final-centered"

export interface NarrativeSceneLighting {
  ambient: number
  key: number
  fill: number
}

export interface SetPieceWeights {
  cluster: number
  shards: number
  ring: number
  core: number
  tutor: number
  shatter: number
}

export interface NarrativeBeat {
  id: string
  progress: number
  cameraPosition: readonly [number, number, number]
  lookTarget: readonly [number, number, number]
  fov: number
  fogDensity: number
  setPieces: SetPieceWeights
}

export interface BeatSampleState {
  fogDensity: number
  setPieces: SetPieceWeights
}

export interface NarrativeScene {
  index: number
  id: NarrativeSceneId
  label: string
  startProgress: number
  endProgress: number
  anchorProgress: number
  planetOpacity: number
  nodeReveal: number
  arcReveal: number
  starOpacity: number
  lighting: NarrativeSceneLighting
  domComposition: NarrativeDomComposition
  beats: readonly NarrativeBeat[]
}

/**
 * Single authoritative 6-scene + multi-beat narrative configuration shared by
 * ScrollWorldController, WorldCameraController, LandingScene, ExploreScene,
 * JourneySetPieces, WorldExperience, WorldSceneContext, and WorldCanvas.
 */
export const NARRATIVE_SCENES: readonly NarrativeScene[] = [
  {
    index: 0,
    id: "arrival",
    label: "Dark",
    startProgress: 0.0,
    endProgress: 0.16,
    anchorProgress: 0.0,
    planetOpacity: 1.0,
    nodeReveal: 0.18,
    arcReveal: 0.0,
    starOpacity: 0.56,
    lighting: { ambient: 0.54, key: 0.62, fill: 0.30 },
    domComposition: "landing-hero",
    beats: [
      {
        id: "hero_idle",
        progress: 0.0,
        cameraPosition: [0, 0.14, 7.8],
        // Aim above the origin so the planet sits below the first-station
        // wordmark instead of colliding with it at the top of the journey.
        lookTarget: [0, 1.2, 0],
        fov: 45,
        fogDensity: 0.16,
        setPieces: { cluster: 1, shards: 0, ring: 0, core: 0, tutor: 0, shatter: 0 },
      },
      {
        id: "hero_drift",
        progress: 0.14,
        cameraPosition: [0.45, 0.32, 8.1],
        lookTarget: [0, 0.04, 0],
        fov: 45,
        fogDensity: 0.22,
        setPieces: { cluster: 1, shards: 0, ring: 0, core: 0, tutor: 0, shatter: 0 },
      },
    ],
  },
  {
    index: 1,
    id: "first_light",
    label: "First light",
    startProgress: 0.16,
    endProgress: 0.34,
    anchorProgress: 0.26,
    planetOpacity: 0.92,
    nodeReveal: 0.78,
    arcReveal: 0.62,
    starOpacity: 0.54,
    lighting: { ambient: 0.66, key: 0.74, fill: 0.35 },
    domComposition: "station-left",
    beats: [
      {
        id: "pullback_rise",
        progress: 0.20,
        cameraPosition: [1.1, 1.35, 9.2],
        lookTarget: [0, 0.25, 0],
        fov: 47,
        fogDensity: 0.68,
        setPieces: { cluster: 0.5, shards: 0.45, ring: 0, core: 0, tutor: 0, shatter: 0 },
      },
      {
        id: "whiteout_swap",
        progress: 0.26,
        cameraPosition: [0.2, 2.2, 7.4],
        lookTarget: [0, 0.4, 0],
        fov: 48,
        fogDensity: 0.45,
        setPieces: { cluster: 0, shards: 1, ring: 0, core: 0, tutor: 0, shatter: 0 },
      },
      {
        id: "fog_clearing",
        progress: 0.33,
        cameraPosition: [0, 4.8, 2.4],
        lookTarget: [0, 0, 0],
        fov: 46,
        fogDensity: 0.42,
        setPieces: { cluster: 0, shards: 0.2, ring: 0.85, core: 0, tutor: 0, shatter: 0 },
      },
    ],
  },
  {
    index: 2,
    id: "sunrise",
    label: "Your sunrise",
    startProgress: 0.34,
    endProgress: 0.52,
    anchorProgress: 0.38,
    planetOpacity: 0.24,
    nodeReveal: 1.0,
    arcReveal: 1.0,
    starOpacity: 0.52,
    lighting: { ambient: 0.74, key: 0.80, fill: 0.38 },
    domComposition: "station-left",
    beats: [
      {
        id: "ring_topdown",
        progress: 0.38,
        cameraPosition: [0, 5.4, 0.6],
        lookTarget: [0, 0, 0],
        fov: 44,
        fogDensity: 0.20,
        setPieces: { cluster: 0, shards: 0, ring: 1, core: 0, tutor: 0, shatter: 0 },
      },
      {
        id: "ring_rotate_glow",
        progress: 0.50,
        cameraPosition: [0.35, 4.7, 1.1],
        lookTarget: [0, 0, 0],
        fov: 43,
        fogDensity: 0.18,
        setPieces: { cluster: 0, shards: 0, ring: 1, core: 0.15, tutor: 0, shatter: 0 },
      },
    ],
  },
  {
    index: 3,
    id: "return",
    label: "Return",
    startProgress: 0.52,
    endProgress: 0.68,
    anchorProgress: 0.64,
    planetOpacity: 0.18,
    nodeReveal: 1.0,
    arcReveal: 1.0,
    starOpacity: 0.52,
    lighting: { ambient: 0.72, key: 0.76, fill: 0.40 },
    domComposition: "station-left",
    beats: [
      {
        id: "ring_contract",
        progress: 0.57,
        cameraPosition: [0, 3.6, 2.2],
        lookTarget: [0, 0, 0],
        fov: 42,
        fogDensity: 0.22,
        setPieces: { cluster: 0, shards: 0, ring: 0.35, core: 0.8, tutor: 0, shatter: 0 },
      },
      {
        id: "core_burst",
        progress: 0.64,
        cameraPosition: [0, 1.8, 3.8],
        lookTarget: [0, 0, 0],
        fov: 41,
        fogDensity: 0.28,
        setPieces: { cluster: 0, shards: 0, ring: 0, core: 1, tutor: 0.1, shatter: 0 },
      },
    ],
  },
  {
    index: 4,
    id: "ask",
    label: "Ask",
    startProgress: 0.68,
    endProgress: 0.84,
    anchorProgress: 0.72,
    planetOpacity: 0.26,
    nodeReveal: 1.0,
    arcReveal: 0.92,
    starOpacity: 0.50,
    lighting: { ambient: 0.70, key: 0.70, fill: 0.36 },
    domComposition: "station-left",
    beats: [
      {
        id: "tutor_resolve",
        progress: 0.72,
        cameraPosition: [1.1, 0.42, 4.4],
        lookTarget: [0.15, 0.08, 0],
        fov: 43,
        fogDensity: 0.18,
        setPieces: { cluster: 0, shards: 0, ring: 0, core: 0.15, tutor: 1, shatter: 0 },
      },
      {
        id: "tutor_orbit",
        progress: 0.82,
        cameraPosition: [-1.35, 0.36, 4.35],
        lookTarget: [0.15, 0.08, 0],
        fov: 43,
        fogDensity: 0.18,
        setPieces: { cluster: 0, shards: 0, ring: 0, core: 0, tutor: 1, shatter: 0 },
      },
    ],
  },
  {
    index: 5,
    id: "primer_horizon",
    label: "primer",
    startProgress: 0.84,
    endProgress: 1.0,
    anchorProgress: 1.0,
    planetOpacity: 0.9,
    nodeReveal: 0.0,
    arcReveal: 0.0,
    starOpacity: 0.44,
    lighting: { ambient: 0.46, key: 0.38, fill: 0.26 },
    domComposition: "final-centered",
    beats: [
      {
        id: "shatter_fall",
        progress: 0.87,
        cameraPosition: [-0.6, 1.4, 5.8],
        lookTarget: [0, -0.2, 0],
        fov: 45,
        fogDensity: 0.28,
        setPieces: { cluster: 0, shards: 0, ring: 0, core: 0, tutor: 0, shatter: 1 },
      },
      {
        id: "reassemble_descend",
        progress: 0.93,
        cameraPosition: [0, 0.35, 7.6],
        lookTarget: [0, 0, 0],
        fov: 45,
        fogDensity: 0.20,
        setPieces: { cluster: 0.6, shards: 0, ring: 0, core: 0, tutor: 0, shatter: 0.45 },
      },
      {
        id: "primer_reveal",
        progress: 1.0,
        cameraPosition: [0, 0.35, 7.6],
        lookTarget: [0, 3.4, 0],
        fov: 46,
        fogDensity: 0.16,
        setPieces: { cluster: 1, shards: 0, ring: 0, core: 0, tutor: 0, shatter: 0 },
      },
    ],
  },
] as const

export const NARRATIVE_SCENE_COUNT = NARRATIVE_SCENES.length
export const PLANET_MIN_OPACITY = 0.7
export const NARRATIVE_SEGMENT_COUNT = NARRATIVE_SCENE_COUNT - 1
export const ALL_NARRATIVE_BEATS: readonly NarrativeBeat[] = NARRATIVE_SCENES.flatMap((s) => s.beats)

function smoothstep(edge0: number, edge1: number, value: number): number {
  const t = Math.max(0, Math.min(1, (value - edge0) / (edge1 - edge0)))
  return t * t * (3 - 2 * t)
}

export function clampProgress(value: number): number {
  return Math.max(0, Math.min(1, Number.isFinite(value) ? value : 0))
}

export function getSceneIndexAtProgress(progress: number): number {
  const p = clampProgress(progress)
  for (let i = NARRATIVE_SCENES.length - 1; i >= 0; i -= 1) {
    if (p >= NARRATIVE_SCENES[i].startProgress) {
      return i
    }
  }
  return 0
}

export function getSceneAtProgress(progress: number): NarrativeScene {
  return NARRATIVE_SCENES[getSceneIndexAtProgress(progress)]
}

export function getSceneAnchorProgress(index: number): number {
  const clamped = Math.max(0, Math.min(NARRATIVE_SCENE_COUNT - 1, Math.round(index)))
  return NARRATIVE_SCENES[clamped].anchorProgress
}

function sampleCurve(i: number, t: number, key: "cameraPosition" | "lookTarget", out: Vector3) {
  const n = ALL_NARRATIVE_BEATS.length
  const a = ALL_NARRATIVE_BEATS[i][key]
  const b = ALL_NARRATIVE_BEATS[i + 1][key]
  const previous = i > 0 ? ALL_NARRATIVE_BEATS[i - 1][key] : null
  const next = i + 2 < n ? ALL_NARRATIVE_BEATS[i + 2][key] : null
  const tension = 0.45
  const t2 = t * t
  const t3 = t2 * t
  const h00 = 2 * t3 - 3 * t2 + 1
  const h10 = t3 - 2 * t2 + t
  const h01 = -2 * t3 + 3 * t2
  const h11 = t3 - t2
  for (let axis = 0; axis < 3; axis += 1) {
    const p1 = a[axis]
    const p2 = b[axis]
    const p0 = previous ? previous[axis] : 2 * p1 - p2
    const p3 = next ? next[axis] : 2 * p2 - p1
    const v0 = (p2 - p0) * tension
    const v1 = (p3 - p1) * tension
    out.setComponent(axis, h00 * p1 + h10 * v0 + h01 * p2 + h11 * v1)
  }
}

/**
 * Samples the multi-beat narrative camera curve by finding beat segment i for progress p,
 * computing linear t within [beat_i.progress, beat_{i+1}.progress], and sampling
 * curve.getPoint((i + t) / (n - 1)) so the camera glides through beats without stopping.
 */
export function sampleNarrativeCamera(
  progress: number,
  outPosition: Vector3,
  outLook: Vector3,
): number {
  const p = clampProgress(progress)
  const n = ALL_NARRATIVE_BEATS.length
  let seg = n - 2
  let t = 1

  for (let i = 0; i < n - 1; i += 1) {
    const a = ALL_NARRATIVE_BEATS[i]
    const b = ALL_NARRATIVE_BEATS[i + 1]
    if (p <= b.progress || i === n - 2) {
      seg = i
      const span = Math.max(1e-5, b.progress - a.progress)
      t = Math.max(0, Math.min(1, (p - a.progress) / span))
      break
    }
  }

  sampleCurve(seg, t, "cameraPosition", outPosition)
  sampleCurve(seg, t, "lookTarget", outLook)

  // Keep the same horizon composition on tall screens by lowering the final
  // look target slightly as the viewport narrows. Camera writes remain owned
  // by WorldCameraController; this only adjusts its narrative destination.
  if (p > 0.93 && typeof window !== "undefined" && window.innerWidth <= 700) {
    outLook.y -= 2.9 * smoothstep(0.93, 1, p)
  }

  const a = ALL_NARRATIVE_BEATS[seg]
  const b = ALL_NARRATIVE_BEATS[seg + 1]
  return a.fov + (b.fov - a.fov) * t
}

/**
 * Pure function of normalized progress -> fogDensity and set-piece weights.
 * Writes into a caller-owned BeatSampleState object (zero heap allocations).
 */
export function sampleBeatState(progress: number, out: BeatSampleState): void {
  const p = clampProgress(progress)
  const n = ALL_NARRATIVE_BEATS.length
  let a = ALL_NARRATIVE_BEATS[0]
  let b = ALL_NARRATIVE_BEATS[n - 1]
  let t = 0

  for (let i = 0; i < n - 1; i += 1) {
    const curr = ALL_NARRATIVE_BEATS[i]
    const next = ALL_NARRATIVE_BEATS[i + 1]
    if (p <= next.progress || i === n - 2) {
      a = curr
      b = next
      t = smoothstep(curr.progress, next.progress, p)
      break
    }
  }

  out.fogDensity = a.fogDensity + (b.fogDensity - a.fogDensity) * t
  out.setPieces.cluster = a.setPieces.cluster + (b.setPieces.cluster - a.setPieces.cluster) * t
  out.setPieces.shards = a.setPieces.shards + (b.setPieces.shards - a.setPieces.shards) * t
  out.setPieces.ring = a.setPieces.ring + (b.setPieces.ring - a.setPieces.ring) * t
  out.setPieces.core = a.setPieces.core + (b.setPieces.core - a.setPieces.core) * t
  out.setPieces.tutor = a.setPieces.tutor + (b.setPieces.tutor - a.setPieces.tutor) * t
  out.setPieces.shatter = a.setPieces.shatter + (b.setPieces.shatter - a.setPieces.shatter) * t
}

export function sampleNarrativeVisuals(progress: number, finalSectionActive: boolean) {
  const p = clampProgress(progress)
  const finalScene = NARRATIVE_SCENES[NARRATIVE_SCENE_COUNT - 1]
  const hideBlend = finalSectionActive
    ? 1
    : smoothstep(finalScene.startProgress + 0.05, finalScene.startProgress + 0.13, p)

  const scene = getSceneAtProgress(p)
  const nodeReveal =
    p >= finalScene.startProgress
      ? (1 - hideBlend) * scene.nodeReveal
      : smoothstep(0.05, 0.24, p)
  const arcReveal =
    p >= finalScene.startProgress
      ? (1 - hideBlend) * scene.arcReveal
      : smoothstep(0.09, 0.34, p)

  return {
    ambientIntensity: scene.lighting.ambient,
    keyLightIntensity: scene.lighting.key,
    fillLightIntensity: scene.lighting.fill,
    // The final horizon keeps the planet visible while its nodes and arcs fade.
    planetOpacity: Math.max(PLANET_MIN_OPACITY, scene.planetOpacity),
    nodeReveal,
    arcReveal,
    starOpacity: scene.starOpacity,
  }
}

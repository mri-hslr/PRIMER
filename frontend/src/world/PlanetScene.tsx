import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react"
import { useFrame, useThree } from "@react-three/fiber"
import {
  AdditiveBlending,
  BackSide,
  BufferAttribute,
  BufferGeometry,
  CatmullRomCurve3,
  FogExp2,
  Group,
  LineBasicMaterial,
  Line as ThreeLine,
  Quaternion,
  RingGeometry,
  ShaderMaterial,
  SphereGeometry,
  Vector3,
} from "three"
import type { WorldConcept } from "./types"
import type { WorldComposition, WorldMode } from "./WorldSceneContext"
import { WorldCameraController } from "./camera/WorldCameraController"
import { ExploreScene, getExploreSceneVisuals } from "./scenes/ExploreScene"
import { JournalScene, getJournalSceneVisuals } from "./scenes/JournalScene"
import { LandingScene, getLandingSceneVisuals } from "./scenes/LandingScene"
import { PracticeScene, getPracticeSceneVisuals } from "./scenes/PracticeScene"
import { ReviewScene, getReviewSceneVisuals } from "./scenes/ReviewScene"
import { TutorScene, getTutorSceneVisuals } from "./scenes/TutorScene"
import type { SceneVisualState } from "./scenes/LandingScene"
import type { WorldRouteTransition } from "./WorldSceneContext"
import { coordinatesFor } from "./graph"
import { readColorToken } from "@/styles/readToken"
import { MOTION } from "@/motion/tokens"
import { getConceptStatusColor } from "@/world/final/conceptStatus"

const RADIUS = 1.55
const INDIGO = readColorToken("--indigo")
const PLANET_VIOLET = readColorToken("--planet-violet")
const LAVENDER = readColorToken("--lavender")
const LILAC = readColorToken("--lilac")
const ROSE = readColorToken("--rose")
const DAY = readColorToken("--day")
const NODE_WHITE = readColorToken("--day-muted")
const STARLIGHT = readColorToken("--starlight")
const SUN = LAVENDER
const ARC_MUTED = NODE_WHITE
const JourneySetPieces = lazy(() => import("./journey/JourneySetPieces"))

function hexRgb(color: string): [number, number, number] {
  if (!/^#[\da-f]{6}$/i.test(color)) return [0, 0, 0]
  const value = Number.parseInt(color.slice(1), 16)
  return [((value >> 16) & 255) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255]
}

const glslColor = (color: string) =>
  `vec3(${hexRgb(color)
    .map((v) => v.toFixed(4))
    .join(",")})`

const ATMOSPHERE_VERTEX = `
  varying vec3 vNormalWorld;
  varying vec3 vViewDir;
  void main() {
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vNormalWorld = normalize(mat3(modelMatrix) * normal);
    vViewDir = normalize(cameraPosition - worldPos.xyz);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`

const ATMOSPHERE_FRAGMENT = `
  uniform float uOpacity;
  varying vec3 vNormalWorld;
  varying vec3 vViewDir;
  void main() {
    float rim = pow(clamp(1.0 - abs(dot(normalize(vNormalWorld), normalize(vViewDir))), 0.0, 1.0), 3.4);
    vec3 rimColor = mix(${glslColor(ROSE)}, ${glslColor(LILAC)}, 0.58);
    gl_FragColor = vec4(rimColor, rim * 0.14 * uOpacity);
  }
`

const PLANET_VERTEX = `
  varying vec3 vNormalWorld;
  varying vec3 vViewDir;
  varying vec3 vPlanetPosition;
  void main() {
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vNormalWorld = normalize(mat3(modelMatrix) * normal);
    vViewDir = normalize(cameraPosition - worldPos.xyz);
    vPlanetPosition = normalize(position);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`

const PLANET_FRAGMENT = `
  uniform float uOpacity;
  uniform float uIllumination;
  uniform vec3 uLightDirection;
  varying vec3 vNormalWorld;
  varying vec3 vViewDir;
  varying vec3 vPlanetPosition;

  float hashNoise(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
  }

  float noise3(vec3 p) {
    vec3 cell = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hashNoise(cell + vec3(0.0, 0.0, 0.0));
    float b = hashNoise(cell + vec3(1.0, 0.0, 0.0));
    float c = hashNoise(cell + vec3(0.0, 1.0, 0.0));
    float d = hashNoise(cell + vec3(1.0, 1.0, 0.0));
    float e = hashNoise(cell + vec3(0.0, 0.0, 1.0));
    float f1 = hashNoise(cell + vec3(1.0, 0.0, 1.0));
    float g = hashNoise(cell + vec3(0.0, 1.0, 1.0));
    float h = hashNoise(cell + vec3(1.0, 1.0, 1.0));
    return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y), mix(mix(e, f1, f.x), mix(g, h, f.x), f.y), f.z);
  }

  float cloudField(vec3 p) {
    // Slowly warped 3D noise makes broad, soft cloud swirls instead of latitude stripes.
    vec3 warp = vec3(
      noise3(p * 1.35 + vec3(3.2, 1.7, 0.4)),
      noise3(p * 1.35 + vec3(0.6, 4.1, 2.3)),
      noise3(p * 1.35 + vec3(2.4, 0.8, 5.2))
    ) - 0.5;
    vec3 q = p + warp * 0.52;
    float broad = noise3(q * 2.0);
    float cloud = noise3(q * 4.3 + vec3(1.7, 3.1, 0.8));
    float wisps = noise3(q * 8.0 + vec3(4.2, 0.5, 2.7));
    return clamp(broad * 0.58 + cloud * 0.32 + wisps * 0.10, 0.0, 1.0);
  }

  void main() {
    vec3 p = normalize(vPlanetPosition);
    float broadCloud = cloudField(p * 1.25);
    vec3 driftedPosition = p * 2.75 + vec3(broadCloud * 0.26, broadCloud * 0.18, -broadCloud * 0.22);
    float cloud = cloudField(driftedPosition);
    float fineCloud = cloudField(p * 5.2 + vec3(cloud * 0.20, 1.2, broadCloud * 0.16));
    float wispyLayer = cloudField(p * vec3(8.5, 5.6, 8.5) + vec3(fineCloud * 0.12, cloud * 0.08, 0.6));
    float atmosphere = clamp(broadCloud * 0.58 + cloud * 0.42, 0.0, 1.0);

    // Broad, softly blended pink and lilac regions dominate the day side.
    // Fine detail only modulates the cloud edges; it does not create marbling.
    vec3 color = mix(${glslColor(LILAC)}, ${glslColor(ROSE)}, smoothstep(0.27, 0.72, atmosphere));
    color = mix(color, ${glslColor(LAVENDER)}, smoothstep(0.36, 0.66, cloud) * 0.30);
    color = mix(color, ${glslColor(LILAC)}, smoothstep(0.52, 0.77, fineCloud) * 0.20);
    color = mix(color, ${glslColor(ROSE)}, smoothstep(0.39, 0.66, broadCloud) * 0.14);
    float cloudTexture = (fineCloud - 0.5) * 0.10 + (wispyLayer - 0.5) * 0.055;
    color *= 1.0 + cloudTexture;
    vec3 stormCenter = normalize(vec3(0.24, 0.22, 1.0));
    vec3 stormOffset = p - stormCenter;
    float stormRadius = length(stormOffset);
    float stormCurl = 0.5 + 0.5 * sin(atan(stormOffset.y, stormOffset.x) * 3.0 + stormRadius * 25.0 + cloud * 1.2);
    float stormLayer = (1.0 - smoothstep(0.025, 0.46, stormRadius)) * smoothstep(0.30, 0.78, stormCurl);
    color = mix(color, ${glslColor(LILAC)}, stormLayer * 0.13);

    vec3 normal = normalize(vNormalWorld);
    vec3 lightDirection = normalize(uLightDirection);
    vec3 viewDirection = normalize(vViewDir);
    float diffuse = dot(normal, lightDirection);
    float daySide = smoothstep(-0.56, 0.38, diffuse);
    vec3 shadow = mix(${glslColor(INDIGO)}, ${glslColor(PLANET_VIOLET)}, 0.38);
    vec3 lit = color * (0.68 + max(diffuse, 0.0) * 0.32);
    color = mix(shadow, lit, daySide);
    vec3 halfVector = normalize(lightDirection + viewDirection);
    float specular = pow(max(dot(normal, halfVector), 0.0), 58.0) * 0.055;
    color += ${glslColor(STARLIGHT)} * specular;
    color += ${glslColor(LAVENDER)} * (0.008 + uIllumination * 0.025);
    gl_FragColor = vec4(color, uOpacity);
  }
`

const PLANET_FRAGMENT_MOBILE = `
  uniform float uOpacity;
  uniform float uIllumination;
  uniform vec3 uLightDirection;
  varying vec3 vNormalWorld;
  varying vec3 vViewDir;
  varying vec3 vPlanetPosition;

  float hashNoise(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
  }

  float noise3(vec3 p) {
    vec3 cell = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hashNoise(cell);
    float b = hashNoise(cell + vec3(1.0, 0.0, 0.0));
    float c = hashNoise(cell + vec3(0.0, 1.0, 0.0));
    float d = hashNoise(cell + vec3(1.0, 1.0, 0.0));
    float e = hashNoise(cell + vec3(0.0, 0.0, 1.0));
    float f1 = hashNoise(cell + vec3(1.0, 0.0, 1.0));
    float g = hashNoise(cell + vec3(0.0, 1.0, 1.0));
    float h = hashNoise(cell + vec3(1.0, 1.0, 1.0));
    return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y), mix(mix(e, f1, f.x), mix(g, h, f.x), f.y), f.z);
  }

  float cloudField(vec3 p) {
    vec3 warp = vec3(noise3(p * 1.3 + vec3(3.2, 1.7, 0.4)), noise3(p * 1.3 + vec3(0.6, 4.1, 2.3)), noise3(p * 1.3 + vec3(2.4, 0.8, 5.2))) - 0.5;
    vec3 q = p + warp * 0.52;
    return clamp(noise3(q * 2.0) * 0.64 + noise3(q * 4.2 + vec3(1.7, 3.1, 0.8)) * 0.36, 0.0, 1.0);
  }

  void main() {
    vec3 p = normalize(vPlanetPosition);
    float broadCloud = cloudField(p * 1.25);
    float cloud = cloudField(p * vec3(2.75, 2.15, 2.75) + vec3(broadCloud * 0.26, 0.18, -broadCloud * 0.22));
    float fineCloud = cloudField(p * 5.0 + vec3(cloud * 0.18, 0.8, broadCloud * 0.16));
    float atmosphere = clamp(broadCloud * 0.58 + cloud * 0.42, 0.0, 1.0);
    vec3 color = mix(${glslColor(LILAC)}, ${glslColor(ROSE)}, smoothstep(0.27, 0.72, atmosphere));
    color = mix(color, ${glslColor(LAVENDER)}, smoothstep(0.35, 0.70, cloud) * 0.36);
    color = mix(color, ${glslColor(LILAC)}, smoothstep(0.54, 0.80, fineCloud) * 0.22);
    color = mix(color, ${glslColor(ROSE)}, smoothstep(0.40, 0.67, broadCloud) * 0.12);
    color *= 1.0 + (fineCloud - 0.5) * 0.08;
    vec3 stormCenter = normalize(vec3(0.24, 0.22, 1.0));
    vec3 stormOffset = p - stormCenter;
    float stormRadius = length(stormOffset);
    float stormCurl = 0.5 + 0.5 * sin(atan(stormOffset.y, stormOffset.x) * 3.0 + stormRadius * 25.0 + cloud * 1.2);
    float stormLayer = (1.0 - smoothstep(0.025, 0.46, stormRadius)) * smoothstep(0.30, 0.78, stormCurl);
    color = mix(color, ${glslColor(LILAC)}, stormLayer * 0.13);

    vec3 normal = normalize(vNormalWorld);
    vec3 lightDirection = normalize(uLightDirection);
    vec3 viewDirection = normalize(vViewDir);
    float diffuse = dot(normal, lightDirection);
    float daySide = smoothstep(-0.56, 0.38, diffuse);
    vec3 shadow = mix(${glslColor(INDIGO)}, ${glslColor(PLANET_VIOLET)}, 0.38);
    vec3 lit = color * (0.68 + max(diffuse, 0.0) * 0.32);
    color = mix(shadow, lit, daySide);
    vec3 halfVector = normalize(lightDirection + viewDirection);
    color += ${glslColor(STARLIGHT)} * pow(max(dot(normal, halfVector), 0.0), 58.0) * 0.045;
    color += ${glslColor(LAVENDER)} * (0.008 + uIllumination * 0.025);
    gl_FragColor = vec4(color, uOpacity);
  }
`

function surfacePoint(conceptId: string, radius = RADIUS + 0.025) {
  const [x, y, z] = coordinatesFor(conceptId)
  return new Vector3(x * radius, y * radius, z * radius)
}

// Shared, reusable geometries across all 19 concept nodes
const SHARED_NODE_CORE = new SphereGeometry(0.034, 12, 10)
const SHARED_NODE_HALO = new RingGeometry(0.068, 0.088, 28)
const SHARED_NODE_SELECT = new RingGeometry(0.105, 0.122, 32)
const SHARED_UP = new Vector3(0, 1, 0)
const SHARED_Z = new Vector3(0, 0, 1)

interface PrerequisiteArcProps {
  fromId: string
  toId: string
  color: string
  opacity: number
  visibleProgress: number
}

function PrerequisiteArc({ fromId, toId, color, opacity, visibleProgress }: PrerequisiteArcProps) {
  const lineObject = useMemo(() => {
    const start = surfacePoint(fromId, RADIUS + 0.012).normalize()
    const end = surfacePoint(toId, RADIUS + 0.012).normalize()
    const arc = new Quaternion().setFromUnitVectors(start, end)
    const segments = 28
    const points: Vector3[] = []
    for (let i = 0; i <= segments; i += 1) {
      const t = i / segments
      const turn = new Quaternion().identity().slerp(arc, t)
      const lift = Math.sin(t * Math.PI) * 0.055
      points.push(start.clone().applyQuaternion(turn).multiplyScalar(RADIUS + 0.014 + lift))
    }
    const curve = new CatmullRomCurve3(points)
    const sampled = curve.getPoints(32)
    const geometry = new BufferGeometry().setFromPoints(sampled)
    const material = new LineBasicMaterial({
      color,
      transparent: true,
      opacity,
      depthWrite: false,
      toneMapped: false,
    })
    return new ThreeLine(geometry, material)
  }, [fromId, toId, color, opacity])

  useEffect(() => {
    return () => {
      lineObject.geometry.dispose()
      ;(lineObject.material as LineBasicMaterial).dispose()
    }
  }, [lineObject])

  useEffect(() => {
    const total = lineObject.geometry.attributes.position.count
    lineObject.geometry.setDrawRange(0, Math.max(0, Math.floor(total * visibleProgress)))
    // eslint-disable-next-line react-hooks/immutability -- Three.js line draw state is updated imperatively after render.
    ;(lineObject.material as LineBasicMaterial).opacity = opacity
    ;(lineObject.material as LineBasicMaterial).color.set(color)
  }, [color, lineObject, opacity, visibleProgress])

  return <primitive object={lineObject} />
}

interface ConceptNodeProps {
  concept: WorldConcept
  selected: boolean
  hovered: boolean
  demo: boolean
  reveal: number
  onSelect: (id: string) => void
  onHover: (id: string | null) => void
}

function ConceptNode({ concept, selected, hovered, demo, reveal, onSelect, onHover }: ConceptNodeProps) {
  const position = useMemo(() => surfacePoint(concept.concept_id, RADIUS + 0.025), [concept.concept_id])
  const normal = useMemo(() => new Vector3(...coordinatesFor(concept.concept_id)).normalize(), [concept.concept_id])
  const nodeQuat = useMemo(() => new Quaternion().setFromUnitVectors(SHARED_UP, normal), [normal])
  const ringQuat = useMemo(() => new Quaternion().setFromUnitVectors(SHARED_Z, normal), [normal])
  const ringPos = useMemo(() => normal.clone().multiplyScalar(RADIUS + 0.016), [normal])

  const isLocked = !demo && concept.status === "not_explored"
  const color = demo ? NODE_WHITE : getConceptStatusColor(concept.status ?? "not_explored")
  const scale = reveal * (selected ? 1.32 : hovered ? 1.22 : isLocked ? 0.84 : 1)

  if (reveal <= 0.01) return null

  return (
    <group>
      <group
        position={position}
        quaternion={nodeQuat}
        scale={scale}
        onPointerOver={(event) => {
          event.stopPropagation()
          if (event.pointerType === "mouse") onHover(concept.concept_id)
        }}
        onPointerOut={(event) => {
          event.stopPropagation()
          if (event.pointerType === "mouse") onHover(null)
        }}
        onClick={(event) => {
          event.stopPropagation()
          onSelect(concept.concept_id)
        }}
      >
        <mesh geometry={SHARED_NODE_CORE}>
          <meshStandardMaterial
            color={color}
            emissive={color}
            emissiveIntensity={selected ? 0.85 : hovered ? 0.65 : isLocked ? 0.1 : 0.4}
            roughness={0.35}
            metalness={0.1}
            transparent={isLocked}
            opacity={isLocked ? 0.48 : 1}
          />
        </mesh>
      </group>

      {(selected || hovered) && (
        <mesh position={ringPos} quaternion={ringQuat} geometry={selected ? SHARED_NODE_SELECT : SHARED_NODE_HALO}>
          <meshBasicMaterial
            color={selected ? SUN : color}
            transparent
            opacity={selected ? 0.92 : hovered ? 0.72 : 0.34}
            side={2}
            depthWrite={false}
            toneMapped={false}
          />
        </mesh>
      )}
    </group>
  )
}

function Starfield({ progress, opacity }: { progress: number; opacity: number }) {
  const geometry = useMemo(() => {
    const count = 260
    const positions = new Float32Array(count * 3)
    for (let i = 0; i < count; i += 1) {
      const y = 1 - (2 * (i + 0.5)) / count
      const radius = Math.sqrt(1 - y * y)
      const theta = i * Math.PI * (3 - Math.sqrt(5))
      const offset = i * 3
      const dist = 20 + (i % 7) * 1.4
      positions[offset] = Math.cos(theta) * radius * dist
      positions[offset + 1] = y * dist
      positions[offset + 2] = Math.sin(theta) * radius * dist
    }
    const geo = new BufferGeometry()
    geo.setAttribute("position", new BufferAttribute(positions, 3))
    return geo
  }, [])

  useEffect(() => () => geometry.dispose(), [geometry])

  return (
    <points geometry={geometry} rotation={[0, progress * 0.08, 0]}>
      <pointsMaterial
        color={STARLIGHT}
        size={0.042}
        sizeAttenuation
        transparent
        opacity={opacity}
        depthWrite={false}
      />
    </points>
  )
}

export function WorldSceneContent({
  concepts,
  selectedId,
  progress,
  composition,
  worldMode,
  routeTransition,
  demo,
  illumination,
  reducedMotion,
  finalSectionActive,
  onSelect,
  onEnterExplore,
  onSceneReady,
  onRouteTransitionComplete,
  onHover,
  onFps,
  onFogDensity,
  onInstanceCount,
  onCameraTelemetry,
}: {
  concepts: WorldConcept[]
  selectedId: string | null
  progress: number
  composition: WorldComposition
  worldMode: WorldMode
  routeTransition: WorldRouteTransition | null
  demo: boolean
  illumination: number
  reducedMotion: boolean
  finalSectionActive?: boolean
  onSelect: (id: string) => void
  onEnterExplore: () => void
  onSceneReady: () => void
  onRouteTransitionComplete: (id: number) => void
  onHover: (id: string | null) => void
  onFps?: (fps: number) => void
  onFogDensity?: (density: number) => void
  onInstanceCount?: (count: number) => void
  onCameraTelemetry?: (position: readonly [number, number, number]) => void
}) {
  const rootRef = useRef<Group>(null)
  const globeGroupRef = useRef<Group>(null)
  const fogRef = useRef<FogExp2>(null)
  const fadeAmount = useRef(1)
  const progressRef = useRef(progress)
  const targetRot = useRef({ x: 0, y: 0 })
  const currentRot = useRef({ x: 0, y: 0 })
  const drag = useRef<{
    pointerId: number
    x: number
    y: number
    startX: number
    startY: number
    moved: boolean
  } | null>(null)
  const suppressClick = useRef(false)
  const cameraController = useMemo(() => new WorldCameraController(), [])
  const cameraPositionScratch = useRef<[number, number, number]>([0, 0.14, 7.8])
  const [hoveredId, setHoveredId] = useState<string | null>(null)
  const { camera, invalidate, size, gl } = useThree()

  const mobile = size.width <= 700
  const canExplore = composition === "landing" || composition === "explore"
  const journeyActive = composition === "landing" && worldMode === "overview"
  const visuals = useMemo<SceneVisualState>(() => {
    switch (composition) {
      case "explore": return getExploreSceneVisuals(progress, worldMode !== "overview", Boolean(finalSectionActive))
      case "practice": return getPracticeSceneVisuals()
      case "journal": return getJournalSceneVisuals()
      case "review": return getReviewSceneVisuals()
      case "tutor": return getTutorSceneVisuals()
      case "landing": return getLandingSceneVisuals(progress, Boolean(finalSectionActive))
      case "auth": return { ambientIntensity: 0.45, keyLightIntensity: 0.38, fillLightIntensity: 0.24, planetOpacity: 0, nodeReveal: 0, arcReveal: 0, starOpacity: 0.3 }
    }
  }, [composition, finalSectionActive, progress, worldMode])

  const sphereGeometry = useMemo(() => new SphereGeometry(RADIUS, mobile ? 48 : 64, mobile ? 36 : 48), [mobile])
  const atmosphereGeometry = useMemo(
    () => new SphereGeometry(RADIUS * 1.055, mobile ? 36 : 48, mobile ? 24 : 36),
    [mobile],
  )

  const globeMaterial = useMemo(
    () =>
      new ShaderMaterial({
        vertexShader: PLANET_VERTEX,
        fragmentShader: mobile ? PLANET_FRAGMENT_MOBILE : PLANET_FRAGMENT,
        transparent: true,
        uniforms: {
          uOpacity: { value: 1 },
          uIllumination: { value: 0.35 },
          uLightDirection: { value: new Vector3(-0.38, 0.52, 0.76).normalize() },
        },
      }),
    [mobile],
  )

  const atmosphereMaterial = useMemo(
    () =>
      new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: AdditiveBlending,
        side: BackSide,
        uniforms: {
          uOpacity: { value: 1 },
        },
        vertexShader: ATMOSPHERE_VERTEX,
        fragmentShader: ATMOSPHERE_FRAGMENT,
      }),
    [],
  )

  useEffect(() => {
    return () => {
      sphereGeometry.dispose()
      atmosphereGeometry.dispose()
      globeMaterial.dispose()
      atmosphereMaterial.dispose()
      cameraController.dispose()
    }
  }, [atmosphereGeometry, atmosphereMaterial, cameraController, globeMaterial, sphereGeometry])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/immutability -- Shader uniforms are imperative render inputs.
    globeMaterial.uniforms.uIllumination.value = Math.max(0, Math.min(1, illumination))
    invalidate()
  }, [globeMaterial, illumination, invalidate])

  const edges = useMemo(
    () =>
      concepts.flatMap((concept) =>
        concept.prerequisites.flatMap((id) => {
          const prerequisite = concepts.find((candidate) => candidate.concept_id === id)
          return prerequisite ? [{ prerequisite, concept }] : []
        }),
      ),
    [concepts],
  )

  const handleNodeHover = useCallback(
    (id: string | null) => {
      setHoveredId(id)
      onHover(id)
      invalidate()
    },
    [invalidate, onHover],
  )

  const selectNode = useCallback(
    (id: string) => {
      if (suppressClick.current) {
        suppressClick.current = false
        return
      }
      if (canExplore) onSelect(id)
    },
    [canExplore, onSelect],
  )

  const enterFromGlobeClick = useCallback(() => {
    if (suppressClick.current) {
      suppressClick.current = false
      return
    }
    if (canExplore && worldMode === "overview") onEnterExplore()
  }, [canExplore, onEnterExplore, worldMode])

  useEffect(() => {
    progressRef.current = progress
    invalidate()
  }, [invalidate, progress])

  useEffect(() => {
    if (routeTransition) invalidate()
  }, [invalidate, routeTransition])

  useEffect(() => {
    if (journeyActive) return
    if (fogRef.current) fogRef.current.density = 0.015
    onFogDensity?.(0)
    invalidate()
  }, [invalidate, journeyActive, onFogDensity])

  const handleFogDensity = useCallback((density: number) => {
    if (fogRef.current) fogRef.current.density = 0.015 + density * 0.14
    onFogDensity?.(density)
  }, [onFogDensity])

  // Signal scene readiness once mounted
  useEffect(() => {
    onSceneReady()
  }, [onSceneReady])

  // Drag, wheel zoom, reset, and zoom button events
  useEffect(() => {
    const canvas = gl.domElement
    let clearClickTimer = 0

    const onDown = (event: PointerEvent) => {
      if (!canExplore) return
      if (!event.isPrimary || (event.pointerType === "mouse" && event.button !== 0)) return
      drag.current = {
        pointerId: event.pointerId,
        x: event.clientX,
        y: event.clientY,
        startX: event.clientX,
        startY: event.clientY,
        moved: false,
      }
      try {
        canvas.setPointerCapture(event.pointerId)
      } catch {
        // Ignore if pointer capture is unsupported
      }
    }

    const onMove = (event: PointerEvent) => {
      const active = drag.current
      if (!active || active.pointerId !== event.pointerId) return
      const dx = event.clientX - active.x
      const dy = event.clientY - active.y
      active.x = event.clientX
      active.y = event.clientY
      if (Math.hypot(event.clientX - active.startX, event.clientY - active.startY) > 5) {
        active.moved = true
      }
      if (active.moved) {
        suppressClick.current = true
        targetRot.current.y += dx * 0.0065
        if (event.pointerType === "mouse" || worldMode !== "overview") {
          targetRot.current.x = Math.max(-0.85, Math.min(0.85, targetRot.current.x + dy * 0.005))
        }
        if (event.cancelable && event.pointerType === "touch" && (worldMode !== "overview" || Math.abs(dx) > Math.abs(dy))) {
          event.preventDefault()
        }
        window.dispatchEvent(new CustomEvent("primer:world-interaction", { detail: { active: true } }))
        invalidate()
      }
    }

    const onUp = (event: PointerEvent) => {
      if (drag.current?.pointerId !== event.pointerId) return
      const moved = drag.current.moved
      drag.current = null
      if (moved) {
        window.dispatchEvent(new CustomEvent("primer:world-interaction", { detail: { active: false } }))
        clearTimeout(clearClickTimer)
        clearClickTimer = window.setTimeout(() => {
          suppressClick.current = false
        }, 20)
      }
    }

    const onWheel = (event: WheelEvent) => {
      if (worldMode === "overview" && !event.ctrlKey && !event.metaKey) return
      event.preventDefault()
      cameraController.applyZoomDelta(Math.sign(event.deltaY) * 0.28)
      invalidate()
    }

    const onReset = () => {
      cameraController.resetView()
      targetRot.current.x = 0
      targetRot.current.y = 0
      invalidate()
    }

    const onZoom = (event: Event) => {
      const delta = (event as CustomEvent<{ delta?: number }>).detail?.delta
      if (typeof delta !== "number") return
      cameraController.applyZoomDelta(delta)
      invalidate()
    }

    canvas.addEventListener("pointerdown", onDown)
    canvas.addEventListener("pointermove", onMove, { passive: false })
    canvas.addEventListener("pointerup", onUp)
    canvas.addEventListener("pointercancel", onUp)
    canvas.addEventListener("wheel", onWheel, { passive: false })
    window.addEventListener("primer:world-reset", onReset)
    window.addEventListener("primer:world-zoom", onZoom)

    return () => {
      clearTimeout(clearClickTimer)
      canvas.removeEventListener("pointerdown", onDown)
      canvas.removeEventListener("pointermove", onMove)
      canvas.removeEventListener("pointerup", onUp)
      canvas.removeEventListener("pointercancel", onUp)
      canvas.removeEventListener("wheel", onWheel)
      window.removeEventListener("primer:world-reset", onReset)
      window.removeEventListener("primer:world-zoom", onZoom)
    }
  }, [cameraController, canExplore, gl, invalidate, worldMode])

  useEffect(() => {
    cameraController.setFocusSelected(selectedId, reducedMotion, invalidate)
  }, [cameraController, invalidate, reducedMotion, selectedId])

  useEffect(() => {
    const target = worldMode === "entering" || worldMode === "immersive" ? 1 : 0
    cameraController.setImmersive(Boolean(target), reducedMotion, invalidate)
  }, [cameraController, invalidate, reducedMotion, worldMode])

  // The camera controller is the only writer of camera position, orientation, and FOV.
  /* eslint-disable react-hooks/immutability */
  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05)
    let needsNextFrame = false

    if (rootRef.current) {
      if (!reducedMotion && !selectedId && !drag.current && canExplore && worldMode === "overview" && !finalSectionActive && !routeTransition) {
        targetRot.current.y += dt * (Math.PI * 2) / 140
      }
      const rotAlpha = 1 - Math.exp(-MOTION.world.rotationDamping * dt)
      currentRot.current.x += (targetRot.current.x - currentRot.current.x) * rotAlpha
      currentRot.current.y += (targetRot.current.y - currentRot.current.y) * rotAlpha
      const storyProgress = canExplore && worldMode === "overview" ? progressRef.current : 0
      rootRef.current.rotation.x = currentRot.current.x + Math.sin(storyProgress * Math.PI) * 0.045
      rootRef.current.rotation.y = currentRot.current.y + storyProgress * 0.24
      if (Math.abs(targetRot.current.x - currentRot.current.x) > 0.0005 || Math.abs(targetRot.current.y - currentRot.current.y) > 0.0005) {
        needsNextFrame = true
      }
    }

    const targetFade = visuals.planetOpacity
    fadeAmount.current += (targetFade - fadeAmount.current) * (1 - Math.exp(-8 * dt))
    if (Math.abs(targetFade - fadeAmount.current) > 0.004) needsNextFrame = true
    globeMaterial.uniforms.uOpacity.value = fadeAmount.current
    atmosphereMaterial.uniforms.uOpacity.value = fadeAmount.current
    if (globeGroupRef.current) {
      const baseScale = mobile ? 0.8 : 1
      globeGroupRef.current.scale.setScalar(baseScale * (0.88 + 0.12 * fadeAmount.current))
      const storyProgress = canExplore ? progressRef.current : 0
      globeGroupRef.current.position.x = Math.sin(storyProgress * Math.PI) * 0.09
      globeGroupRef.current.position.y = Math.sin(storyProgress * Math.PI * 2) * 0.035
      globeGroupRef.current.visible = fadeAmount.current > 0.015
    }
    const cameraState = cameraController.update({
      dt,
      camera: camera as import("three").PerspectiveCamera,
      globeRoot: rootRef.current,
      composition,
      worldMode,
      scrollProgress: progressRef.current,
      selectedId,
      routeTransition,
      reducedMotion,
    })
    if (onCameraTelemetry) {
      cameraPositionScratch.current[0] = camera.position.x
      cameraPositionScratch.current[1] = camera.position.y
      cameraPositionScratch.current[2] = camera.position.z
      onCameraTelemetry(cameraPositionScratch.current)
    }
    needsNextFrame ||= cameraState.needsNextFrame
    if (cameraState.routeCompleteId !== null) onRouteTransitionComplete(cameraState.routeCompleteId)

    const tutorSetPieceActive = journeyActive && !reducedMotion && progressRef.current > 0.66 && progressRef.current < 0.86
    if (tutorSetPieceActive) needsNextFrame = true

    if (onFps && state.clock.elapsedTime % 0.25 < dt) {
      onFps(Math.round(1 / Math.max(dt, 0.001)))
    }
    if (needsNextFrame) invalidate()
  })
  /* eslint-enable react-hooks/immutability */

  const arcReveal = worldMode !== "overview" ? 1 : visuals.arcReveal
  const nodeReveal = worldMode !== "overview" ? 1 : visuals.nodeReveal

  return (
    <>
      <fogExp2 ref={fogRef} attach="fog" args={[DAY, 0.015]} />
      <Starfield progress={progress} opacity={visuals.starOpacity} />
      {composition === "explore" ? <ExploreScene visuals={visuals} /> :
        composition === "practice" ? <PracticeScene visuals={visuals} /> :
          composition === "journal" ? <JournalScene visuals={visuals} /> :
            composition === "review" ? <ReviewScene visuals={visuals} /> :
              composition === "tutor" ? <TutorScene visuals={visuals} /> :
                <LandingScene visuals={visuals} />}

      {journeyActive && (
        <Suspense fallback={null}>
          <JourneySetPieces
            concepts={concepts}
            progress={progress}
            mobile={mobile}
            reducedMotion={reducedMotion}
            globeRootRef={rootRef}
            onFogChange={handleFogDensity}
            onInstanceCount={onInstanceCount}
          />
        </Suspense>
      )}

      <group ref={globeGroupRef}>
        <group ref={rootRef}>
          <mesh
            geometry={sphereGeometry}
            material={globeMaterial}
            onPointerOver={(event) => event.stopPropagation()}
            onClick={
              canExplore
                ? (event) => {
                    event.stopPropagation()
                    enterFromGlobeClick()
                  }
                : undefined
            }
          />
          <mesh geometry={atmosphereGeometry} material={atmosphereMaterial} />

          {edges.map(({ prerequisite, concept }) => {
            const isActive =
              hoveredId === concept.concept_id ||
              hoveredId === prerequisite.concept_id ||
              selectedId === concept.concept_id ||
              selectedId === prerequisite.concept_id
            const edgeColor = isActive ? DAY : ARC_MUTED
            const edgeOpacity = isActive
              ? 0.82
              : !demo && concept.status === "not_explored"
                ? 0.28
                : 0.58

            return (
              <PrerequisiteArc
                key={`${prerequisite.concept_id}-${concept.concept_id}`}
                fromId={prerequisite.concept_id}
                toId={concept.concept_id}
                color={edgeColor}
                opacity={edgeOpacity}
                visibleProgress={arcReveal}
              />
            )
          })}

          {concepts.map((concept) => (
            <ConceptNode
              key={concept.concept_id}
              concept={concept}
              selected={selectedId === concept.concept_id}
              hovered={hoveredId === concept.concept_id}
              demo={demo}
              reveal={nodeReveal}
              onSelect={selectNode}
              onHover={handleNodeHover}
            />
          ))}
        </group>
      </group>
    </>
  )
}


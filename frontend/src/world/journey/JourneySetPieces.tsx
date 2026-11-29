import { useEffect, useMemo, useRef, type RefObject } from "react"
import { useFrame } from "@react-three/fiber"
import {
  AdditiveBlending,
  Color,
  DoubleSide,
  Group,
  InstancedBufferAttribute,
  InstancedMesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  OctahedronGeometry,
  PlaneGeometry,
  RingGeometry,
  SphereGeometry,
  ShaderMaterial,
  TorusGeometry,
} from "three"
import type { WorldConcept } from "@/world/types"
import { coordinatesFor } from "@/world/graph"
import { readColorToken } from "@/styles/readToken"
import { smoothstep } from "@/world/camera/cameraTransitions"
import {
  sampleBeatState,
  type BeatSampleState,
} from "@/world/motion/narrativeConfig"

const PLANET_RADIUS = 1.55
const OUTER_RING_RADIUS = 1.75
const INNER_RING_RADIUS = 1.05

const BEAT_STATE_SCRATCH: BeatSampleState = {
  fogDensity: 0.16,
  setPieces: { cluster: 1, shards: 0, ring: 0, core: 0, tutor: 0, shatter: 0 },
}

const LAVENDER = new Color(readColorToken("--lavender"))
const DUSTY_ROSE = new Color(readColorToken("--rose"))
const ORCHID = new Color(readColorToken("--lilac"))
const DAY_WHITE = new Color(readColorToken("--day"))
const VIOLET = new Color(readColorToken("--planet-violet"))

function glslColor(color: Color) {
  return `vec3(${color.r.toFixed(4)}, ${color.g.toFixed(4)}, ${color.b.toFixed(4)})`
}

const PEDESTAL_VERTEX = `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`

const PEDESTAL_FRAGMENT = `
  uniform float uTime;
  uniform float uProgress;
  uniform float uOpacity;
  varying vec2 vUv;

  void main() {
    vec2 centered = (vUv - 0.5) * 2.0;
    float dist = length(centered);
    if (dist > 1.0) discard;

    float wave = sin(dist * 26.0 - uTime * 2.4 - uProgress * 12.0) * 0.5 + 0.5;
    float ringMask = smoothstep(0.15, 0.92, 1.0 - dist) * pow(wave, 3.0);
    float rim = smoothstep(0.84, 0.96, dist) * (1.0 - smoothstep(0.96, 1.0, dist));

    vec3 col = mix(${glslColor(VIOLET)}, ${glslColor(DUSTY_ROSE)}, dist * 0.5 + 0.25);
    col = mix(col, ${glslColor(DAY_WHITE)}, rim * 0.7 + ringMask * 0.45);

    float alpha = (ringMask * 0.48 + rim * 0.65 + (1.0 - dist) * 0.12) * uOpacity;
    gl_FragColor = vec4(col, alpha);
  }
`

export interface JourneySetPiecesProps {
  concepts: WorldConcept[]
  progress: number
  mobile: boolean
  reducedMotion: boolean
  globeRootRef: RefObject<Group | null>
  onFogChange?: (fogDensity: number) => void
  onInstanceCount?: (count: number) => void
}

export default function JourneySetPieces({
  concepts,
  progress,
  mobile,
  reducedMotion,
  globeRootRef,
  onFogChange,
  onInstanceCount,
}: JourneySetPiecesProps) {
  const instanceCount = concepts.length
  const shardCount = mobile ? 4 : 10

  const clusterMeshRef = useRef<InstancedMesh>(null)
  const shardMeshRef = useRef<InstancedMesh>(null)
  const ringGroupRef = useRef<Group>(null)
  const coreMeshRef = useRef<import("three").Mesh>(null)
  const tutorGroupRef = useRef<Group>(null)
  const pedestalRef = useRef<import("three").Mesh>(null)
  const lastFogSent = useRef(-1)

  useEffect(() => {
    onInstanceCount?.(instanceCount)
  }, [instanceCount, onInstanceCount])

  const blockGeo = useMemo(() => new SphereGeometry(0.065, 10, 8), [])
  const shardGeo = useMemo(() => new OctahedronGeometry(0.18, 0), [])
  const torusGeo = useMemo(() => new TorusGeometry(OUTER_RING_RADIUS, 0.025, 12, 64), [])
  const innerTorusGeo = useMemo(() => new TorusGeometry(INNER_RING_RADIUS, 0.02, 12, 48), [])
  const coreGeo = useMemo(() => new OctahedronGeometry(0.45, 2), [])
  const tutorOrbGeo = useMemo(() => new OctahedronGeometry(0.55, 1), [])
  const tutorHaloGeo = useMemo(() => new RingGeometry(0.76, 0.84, 48), [])
  const pedestalGeo = useMemo(() => new PlaneGeometry(3.8, 3.8), [])

  const clusterUniforms = useMemo(
    () => ({
      uBeat: { value: progress },
      uClusterW: { value: 1 },
      uRingW: { value: 0 },
      uCoreW: { value: 0 },
      uShatterW: { value: 0 },
      uRingAngle: { value: 0 },
      uGlobeYaw: { value: 0 },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  )

  const blockMaterial = useMemo(() => {
    const mat = new MeshStandardMaterial({
      color: ORCHID,
      emissive: VIOLET,
      emissiveIntensity: 0.35,
      roughness: 0.32,
      metalness: 0.15,
      transparent: true,
      opacity: 0.92,
    })
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uBeat = clusterUniforms.uBeat
      shader.uniforms.uClusterW = clusterUniforms.uClusterW
      shader.uniforms.uRingW = clusterUniforms.uRingW
      shader.uniforms.uCoreW = clusterUniforms.uCoreW
      shader.uniforms.uShatterW = clusterUniforms.uShatterW
      shader.uniforms.uRingAngle = clusterUniforms.uRingAngle
      shader.uniforms.uGlobeYaw = clusterUniforms.uGlobeYaw

      shader.vertexShader = shader.vertexShader
        .replace(
          "#include <common>",
          `#include <common>
          attribute vec3 aClusterPos;
          attribute vec3 aRingPos;
          attribute vec3 aCorePos;
          attribute vec3 aTutorPos;
          attribute vec3 aShatterVel;
          attribute float aDelay;
          uniform float uBeat;
          uniform float uClusterW;
          uniform float uRingW;
          uniform float uCoreW;
          uniform float uShatterW;
          uniform float uRingAngle;
          uniform float uGlobeYaw;

          vec3 rotateYVec(vec3 p, float ang) {
            float c = cos(ang);
            float s = sin(ang);
            return vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c);
          }`,
        )
        .replace(
          "#include <begin_vertex>",
          `#include <begin_vertex>
          float localBeat = clamp((uBeat - aDelay * 0.03) * 1.03, 0.0, 1.0);
          vec3 clusterRotated = rotateYVec(aClusterPos, uGlobeYaw);
          vec3 ringRotated = rotateYVec(aRingPos, uRingAngle);

          // Real outward shatter with gravity from tutor position (0.84..0.91)
          float tShatter = clamp((localBeat - 0.84) / 0.07, 0.0, 1.0);
          vec3 shatterPos = aTutorPos + aShatterVel * tShatter + vec3(0.0, -4.2, 0.0) * tShatter * tShatter;
          float shatterScale = 1.0 - smoothstep(0.65, 1.0, tShatter);

          // Separate reassemble phase (0.91..0.98) onto planet cluster
          float tReassemble = smoothstep(0.91, 0.98, localBeat);
          vec3 reassemblePos = clusterRotated + vec3(0.0, 0.65 * (1.0 - tReassemble), 0.0);
          float reassembleScale = smoothstep(0.91, 0.96, localBeat);

          float inReassemble = step(0.91, localBeat);
          vec3 shatterOrReassemble = mix(shatterPos, reassemblePos, inReassemble);
          float srScale = mix(shatterScale, reassembleScale, inReassemble);

          float wSum = max(0.0001, uClusterW + uRingW + uCoreW + uShatterW);
          vec3 targetOffset = (
            clusterRotated * uClusterW +
            ringRotated * uRingW +
            aCorePos * uCoreW +
            shatterOrReassemble * uShatterW
          ) / wSum;

          float baseScale = mix(0.65, 1.15, clamp(uClusterW + uRingW, 0.0, 1.0)) * (1.0 - uCoreW * 0.45);
          float finalScale = mix(baseScale, srScale, clamp(uShatterW, 0.0, 1.0));
          transformed = transformed * finalScale + targetOffset;`,
        )
    }
    return mat
  }, [clusterUniforms])

  const shardUniforms = useMemo(
    () => ({
      uBeat: { value: progress },
      uShardW: { value: 0 },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  )

  const shardMaterial = useMemo(() => {
    const mat = new MeshStandardMaterial({
      color: DAY_WHITE,
      emissive: LAVENDER,
      emissiveIntensity: 0.45,
      roughness: 0.25,
      metalness: 0.2,
      transparent: true,
      opacity: 0.85,
    })
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uBeat = shardUniforms.uBeat
      shader.uniforms.uShardW = shardUniforms.uShardW
      shader.vertexShader = shader.vertexShader
        .replace(
          "#include <common>",
          `#include <common>
          attribute vec3 aShardBase;
          attribute float aShardSpeed;
          uniform float uBeat;
          uniform float uShardW;`,
        )
        .replace(
          "#include <begin_vertex>",
          `#include <begin_vertex>
          float passT = clamp((uBeat - 0.16) / 0.18, 0.0, 1.0);
          vec3 drift = aShardBase + vec3(0.0, (passT - 0.5) * 7.5 * aShardSpeed, (passT - 0.5) * 3.0);
          transformed = transformed * uShardW + drift;`,
        )
    }
    return mat
  }, [shardUniforms])

  const pedestalMaterial = useMemo(
    () =>
      new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        side: DoubleSide,
        blending: AdditiveBlending,
        uniforms: {
          uTime: { value: 0 },
          uProgress: { value: 0 },
          uOpacity: { value: 0 },
        },
        vertexShader: PEDESTAL_VERTEX,
        fragmentShader: PEDESTAL_FRAGMENT,
      }),
    [],
  )

  const ringMat = useMemo(
    () =>
      new MeshBasicMaterial({
        color: LAVENDER,
        transparent: true,
        opacity: 0,
        blending: AdditiveBlending,
        depthWrite: false,
      }),
    [],
  )

  const innerRingMat = useMemo(
    () =>
      new MeshBasicMaterial({
        color: DUSTY_ROSE,
        transparent: true,
        opacity: 0,
        blending: AdditiveBlending,
        depthWrite: false,
      }),
    [],
  )

  const coreMat = useMemo(
    () =>
      new MeshBasicMaterial({
        color: DAY_WHITE,
        transparent: true,
        opacity: 0,
        blending: AdditiveBlending,
        depthWrite: false,
      }),
    [],
  )

  const tutorMat = useMemo(
    () =>
      new MeshStandardMaterial({
        color: ORCHID,
        emissive: LAVENDER,
        emissiveIntensity: 0.65,
        wireframe: true,
        transparent: true,
        opacity: 0,
      }),
    [],
  )

  useEffect(() => {
    const aClusterPos = new Float32Array(instanceCount * 3)
    const aRingPos = new Float32Array(instanceCount * 3)
    const aCorePos = new Float32Array(instanceCount * 3)
    const aTutorPos = new Float32Array(instanceCount * 3)
    const aShatterVel = new Float32Array(instanceCount * 3)
    const aDelay = new Float32Array(instanceCount)

    const conceptLen = Math.max(1, concepts.length)
    for (let i = 0; i < instanceCount; i += 1) {
      const c = concepts[i % conceptLen]
      const [nx, ny, nz] = coordinatesFor(c.concept_id)
      const jitter = ((i % 3) - 1) * 0.08
      const rCluster = PLANET_RADIUS + 0.06 + (i % 3) * 0.025
      aClusterPos[i * 3] = nx * rCluster + jitter
      aClusterPos[i * 3 + 1] = ny * rCluster + jitter * 0.6
      aClusterPos[i * 3 + 2] = nz * rCluster

      const angle = (i / instanceCount) * Math.PI * 2
      const ringRadius = i % 2 === 0 ? OUTER_RING_RADIUS : INNER_RING_RADIUS
      aRingPos[i * 3] = Math.cos(angle) * ringRadius
      aRingPos[i * 3 + 1] = ((i % 5) - 2) * 0.04
      aRingPos[i * 3 + 2] = Math.sin(angle) * ringRadius

      aCorePos[i * 3] = Math.cos(angle) * 0.14
      aCorePos[i * 3 + 1] = ((i % 3) - 1) * 0.12
      aCorePos[i * 3 + 2] = Math.sin(angle) * 0.14

      // Start shatter from Tutor orb surface around [0, 0.32, 0]
      aTutorPos[i * 3] = nx * 0.45
      aTutorPos[i * 3 + 1] = 0.32 + ny * 0.45
      aTutorPos[i * 3 + 2] = nz * 0.45

      aShatterVel[i * 3] = nx * 2.2 + Math.cos(angle) * 1.1
      aShatterVel[i * 3 + 1] = 1.6 + (i % 4) * 0.55
      aShatterVel[i * 3 + 2] = nz * 2.2 + Math.sin(angle) * 1.1

      aDelay[i] = (i % 7) / 7
    }

    blockGeo.setAttribute("aClusterPos", new InstancedBufferAttribute(aClusterPos, 3))
    blockGeo.setAttribute("aRingPos", new InstancedBufferAttribute(aRingPos, 3))
    blockGeo.setAttribute("aCorePos", new InstancedBufferAttribute(aCorePos, 3))
    blockGeo.setAttribute("aTutorPos", new InstancedBufferAttribute(aTutorPos, 3))
    blockGeo.setAttribute("aShatterVel", new InstancedBufferAttribute(aShatterVel, 3))
    blockGeo.setAttribute("aDelay", new InstancedBufferAttribute(aDelay, 1))

    const aShardBase = new Float32Array(shardCount * 3)
    const aShardSpeed = new Float32Array(shardCount)
    for (let i = 0; i < shardCount; i += 1) {
      const side = i % 2 === 0 ? -1 : 1
      aShardBase[i * 3] = side * (0.9 + (i % 3) * 0.55)
      aShardBase[i * 3 + 1] = ((i % 4) - 1.5) * 0.5
      aShardBase[i * 3 + 2] = 4.2 + (i % 3) * 1.1
      aShardSpeed[i] = 0.8 + (i % 3) * 0.35
    }
    shardGeo.setAttribute("aShardBase", new InstancedBufferAttribute(aShardBase, 3))
    shardGeo.setAttribute("aShardSpeed", new InstancedBufferAttribute(aShardSpeed, 1))
  }, [blockGeo, concepts, instanceCount, shardCount, shardGeo])

  useEffect(() => {
    return () => {
      blockGeo.dispose()
      shardGeo.dispose()
      torusGeo.dispose()
      innerTorusGeo.dispose()
      coreGeo.dispose()
      tutorOrbGeo.dispose()
      tutorHaloGeo.dispose()
      pedestalGeo.dispose()
      blockMaterial.dispose()
      shardMaterial.dispose()
      pedestalMaterial.dispose()
      ringMat.dispose()
      innerRingMat.dispose()
      coreMat.dispose()
      tutorMat.dispose()
    }
  }, [
    blockGeo,
    blockMaterial,
    coreGeo,
    coreMat,
    innerRingMat,
    innerTorusGeo,
    pedestalGeo,
    pedestalMaterial,
    ringMat,
    shardGeo,
    shardMaterial,
    torusGeo,
    tutorHaloGeo,
    tutorMat,
    tutorOrbGeo,
  ])

  /* eslint-disable react-hooks/immutability -- Frame updates mutate Three.js resources and caller-owned scratch state. */
  useFrame((state) => {
    sampleBeatState(progress, BEAT_STATE_SCRATCH)
    const w = BEAT_STATE_SCRATCH.setPieces

    if (onFogChange && Math.abs(BEAT_STATE_SCRATCH.fogDensity - lastFogSent.current) > 0.004) {
      lastFogSent.current = BEAT_STATE_SCRATCH.fogDensity
      onFogChange(BEAT_STATE_SCRATCH.fogDensity)
    }

    const ringAngle = progress * Math.PI * 2.2
    clusterUniforms.uBeat.value = progress
    clusterUniforms.uClusterW.value = w.cluster
    clusterUniforms.uRingW.value = w.ring
    clusterUniforms.uCoreW.value = w.core
    clusterUniforms.uShatterW.value = reducedMotion ? 0 : w.shatter
    clusterUniforms.uRingAngle.value = ringAngle
    clusterUniforms.uGlobeYaw.value = globeRootRef.current?.rotation.y ?? 0

    // Fade blocks smoothly with weights and over 0.93..0.97 so nothing pops
    const visibleWeight = w.cluster + w.ring + w.core + (reducedMotion ? 0 : w.shatter)
    const endFade = 1 - smoothstep(0.93, 0.97, progress)
    blockMaterial.opacity = Math.min(0.92, visibleWeight * 0.92) * endFade
    if (clusterMeshRef.current) {
      clusterMeshRef.current.visible = visibleWeight > 0.01 && endFade > 0.005
    }

    shardUniforms.uBeat.value = progress
    shardUniforms.uShardW.value = reducedMotion ? 0 : w.shards
    if (shardMeshRef.current) {
      shardMeshRef.current.visible = !reducedMotion && w.shards > 0.03
    }

    if (ringGroupRef.current) {
      ringGroupRef.current.visible = w.ring > 0.02
      ringGroupRef.current.rotation.z = -ringAngle
      const ringScale = 0.72 + w.ring * 0.28 - w.core * 0.45
      ringGroupRef.current.scale.setScalar(Math.max(0.15, ringScale))
      ringMat.opacity = w.ring * (mobile ? 0.45 : 0.78)
      innerRingMat.opacity = w.ring * (mobile ? 0.38 : 0.65)
    }

    if (coreMeshRef.current) {
      coreMeshRef.current.visible = w.core > 0.02
      const coreScale = 0.35 + w.core * (mobile ? 0.85 : 1.35)
      coreMeshRef.current.scale.setScalar(coreScale)
      coreMat.opacity = w.core * (mobile ? 0.45 : 0.85)
    }

    if (tutorGroupRef.current) {
      tutorGroupRef.current.visible = w.tutor > 0.02
      tutorGroupRef.current.rotation.y = state.clock.elapsedTime * 0.35 + progress * 4.0
      tutorMat.opacity = w.tutor * 0.9
    }

    if (pedestalRef.current) {
      pedestalRef.current.visible = w.tutor > 0.02
      pedestalMaterial.uniforms.uTime.value = state.clock.elapsedTime
      pedestalMaterial.uniforms.uProgress.value = progress
      pedestalMaterial.uniforms.uOpacity.value = w.tutor * 0.32
    }
  })
  /* eslint-enable react-hooks/immutability */

  return (
    <>
      <instancedMesh
        ref={clusterMeshRef}
        args={[blockGeo, blockMaterial, instanceCount]}
        frustumCulled={false}
      />
      <instancedMesh
        ref={shardMeshRef}
        args={[shardGeo, shardMaterial, shardCount]}
        frustumCulled={false}
      />

      <group ref={ringGroupRef} rotation={[Math.PI / 2, 0, 0]} visible={false}>
        <mesh geometry={torusGeo} material={ringMat} />
        <mesh geometry={innerTorusGeo} material={innerRingMat} />
      </group>

      <mesh ref={coreMeshRef} geometry={coreGeo} material={coreMat} visible={false} />

      <group ref={tutorGroupRef} position={[0, 0.32, 0]} visible={false}>
        <mesh geometry={tutorOrbGeo} material={tutorMat} />
        <mesh geometry={tutorHaloGeo} material={innerRingMat} rotation={[Math.PI / 2, 0, 0]} />
      </group>

      <mesh
        ref={pedestalRef}
        geometry={pedestalGeo}
        material={pedestalMaterial}
        position={[0, -0.58, 0]}
        rotation={[-Math.PI / 2, 0, 0]}
        visible={false}
      />
    </>
  )
}

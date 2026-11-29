import { Group, PerspectiveCamera, Vector3 } from "three"
import { gsap } from "gsap"
import type { WorldComposition, WorldMode, WorldRouteTransition } from "@/world/WorldSceneContext"
import { coordinatesFor } from "@/world/graph"
import { MOTION } from "@/motion/tokens"
import { captureCameraPose, dampValue, dampVector, smoothstep } from "./cameraTransitions"
import { DESTINATION_CAMERA_POSES } from "./cameraPresets"
import { getSceneAnchorProgress, getSceneIndexAtProgress, sampleNarrativeCamera } from "@/world/motion/narrativeConfig"

export type CameraOwnerMode = "landing_scroll" | "manual_explore" | "immersive_focus" | "route_transition" | "destination" | "reduced_motion"

type CameraUpdateInput = {
  dt: number
  camera: PerspectiveCamera
  globeRoot: Group | null
  composition: WorldComposition
  worldMode: WorldMode
  scrollProgress: number
  selectedId: string | null
  routeTransition: WorldRouteTransition | null
  reducedMotion: boolean
}

const DEFAULT_UP = new Vector3(0, 1, 0)
const TOP_DOWN_UP = new Vector3(0, 0, -1)

/** The only owner allowed to write the application camera pose. */
export class WorldCameraController {
  private owner: CameraOwnerMode = "landing_scroll"
  private readonly position = new Vector3(0, 0.14, 7.8)
  private readonly look = new Vector3()
  private readonly desiredPosition = new Vector3()
  private readonly desiredLook = new Vector3()
  private readonly focusDirection = new Vector3()
  private readonly scratchDirection = new Vector3()
  private readonly scratchPosition = new Vector3()
  private readonly scratchLook = new Vector3()
  private readonly targetUp = new Vector3(0, 1, 0)
  private readonly focusBlend = { value: 0 }
  private readonly immersiveBlend = { value: 0 }
  private focusTween: gsap.core.Tween | null = null
  private immersiveTween: gsap.core.Tween | null = null
  private cameraProgress = 0
  private zoomOffset = 0
  private targetZoomOffset = 0
  private routeId: number | null = null
  private routeElapsed = 0
  private routeStartPosition = new Vector3()
  private routeStartLook = new Vector3()
  private routeTargetPosition = new Vector3()
  private routeTargetLook = new Vector3()
  private routeDuration = 0
  private completedRouteId: number | null = null

  public getOwner() { return this.owner }

  public setFocusSelected(selectedId: string | null, reducedMotion: boolean, invalidate: () => void) {
    this.focusTween?.kill()
    this.focusTween = gsap.to(this.focusBlend, {
      value: selectedId ? 1 : 0,
      duration: reducedMotion ? 0.14 : MOTION.world.conceptFocus,
      ease: MOTION.cameraEase,
      onUpdate: invalidate,
    })
    if (selectedId) this.focusDirection.set(...coordinatesFor(selectedId)).normalize()
  }

  public setImmersive(active: boolean, reducedMotion: boolean, invalidate: () => void) {
    this.immersiveTween?.kill()
    this.immersiveTween = gsap.to(this.immersiveBlend, {
      value: active ? 1 : 0,
      duration: reducedMotion ? 0.12 : 0.72,
      ease: MOTION.cameraEase,
      onUpdate: invalidate,
    })
  }

  public applyZoomDelta(delta: number) {
    this.targetZoomOffset = Math.max(-1.6, Math.min(2.6, this.targetZoomOffset + delta))
  }

  public resetView() { this.targetZoomOffset = 0 }

  public dispose() {
    this.focusTween?.kill()
    this.immersiveTween?.kill()
    this.focusTween = null
    this.immersiveTween = null
  }

  private beginRoute(input: CameraUpdateInput) {
    const transition = input.routeTransition
    if (!transition || transition.id === this.routeId) return
    this.routeId = transition.id
    this.routeElapsed = 0
    const pose = captureCameraPose(input.camera, this.look)
    this.routeStartPosition.copy(pose.position)
    this.routeStartLook.copy(pose.lookAt)
    const destination = DESTINATION_CAMERA_POSES[transition.destination]
    this.routeTargetPosition.set(...destination.position)
    this.routeTargetLook.set(...destination.lookAt)
    this.routeDuration = input.reducedMotion ? 0.18 : MOTION.route.cameraTravel
  }

  public update(input: CameraUpdateInput): { needsNextFrame: boolean; routeCompleteId: number | null } {
    const { dt, camera, globeRoot, composition, worldMode, scrollProgress, selectedId, routeTransition, reducedMotion } = input
    const delta = Math.min(dt, 0.05)
    const canExplore = composition === "landing" || composition === "explore"
    const hasRouteTransition = Boolean(routeTransition)
    this.beginRoute(input)

    this.zoomOffset = dampValue(this.zoomOffset, this.targetZoomOffset, MOTION.world.cameraDamping, delta)
    let needsNextFrame = Math.abs(this.zoomOffset - this.targetZoomOffset) > 0.001
    let targetFov = 45
    let routeCompleteId: number | null = null

    if (hasRouteTransition && routeTransition) {
      this.owner = reducedMotion ? "reduced_motion" : "route_transition"
      this.routeElapsed += delta
      const t = smoothstep(0, this.routeDuration, this.routeElapsed)
      this.desiredPosition.lerpVectors(this.routeStartPosition, this.routeTargetPosition, t)
      this.desiredLook.lerpVectors(this.routeStartLook, this.routeTargetLook, t)
      if (t < 1) needsNextFrame = true
      else if (this.completedRouteId !== routeTransition.id) {
        this.completedRouteId = routeTransition.id
        routeCompleteId = routeTransition.id
      }
    } else if (canExplore) {
      this.owner = reducedMotion
        ? "reduced_motion"
        : selectedId && this.focusBlend.value > 0.01
          ? "immersive_focus"
          : worldMode !== "overview"
            ? "manual_explore"
            : "landing_scroll"
      const targetProgress = reducedMotion
        ? getSceneAnchorProgress(getSceneIndexAtProgress(scrollProgress))
        : scrollProgress
      this.cameraProgress = dampValue(this.cameraProgress, targetProgress, MOTION.world.cameraDamping, delta)
      if (Math.abs(targetProgress - this.cameraProgress) > 0.0005) needsNextFrame = true
      targetFov = sampleNarrativeCamera(this.cameraProgress, this.desiredPosition, this.desiredLook)

      const immersive = this.immersiveBlend.value
      if (immersive > 0.001) {
        this.scratchDirection.copy(this.desiredPosition).normalize()
        this.scratchPosition.copy(this.scratchDirection).multiplyScalar(4.35 + this.zoomOffset)
        this.desiredPosition.lerp(this.scratchPosition, immersive)
        this.desiredLook.multiplyScalar(1 - immersive)
        targetFov = 42
      } else if (composition === "explore" && Math.abs(this.zoomOffset) > 0.001) {
        const distance = Math.max(2.7, Math.min(8.2, this.desiredPosition.length() + this.zoomOffset))
        this.desiredPosition.normalize().multiplyScalar(distance)
      }

      if (selectedId && globeRoot && this.focusBlend.value > 0.001) {
        this.focusDirection.set(...coordinatesFor(selectedId)).normalize()
        this.scratchDirection.copy(this.focusDirection).applyQuaternion(globeRoot.quaternion).normalize()
        const distance = Math.max(2.9, Math.min(6.2, 3.7 + this.zoomOffset))
        this.scratchPosition.copy(this.scratchDirection).multiplyScalar(distance)
        this.scratchLook.copy(this.scratchDirection).multiplyScalar(0.7)
        this.desiredPosition.lerp(this.scratchPosition, this.focusBlend.value)
        this.desiredLook.lerp(this.scratchLook, this.focusBlend.value)
      }
    } else {
      this.owner = reducedMotion ? "reduced_motion" : "destination"
      const routePose = DESTINATION_CAMERA_POSES[composition]
      this.desiredPosition.set(...routePose.position)
      this.desiredLook.set(...routePose.lookAt)
    }

    const damping = reducedMotion ? 13 : composition === "tutor" ? MOTION.world.tutorCameraDamping : MOTION.world.cameraDamping
    if (!hasRouteTransition) {
      if (dampVector(this.position, this.desiredPosition, damping, delta)) needsNextFrame = true
      if (dampVector(this.look, this.desiredLook, damping, delta)) needsNextFrame = true
    } else {
      this.position.copy(this.desiredPosition)
      this.look.copy(this.desiredLook)
    }

    this.scratchDirection.subVectors(this.position, this.look).normalize()
    const topDown = Math.max(0, Math.min(1, (Math.abs(this.scratchDirection.y) - 0.85) / 0.12))
    this.targetUp.copy(DEFAULT_UP).lerp(TOP_DOWN_UP, topDown).normalize()
    camera.up.lerp(this.targetUp, 1 - Math.exp(-8 * delta)).normalize()
    camera.position.copy(this.position)
    camera.lookAt(this.look)

    if (Math.abs(camera.fov - targetFov) > 0.05) {
      camera.fov = dampValue(camera.fov, targetFov, damping, delta)
      camera.updateProjectionMatrix()
      needsNextFrame = true
    }
    return { needsNextFrame, routeCompleteId }
  }
}

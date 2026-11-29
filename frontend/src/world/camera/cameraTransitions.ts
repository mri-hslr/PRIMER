import type { PerspectiveCamera, Vector3 } from "three"

export type CapturedCameraPose = {
  position: Vector3
  lookAt: Vector3
  fov: number
}

export function captureCameraPose(camera: PerspectiveCamera, currentLook: Vector3): CapturedCameraPose {
  return {
    position: camera.position.clone(),
    lookAt: currentLook.clone(),
    fov: camera.fov,
  }
}

export function dampValue(current: number, target: number, damping: number, dt: number): number {
  const alpha = 1 - Math.exp(-damping * dt)
  return current + (target - current) * alpha
}

export function dampVector(current: Vector3, target: Vector3, damping: number, dt: number): boolean {
  const alpha = 1 - Math.exp(-damping * dt)
  current.lerp(target, alpha)
  return current.distanceToSquared(target) > 0.0001
}

export function smoothstep(edge0: number, edge1: number, value: number): number {
  const t = Math.max(0, Math.min(1, (value - edge0) / (edge1 - edge0)))
  return t * t * (3 - 2 * t)
}

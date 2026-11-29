import { LandmarkCore } from "./LandmarkCore"
export const form = "ring" as const
export const ValueAtAPoint = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

import { LandmarkCore } from "./LandmarkCore"
export const form = "cairn" as const
export const CommonFactorisation = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

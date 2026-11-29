import { LandmarkCore } from "./LandmarkCore"
export const form = "tree" as const
export const FactorTheorem = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

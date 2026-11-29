import { LandmarkCore } from "./LandmarkCore"
export const form = "scale" as const
export const TermsAndCoefficients = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

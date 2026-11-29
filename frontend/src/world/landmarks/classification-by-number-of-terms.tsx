import { LandmarkCore } from "./LandmarkCore"
export const form = "book" as const
export const ClassificationByNumberOfTerms = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

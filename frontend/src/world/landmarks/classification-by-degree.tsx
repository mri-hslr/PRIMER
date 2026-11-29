import { LandmarkCore } from "./LandmarkCore"
export const form = "tower" as const
export const ClassificationByDegree = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

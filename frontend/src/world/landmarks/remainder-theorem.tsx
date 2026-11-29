import { LandmarkCore } from "./LandmarkCore"
export const form = "arch" as const
export const RemainderTheorem = ({ color }: { color: string }) => <LandmarkCore form={form} color={color} />

import { Suspense, lazy } from "react"
import { useQuery } from "@tanstack/react-query"
import { ErrorState, LoadingState } from "@/components/feedback/QueryState"
import { fetchLearningMap } from "@/features/explore/api"

const WorldExperience = lazy(() => import("@/world/WorldExperience").then((module) => ({ default: module.WorldExperience })))

export function ExplorePage() {
  const mapQuery = useQuery({ queryKey: ["learning-map"], queryFn: fetchLearningMap })
  if (mapQuery.isPending) return <LoadingState label="Finding the sunrise on your planet…" />
  if (mapQuery.isError) return <ErrorState error={mapQuery.error} retry={() => void mapQuery.refetch()} />
  return <Suspense fallback={<div className="planet-loading" role="status"><span className="loading-lantern" />Opening your world…</div>}>
    <WorldExperience concepts={mapQuery.data.concepts} />
  </Suspense>
}

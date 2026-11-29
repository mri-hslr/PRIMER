import { useMemo } from "react"
import { useQuery } from "@tanstack/react-query"
import { useNavigate } from "react-router"
import { ArrowRight } from "lucide-react"
import { Page, Reveal } from "@/components/primitives"
import { ErrorState, LoadingState } from "@/components/feedback/QueryState"
import { fetchLearningMap } from "@/features/explore/api"
import { fetchProgress } from "@/features/progress/api"

export function ReviewPage() {
  const navigate = useNavigate()
  const mapQuery = useQuery({ queryKey: ["learning-map"], queryFn: fetchLearningMap })
  const progressQuery = useQuery({ queryKey: ["progress"], queryFn: fetchProgress })
  const reviewConcepts = useMemo(() => {
    const concepts = mapQuery.data?.concepts ?? []
    const activity = progressQuery.data?.recent_activity ?? []
    const ids = new Set([...concepts.filter((item) => item.status === "needs_reinforcement").map((item) => item.concept_id), ...activity.filter((item) => !item.correct).map((item) => item.concept_id)])
    return concepts.filter((item) => ids.has(item.concept_id))
  }, [mapQuery.data, progressQuery.data])
  if (mapQuery.isPending || progressQuery.isPending) return <LoadingState label="Finding ideas to revisit…" />
  if (mapQuery.isError) return <ErrorState error={mapQuery.error} retry={() => void mapQuery.refetch()} />
  if (progressQuery.isError) return <ErrorState error={progressQuery.error} retry={() => void progressQuery.refetch()} />
  return <Page className="review-page">
    {reviewConcepts.length ? <Reveal className="review-landscape" aria-label="Ideas to revisit">{reviewConcepts.map((concept) => {
      const activity = progressQuery.data.recent_activity.filter((item) => item.concept_id === concept.concept_id)
      const reason = activity.length ? "A recent response suggests another look." : "This idea may benefit from practice."
      return <article className="review-entry" key={concept.concept_id}><span className={`review-state state-${concept.status}`} aria-hidden="true" /><h2>{concept.name}</h2><p>{reason}{concept.estimated_understanding !== null && <span className="review-estimate">Estimated understanding {Math.round(concept.estimated_understanding * 100)}%</span>}</p>{concept.available ? <button className="text-link review-practice" onClick={() => navigate(`/practice?concept_id=${encodeURIComponent(concept.concept_id)}`)}>Practice <ArrowRight size={14} /></button> : <span className="review-locked">Explore its path first.</span>}</article>
    })}</Reveal> : <Reveal className="review-empty"><h1>Nothing to revisit yet.</h1><button className="text-link" onClick={() => navigate("/explore")}>Back to Explore <ArrowRight size={15} /></button></Reveal>}
  </Page>
}

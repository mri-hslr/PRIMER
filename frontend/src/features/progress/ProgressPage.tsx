import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router"
import { ErrorState, LoadingState } from "@/components/feedback/QueryState"
import { Page, Reveal } from "@/components/primitives"
import { fetchLearningMap } from "@/features/explore/api"
import { fetchProgress } from "@/features/progress/api"

export function ProgressPage() {
  const progressQuery = useQuery({ queryKey: ["progress"], queryFn: fetchProgress })
  const mapQuery = useQuery({ queryKey: ["learning-map"], queryFn: fetchLearningMap })
  if (progressQuery.isPending || mapQuery.isPending) return <LoadingState label="Gathering your learning notes…" />
  if (progressQuery.isError) return <ErrorState error={progressQuery.error} retry={() => void progressQuery.refetch()} />
  if (mapQuery.isError) return <ErrorState error={mapQuery.error} retry={() => void mapQuery.refetch()} />
  const concepts = mapQuery.data.concepts
  const lit = concepts.filter((concept) => concept.status === "learning" || concept.status === "estimated_strong").length
  const revisit = concepts.filter((concept) => concept.status === "needs_reinforcement").length
  const dark = concepts.filter((concept) => concept.status === "not_explored").length
  const answers = progressQuery.data.concepts.reduce((sum, concept) => sum + concept.interaction_count, 0)
  const stations = [
    { numeral: lit, title: "Your sunrise", sentence: `${lit} ideas are in progress or estimated strong.` },
    { numeral: answers, title: "What you explored", sentence: `${answers} answers have shaped your learning map.` },
    { numeral: dark, title: "Beyond the light", sentence: `${dark} ideas remain beyond your current frontier.` },
    { numeral: revisit, title: "Return here", sentence: revisit ? `${revisit} ideas may benefit from another look.` : "Nothing is waiting for another look yet." },
  ]
  return <Page className="progress-page journal-page">
    <Reveal className="journal-overlay"><p className="journal-overline">Your learning journal</p><h1>Your world, in motion.</h1>{stations.map((station) => <section className="journal-stat" key={station.title}><span>{station.numeral}</span><div><h2>{station.title}</h2><p>{station.sentence}</p></div><i style={{ transform: `scaleY(${Math.max(.04, station.numeral / Math.max(1, concepts.length))})` }} aria-hidden="true" /></section>)}<Link className="text-link" to="/explore">Back to the planet <span aria-hidden="true">→</span></Link></Reveal>
  </Page>
}

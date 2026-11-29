import { useEffect, useRef, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AnimatePresence, motion, useReducedMotion } from "motion/react"
import { useSearchParams } from "react-router"
import { ArrowRight } from "lucide-react"
import { ErrorState, LoadingState } from "@/components/feedback/QueryState"
import { RichMath } from "@/components/content/RichMath"
import { Field, Page, PrimaryButton, Section } from "@/components/primitives"
import { fetchActiveAssignment, submitAssignmentAnswer } from "@/features/practice/api"
import type { Assignment } from "@/lib/types"
import { ApiError } from "@/lib/api-client"
import { useWorldScene } from "@/world/WorldSceneContext"

const MAX_RESPONSE_TIME_MS = 86_400_000

export function PracticePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const conceptId = searchParams.get("concept_id") ?? undefined
  const queryClient = useQueryClient()
  const { selectConcept } = useWorldScene()
  const assignmentQuery = useQuery({
    queryKey: ["active-assignment", conceptId ?? null],
    queryFn: ({ signal }) => fetchActiveAssignment(conceptId, signal),
    retry: false,
  })
  const activeAssignment = assignmentQuery.data?.assignment
  const activeAssignmentId = activeAssignment?.assignment_id
  const activeConceptId = activeAssignment?.concept_id

  useEffect(() => { if (assignmentQuery.data && conceptId) setSearchParams({}, { replace: true }) }, [assignmentQuery.data, conceptId, setSearchParams])
  useEffect(() => { if (activeConceptId) selectConcept(activeConceptId) }, [activeAssignmentId, activeConceptId, selectConcept])
  if (assignmentQuery.isPending) return <LoadingState label="Finding a good question for you…" />
  if (assignmentQuery.isError) return <ErrorState error={assignmentQuery.error} retry={() => void assignmentQuery.refetch()} />

  const assignment = assignmentQuery.data.assignment
  return <Page className="practice-page">
    <PracticeCard key={assignment.assignment_id} assignment={assignment} onRefresh={() => { void assignmentQuery.refetch() }} onAnswerSaved={() => {
      void queryClient.invalidateQueries({ queryKey: ["learning-map"] })
      void queryClient.invalidateQueries({ queryKey: ["progress"] })
      void queryClient.invalidateQueries({ queryKey: ["active-assignment"] })
    }} />
  </Page>
}

function PracticeCard({ assignment, onRefresh, onAnswerSaved }: {
  assignment: Assignment
  onRefresh: () => void
  onAnswerSaved: () => void
}) {
  const [answer, setAnswer] = useState("")
  const [hintIndex, setHintIndex] = useState(0)
  const [hintOpen, setHintOpen] = useState(false)
  const startedAt = useRef<number | null>(null)
  const reduceMotion = useReducedMotion()
  useEffect(() => { startedAt.current = performance.now() }, [assignment.assignment_id])
  const mutation = useMutation({
    mutationFn: (value: string) => {
      const elapsed = startedAt.current === null ? 0 : performance.now() - startedAt.current
      const responseTime = Math.min(MAX_RESPONSE_TIME_MS, Math.max(0, Math.round(elapsed)))
      return submitAssignmentAnswer(assignment.assignment_id, value, hintIndex, responseTime)
    },
    onSuccess: () => { onAnswerSaved() },
  })
  const hints = assignment.hints ?? []
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (answer.trim() && !mutation.isPending && !mutation.isSuccess) mutation.mutate(answer.trim())
  }

  return <Section className="practice-question">
    <p className="practice-topic">{formatConceptId(assignment.concept_id)}</p>
    <h2 className="question-heading"><RichMath>{assignment.question_text}</RichMath></h2>
    <form onSubmit={submit}>
      <Field label="Your answer" className="answer-label"><textarea id="answer-field" aria-label="Your answer" value={answer} onChange={(event) => setAnswer(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} autoComplete="off" placeholder="Write your answer" rows={2} maxLength={4000} disabled={mutation.isPending || mutation.isSuccess} /></Field>
      {mutation.isError && <p className="form-error" role="alert">{mutation.error instanceof ApiError ? mutation.error.message : "We couldn't submit that answer. Your response is still here—please try again."}</p>}
      <div className="practice-actions">
        {hints.length > 0 && <button type="button" className="button-quiet hint-trigger" onClick={() => { setHintOpen(true); setHintIndex((current) => Math.min(current + 1, hints.length, 20)) }} disabled={mutation.isSuccess || hintIndex >= Math.min(hints.length, 20)}>{hintIndex ? "Another hint" : "Hint"}</button>}
        <PrimaryButton className="submit-answer" type="submit" disabled={!answer.trim() || mutation.isPending || mutation.isSuccess}>{mutation.isPending ? "Checking…" : mutation.isSuccess ? "Saved" : "Check"}</PrimaryButton>
      </div>
    </form>
    <AnimatePresence initial={false}>{hintOpen && hintIndex > 0 && <motion.div className="hint-card" role="status" initial={reduceMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}><p><RichMath>{hints[hintIndex - 1]}</RichMath></p></motion.div>}</AnimatePresence>
    {mutation.isSuccess && <div className="next-step-note"><span>{mutation.data.result.correct ? "A useful step forward." : "Try another way of seeing it."}</span><button className="button-secondary" onClick={onRefresh}>Next <ArrowRight size={15} /></button></div>}
  </Section>
}

function formatConceptId(conceptId: string) {
  return conceptId.replace(/^c\d+\./, "").split(".").filter(Boolean).map((word) => word.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())).join(" · ")
}


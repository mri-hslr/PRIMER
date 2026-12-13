import { useEffect, useRef, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AnimatePresence, motion, useReducedMotion } from "motion/react"
import { useSearchParams } from "react-router"
import { ArrowRight } from "lucide-react"
import { ErrorState, LoadingState } from "@/components/feedback/QueryState"
import { RichMath } from "@/components/content/RichMath"
import { Field, Page, PrimaryButton, Section } from "@/components/primitives"
import { fetchActiveAssignment, revealAssignmentHint, submitAssignmentAnswer } from "@/features/practice/api"
import type { Assignment, SessionSummary } from "@/lib/types"
import { ApiError } from "@/lib/api-client"
import { useWorldScene } from "@/world/WorldSceneContext"

const MAX_RESPONSE_TIME_MS = 86_400_000

export function PracticePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [continueSession, setContinueSession] = useState(false)
  const conceptId = searchParams.get("concept_id") ?? undefined
  const queryClient = useQueryClient()
  const { selectConcept } = useWorldScene()
  const assignmentQuery = useQuery({
    queryKey: ["active-assignment", conceptId ?? null, continueSession],
    queryFn: ({ signal }) => fetchActiveAssignment(conceptId, signal, continueSession),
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
  if (!assignment) return <Page className="practice-page"><SessionSummaryCard
    summary={assignmentQuery.data.session?.summary ?? null}
    onContinue={() => { setContinueSession(true); void queryClient.invalidateQueries({ queryKey: ["active-assignment"] }) }}
  /></Page>
  return <Page className="practice-page">
    <PracticeCard key={assignment.assignment_id} assignment={assignment} onRefresh={() => { void assignmentQuery.refetch() }} onAnswerSaved={() => {
      void queryClient.invalidateQueries({ queryKey: ["learning-map"] })
      void queryClient.invalidateQueries({ queryKey: ["progress"] })
      void queryClient.invalidateQueries({ queryKey: ["active-assignment"] })
    }} />
  </Page>
}

function SessionSummaryCard({ summary, onContinue }: { summary: SessionSummary | null; onContinue: () => void }) {
  return <Section className="practice-question session-summary-card">
    <p className="practice-topic">Practice session complete</p>
    <h2>{summary?.encouragement ?? "You’ve finished this practice session."}</h2>
    {summary && <>
      <p>You answered {summary.questions} questions.</p>
      <ul>{summary.concepts.map((item) => <li key={item.concept_id}>
        {item.name}: {Math.round((item.start_mastery ?? 0) * 100)}% → {Math.round((item.end_mastery ?? 0) * 100)}% estimated understanding;
        {" "}{Math.round(item.accuracy * 100)}% correct across {item.questions} questions, with {item.hints_used} hints
      </li>)}</ul>
      {summary.top_misconceptions.map((item) => <p key={item.tag}>{item.text}</p>)}
      {summary.practice_next.length > 0 && <p>Next ideas to practise: {summary.practice_next.join(", ")}</p>}
    </>}
    <PrimaryButton type="button" onClick={onContinue}>Keep practising <ArrowRight size={15} /></PrimaryButton>
  </Section>
}

function PracticeCard({ assignment, onRefresh, onAnswerSaved }: {
  assignment: Assignment
  onRefresh: () => void
  onAnswerSaved: () => void
}) {
  const [answer, setAnswer] = useState("")
  const [hintIndex, setHintIndex] = useState(assignment.hints_revealed ?? 0)
  const [hintText, setHintText] = useState("")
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
  const hintMutation = useMutation({
    mutationFn: () => revealAssignmentHint(assignment.assignment_id),
    onSuccess: (response) => {
      setHintIndex(response.hint.hints_revealed)
      setHintText(response.hint.hint)
      setHintOpen(true)
    },
  })
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (answer.trim() && !mutation.isPending && !mutation.isSuccess) mutation.mutate(answer.trim())
  }

  return <Section className="practice-question">
    <p className="practice-topic">{formatConceptId(assignment.concept_id)}</p>
    {assignment.reason && <p className="practice-reason">{assignment.reason}</p>}
    <h2 className="question-heading"><RichMath>{assignment.question_text}</RichMath></h2>
    <form onSubmit={submit}>
      {assignment.choices?.length ? <fieldset className="practice-choices" disabled={mutation.isPending || mutation.isSuccess}>
        <legend>Choose one answer</legend>
        {assignment.choices.map((choice) => <label className="practice-choice" key={choice}>
          <input type="radio" name="practice-choice" value={choice} checked={answer === choice} onChange={() => setAnswer(choice)} />
          <span>{choice}</span>
        </label>)}
      </fieldset> : <Field label="Your answer" className="answer-label"><textarea id="answer-field" aria-label="Your answer" value={answer} onChange={(event) => setAnswer(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} autoComplete="off" placeholder="Write your answer" rows={2} maxLength={4000} disabled={mutation.isPending || mutation.isSuccess} /></Field>}
      {mutation.isError && <p className="form-error" role="alert">{mutation.error instanceof ApiError ? mutation.error.message : "We couldn't submit that answer. Your response is still here—please try again."}</p>}
      <div className="practice-actions">
        {assignment.hints_total > 0 && <button type="button" className="button-quiet hint-trigger" onClick={() => hintMutation.mutate()} disabled={mutation.isSuccess || hintMutation.isPending || hintIndex >= assignment.hints_total}>{hintMutation.isPending ? "Loading…" : hintIndex ? "Another hint" : "Hint"}</button>}
        <PrimaryButton className="submit-answer" type="submit" disabled={!answer.trim() || mutation.isPending || mutation.isSuccess}>{mutation.isPending ? "Checking…" : mutation.isSuccess ? "Saved" : "Check"}</PrimaryButton>
      </div>
      {hintMutation.isError && <p className="form-error" role="alert">{hintMutation.error instanceof ApiError ? hintMutation.error.message : "We couldn't load a hint. Please try again."}</p>}
    </form>
    <AnimatePresence initial={false}>{hintOpen && hintText && <motion.div className="hint-card" role="status" initial={reduceMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}><p><RichMath>{hintText}</RichMath></p></motion.div>}</AnimatePresence>
    {mutation.isSuccess && mutation.data.result.remediation && <div className="practice-remediation" role="status"><p>{mutation.data.result.remediation.text}</p></div>}
    {mutation.isSuccess && <div className="next-step-note"><span>{mutation.data.result.correct ? "A useful step forward." : "Try another way of seeing it."}</span><button className="button-secondary" onClick={onRefresh}>Next <ArrowRight size={15} /></button></div>}
  </Section>
}

function formatConceptId(conceptId: string) {
  return conceptId.replace(/^c\d+\./, "").split(".").filter(Boolean).map((word) => word.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())).join(" · ")
}


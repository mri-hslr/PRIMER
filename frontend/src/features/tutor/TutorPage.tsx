import { useEffect, useRef, useState, type FormEvent } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useReducedMotion } from "motion/react"
import { useSearchParams } from "react-router"
import { ArrowRight } from "lucide-react"
import { Page, PrimaryButton, Reveal } from "@/components/primitives"
import { ErrorState, LoadingState } from "@/components/feedback/QueryState"
import { RichMath } from "@/components/content/RichMath"
import { fetchLearningMap } from "@/features/explore/api"
import { sendTutorMessage } from "@/features/tutor/api"
import { ApiError } from "@/lib/api-client"

interface Message { id: number; role: "learner" | "tutor"; text: string }
const prompts = ["Explain this another way", "Give me a gentle hint", "Why does this method work?"]

export function TutorPage() {
  const [searchParams] = useSearchParams()
  const mapQuery = useQuery({ queryKey: ["learning-map"], queryFn: fetchLearningMap })
  const [conceptId, setConceptId] = useState("")
  const [draft, setDraft] = useState(() => searchParams.get("q") ?? "")
  const [messages, setMessages] = useState<Message[]>([])
  const historyRef = useRef<HTMLDivElement>(null)
  const nextId = useRef(0)
  const reducedMotion = useReducedMotion()
  const mutation = useMutation({ mutationFn: (text: string) => sendTutorMessage(text, conceptId || undefined), onSuccess: (result, text) => {
    setMessages((items) => [...items, { id: nextId.current++, role: "learner", text }, { id: nextId.current++, role: "tutor", text: result.reply }])
    setDraft("")
  } })
  useEffect(() => { historyRef.current?.scrollTo({ top: historyRef.current.scrollHeight, behavior: reducedMotion ? "auto" : "smooth" }) }, [messages.length, mutation.isPending, reducedMotion])
  if (mapQuery.isPending) return <LoadingState label="Loading learning context…" />
  if (mapQuery.isError) return <ErrorState error={mapQuery.error} retry={() => void mapQuery.refetch()} />
  const submit = (event: FormEvent) => { event.preventDefault(); const text = draft.trim(); if (text && !mutation.isPending) mutation.mutate(text) }
  return <Page className="tutor-page">
    <Reveal className="tutor-content"><div className="tutor-topline"><label htmlFor="tutor-concept">About:</label><select id="tutor-concept" value={conceptId} onChange={(event) => setConceptId(event.target.value)}><option value="">A general question</option>{mapQuery.data.concepts.map((concept) => <option key={concept.concept_id} value={concept.concept_id}>{concept.name}</option>)}</select></div>
    <div className="chat-history" ref={historyRef} aria-live="polite" aria-label="Conversation">
      {!messages.length && <div className="chat-welcome"><h1>Ask anything.</h1><div className="suggestion-prompts">{prompts.map((prompt) => <button key={prompt} onClick={() => setDraft(prompt)}>{prompt}</button>)}</div></div>}
      {messages.map((message) => <p key={message.id} className={`chat-message ${message.role}`}><RichMath>{message.text}</RichMath></p>)}
      {mutation.isPending && <p className="typing-dots" role="status"><i /><i /><i /></p>}
      {mutation.isError && <p className="form-error" role="alert">{mutation.error instanceof ApiError ? mutation.error.message : "Could not send. Try again."}</p>}
    </div>
    <form className="chat-compose tutor-compose" onSubmit={submit}><label htmlFor="tutor-message" className="sr-only">Your message</label><textarea id="tutor-message" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Ask a question" rows={1} maxLength={4000} disabled={mutation.isPending} /><PrimaryButton aria-label="Send message" disabled={!draft.trim() || mutation.isPending}><ArrowRight size={18} /></PrimaryButton></form>
    <p className="tutor-footer">The tutor can explain ideas; answer checks stay in Practice.</p></Reveal>
  </Page>
}

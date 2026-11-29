import { motion, useReducedMotion } from "motion/react"
import { ArrowRight, Compass, Lightbulb, RotateCcw, Sparkles } from "lucide-react"
import { useNavigate } from "react-router"
import { AtlasPlate } from "@/components/illustrations/AtlasPlate"

const firstSteps = [
  { number: "01", icon: Compass, title: "Wander through ideas", description: "Explore the concepts and real prerequisite paths in your learning map." },
  { number: "02", icon: Lightbulb, title: "Try a question", description: "Work at your own pace. Hints are there if you want a nudge." },
  { number: "03", icon: RotateCcw, title: "Notice what changes", description: "Your map and next practice update from the learning signals you leave." },
]

export function WelcomePage() {
  const navigate = useNavigate()
  const reduceMotion = useReducedMotion()
  return (
    <div className="page-content onboarding-page">
      <motion.section className="onboarding-cover" initial={reduceMotion ? false : { opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? 0 : 0.34 }}>
        <div className="onboarding-copy"><span className="atlas-kicker"><Sparkles size={14} /> Your first field note</span><h1>Ideas are places<br />you can <em>explore.</em></h1><p>PRIMER helps you see how concepts connect, try a thought, and discover what might be useful to learn next.</p><button className="onboarding-cta" onClick={() => navigate("/explore", { replace: true })}>Open my atlas <ArrowRight size={17} /></button><small className="onboarding-honesty">Your map and practice are shaped by your real learning activity.</small></div>
        <div className="onboarding-art"><AtlasPlate /><span className="onboarding-art-caption">A map grows clearer as you explore.</span></div>
      </motion.section>
      <section className="first-steps" aria-labelledby="first-steps-heading"><div className="first-steps-heading"><span className="atlas-kicker">A simple way in</span><h2 id="first-steps-heading">Look around. Try something. See what you notice.</h2></div><div className="first-steps-grid">{firstSteps.map(({ number, icon: Icon, title, description }, index) => <motion.article key={number} className="first-step" initial={reduceMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? 0 : 0.22, delay: reduceMotion ? 0 : index * 0.07 }}><span className="first-step-number">{number}</span><span className="first-step-icon"><Icon size={17} /></span><h3>{title}</h3><p>{description}</p></motion.article>)}</div></section>
    </div>
  )
}

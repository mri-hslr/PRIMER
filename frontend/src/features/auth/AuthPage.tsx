import { useState } from "react"
import { motion } from "motion/react"
import { Link, useLocation, useNavigate } from "react-router"
import { z } from "zod"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { ApiError } from "@/lib/api-client"
import { useAuth } from "@/features/auth/useAuth"
import { useMotionPreference } from "@/motion/preference"
import { Field, PrimaryButton, Reveal } from "@/components/primitives"

const emailField = z.string().trim().toLowerCase().pipe(z.email("Enter a valid email address."))

const loginSchema = z.object({
  email: emailField,
  password: z.string().min(1, "Enter your password.").max(1024, "Password is too long."),
})

const registerSchema = z.object({
  displayName: z.string().trim().min(1, "Add the name you want us to use.").max(80, "Use 80 characters or fewer."),
  email: emailField,
  password: z.string().min(8, "Use at least 8 characters.").max(1024, "Password is too long."),
})

type AuthFormValues = {
  displayName?: string
  email: string
  password: string
}

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const isRegister = mode === "register"
  const { login, register: createAccount } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const { reduced: reduceMotion } = useMotionPreference()
  const [serverError, setServerError] = useState<{ mode: "login" | "register"; message: string } | null>(null)

  const form = useForm<AuthFormValues>({
    resolver: zodResolver(isRegister ? registerSchema : loginSchema),
    defaultValues: { displayName: "", email: "", password: "" },
    shouldUnregister: true,
  })

  async function onSubmit(values: AuthFormValues) {
    setServerError(null)
    try {
      if (isRegister) {
        await createAccount(values.email, values.password, values.displayName ?? "")
      } else {
        await login(values.email, values.password)
      }
      const state = location.state as { from?: { pathname?: string; search?: string; hash?: string } } | null
      const requested = state?.from?.pathname
      const destination = requested?.startsWith("/") && !requested.startsWith("//")
        ? `${requested}${state?.from?.search ?? ""}${state?.from?.hash ?? ""}`
        : "/explore"
      navigate(isRegister ? "/welcome" : destination, { replace: true })
    } catch (error) {
      setServerError({ mode, message: error instanceof ApiError ? error.message : "We couldn't complete that request. Try again." })
    }
  }

  return (
    <motion.main
      className="auth-page"
      initial={reduceMotion ? false : { opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: reduceMotion ? 0 : 0.25 }}
    >
      <section className="auth-story">
        <div className="auth-story-copy">
          <h1>A tutor that adapts.</h1>
          <p>Every answer helps shape what comes next.</p>
        </div>
      </section>
      <section className="auth-form-wrap">
        <motion.div
          className="auth-form-card"
          initial={reduceMotion ? false : { opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.3, delay: reduceMotion ? 0 : 0.06 }}
        >
          <Reveal className="auth-reveal">
            <div className="auth-heading">
              <h2>{isRegister ? "Create account" : "Welcome back"}</h2>
            </div>
            <form onSubmit={form.handleSubmit(onSubmit)} noValidate aria-busy={form.formState.isSubmitting}>
              {isRegister && (
                <Field label="Your name" className="field-label">
                  <input
                    autoComplete="name"
                    placeholder="Your name"
                    aria-invalid={Boolean(form.formState.errors.displayName)}
                    {...form.register("displayName")}
                  />
                  {form.formState.errors.displayName && (
                    <span className="field-error">{form.formState.errors.displayName.message}</span>
                  )}
                </Field>
              )}
              <Field label="Email address" className="field-label">
                <input
                  type="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  aria-invalid={Boolean(form.formState.errors.email)}
                  {...form.register("email")}
                />
                {form.formState.errors.email && (
                  <span className="field-error">{form.formState.errors.email.message}</span>
                )}
              </Field>
              <Field label="Password" className="field-label">
                <input
                  type="password"
                  autoComplete={isRegister ? "new-password" : "current-password"}
                  placeholder={isRegister ? "At least 8 characters" : "Your password"}
                  aria-invalid={Boolean(form.formState.errors.password)}
                  {...form.register("password")}
                />
                {form.formState.errors.password && (
                  <span className="field-error">{form.formState.errors.password.message}</span>
                )}
              </Field>
              {serverError?.mode === mode && (
                <p className="form-error" role="alert">
                  {serverError.message}
                </p>
              )}
              <PrimaryButton
                className="auth-submit"
                type="submit"
                disabled={form.formState.isSubmitting}
                aria-live="polite"
              >
                {form.formState.isSubmitting ? "One moment…" : isRegister ? "Create account" : "Sign in"}
              </PrimaryButton>
            </form>
            <p className="auth-switch">
              {isRegister ? "Already have an account?" : "New to PRIMER?"}{" "}
              <Link to={isRegister ? "/login" : "/register"}>
                {isRegister ? "Sign in" : "Create an account"}
              </Link>
            </p>
          </Reveal>
        </motion.div>
      </section>
    </motion.main>
  )
}

import { lazy, Suspense } from "react"
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router"
import { useAuth } from "@/features/auth/useAuth"
import { AppShell } from "@/components/layout/AppShell"

const AuthPage = lazy(() => import("@/features/auth/AuthPage").then((module) => ({ default: module.AuthPage })))
const ExplorePage = lazy(() => import("@/features/explore/ExplorePage").then((module) => ({ default: module.ExplorePage })))
const PracticePage = lazy(() => import("@/features/practice/PracticePage").then((module) => ({ default: module.PracticePage })))
const ProgressPage = lazy(() => import("@/features/progress/ProgressPage").then((module) => ({ default: module.ProgressPage })))
const ReviewPage = lazy(() => import("@/features/review/ReviewPage").then((module) => ({ default: module.ReviewPage })))
const TutorPage = lazy(() => import("@/features/tutor/TutorPage").then((module) => ({ default: module.TutorPage })))
const WelcomePage = lazy(() => import("@/features/auth/WelcomePage").then((module) => ({ default: module.WelcomePage })))
const PublicWorldPage = lazy(() => import("@/world/WorldExperience").then((module) => ({ default: module.PublicWorldPage })))

function RouteLoader() {
  return <div className="page-loading" role="status">Opening your learning space…</div>
}

function ProtectedLayout() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <div className="page-loading" role="status">Restoring your learning space…</div>
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />
  if (user.role !== "student") return <LearnerAccessNotice />
  return <AppShell><Outlet /></AppShell>
}

function LearnerAccessNotice() {
  const { user, logout } = useAuth()
  return <main className="role-notice"><h1>This learning space is for student accounts.</h1><p>Signed in as {user?.email}. This account role does not have access to learner pages.</p><button className="button-primary" onClick={logout}>Sign out</button></main>
}

function PublicOnly() {
  const { user, loading } = useAuth()
  if (loading) return <div className="page-loading" role="status">Opening PRIMER…</div>
  return user ? <Navigate to="/explore" replace /> : <Outlet />
}

function RootLanding() {
  const { user, loading } = useAuth()
  if (loading) return <div className="page-loading" role="status">Opening PRIMER…</div>
  return user
    ? <Navigate to="/explore" replace />
    : <AppShell><AuthPage key="login" mode="login" /></AppShell>
}

export function AppRouter() {
  return (
    <Suspense fallback={<RouteLoader />}>
      <Routes>
        <Route path="/" element={<RootLanding />} />
        <Route path="/world" element={<AppShell><PublicWorldPage /></AppShell>} />
        <Route element={<PublicOnly />}>
          <Route path="/login" element={<AppShell><AuthPage key="login" mode="login" /></AppShell>} />
          <Route path="/register" element={<AppShell><AuthPage key="register" mode="register" /></AppShell>} />
        </Route>
        <Route element={<ProtectedLayout />}>
          <Route path="/welcome" element={<WelcomePage />} />
          <Route path="/explore" element={<ExplorePage />} />
          <Route path="/practice" element={<PracticePage />} />
          <Route path="/progress" element={<ProgressPage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/tutor" element={<TutorPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/explore" replace />} />
      </Routes>
    </Suspense>
  )
}

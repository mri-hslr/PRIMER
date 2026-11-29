import { Component, lazy, Suspense, type ReactNode } from "react"
import { BrowserRouter } from "react-router"
import { AppRouter } from "@/app/router"
import { AppProviders } from "@/app/providers"
import { ExperienceLoader } from "@/components/ExperienceLoader"
import "@/styles/app.css"
import "@/styles/planet.css"
import { WorldSceneProvider } from "@/world/WorldSceneContext"

const WorldCanvas = lazy(() =>
  import("@/world/WorldCanvas").then((module) => ({ default: module.WorldCanvas })),
)

class WorldCanvasBundleBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(error: Error) {
    console.error("[PRIMER] WorldCanvas bundle failed", error)
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

export default function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <WorldSceneProvider>
          <WorldCanvasBundleBoundary>
            <Suspense fallback={<div className="world-canvas-boot" aria-hidden="true" />}>
              <WorldCanvas />
            </Suspense>
          </WorldCanvasBundleBoundary>
          <AppRouter />
          <ExperienceLoader />
        </WorldSceneProvider>
      </BrowserRouter>
    </AppProviders>
  )
}

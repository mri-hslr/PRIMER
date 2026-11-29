import { chromium } from "@playwright/test"
import AxeBuilder from "@axe-core/playwright"
import { mkdir } from "node:fs/promises"
import { resolve } from "node:path"

const base = process.env.VISUAL_BASE_URL ?? "http://127.0.0.1:5198"
const output = resolve("../docs/screens/descent")
const concepts = [
  ["intro", "Introduction to Polynomials", [], "estimated_strong"], ["terms_coeff", "Terms and Coefficients", ["intro"], "learning"],
  ["degree", "Degree of a Polynomial", ["intro"], "learning"], ["classify_terms", "Classification by Number of Terms", ["terms_coeff"], "available"],
  ["classify_degree", "Classification by Degree", ["degree"], "available"], ["value_at_point", "Value at a Point", ["intro"], "available"],
  ["zero_of_poly", "Zero of a Polynomial", ["value_at_point"], "available"], ["zero_linear", "Zero of a Linear Polynomial", ["zero_of_poly", "classify_degree"], "needs_reinforcement"],
  ["add_sub", "Polynomial Addition and Subtraction", ["terms_coeff"], "not_explored"], ["multiply", "Polynomial Multiplication", ["add_sub"], "not_explored"],
  ["identities_square", "Algebraic Identities: Squares", ["multiply"], "not_explored"], ["identities_cubic", "Algebraic Identities: Cubes", ["identities_square"], "not_explored"],
  ["long_division", "Polynomial Long Division", ["multiply", "degree"], "not_explored"], ["remainder_theorem", "Remainder Theorem", ["value_at_point", "long_division"], "not_explored"],
  ["factor_theorem", "Factor Theorem", ["remainder_theorem", "zero_of_poly"], "not_explored"], ["factor_common", "Common Factorisation", ["terms_coeff"], "not_explored"],
  ["factor_quadratic", "Quadratic Factorisation", ["factor_common", "multiply"], "not_explored"], ["factor_by_identities", "Factorisation Using Identities", ["identities_square", "factor_common"], "not_explored"],
  ["factor_cubic", "Cubic Factorisation", ["factor_theorem", "long_division"], "not_explored"],
].map(([slug, name, prerequisites, status]) => ({
  concept_id: `c9.poly.${slug}`, name, description: `${name} connects to ideas around it.`, prerequisites: prerequisites.map((id) => `c9.poly.${id}`), status,
  available: ["estimated_strong", "learning", "available", "needs_reinforcement"].includes(status), estimated_understanding: null, interaction_count: 0, correct_count: 0, last_activity_at: null,
}))
const progress = { concepts: concepts.map(({ concept_id, name, interaction_count, correct_count, estimated_understanding, last_activity_at }) => ({ concept_id, name, interaction_count, correct_count, estimated_understanding, last_activity_at })), recent_activity: [] }
const assignment = { assignment_id: "fixture-assignment", question_id: "fixture-question", external_id: "fixture", concept_id: concepts[1].concept_id, difficulty: 1, question_text: "Simplify \\(2x + 3x\\).", hints: ["Combine like terms."] }
await mkdir(output, { recursive: true })

async function fixtures(context) {
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url())
    if (url.pathname.startsWith("/api/")) {
      if (url.pathname === "/api/login" && route.request().method() === "POST") {
        const body = route.request().postDataJSON()
        if (body.password === "wrong-password") {
          await route.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ error: { code: "INVALID_CREDENTIALS", message: "Email or password is incorrect." } }) })
          return
        }
      }
      const data = url.pathname === "/api/me" ? { user: { id: 1, email: "learner@example.test", display_name: "Learner", role: "student" } }
        : ["/api/login", "/api/register"].includes(url.pathname) ? { token: "visual-test-token", user: { id: 1, email: "learner@example.test", display_name: "Learner", role: "student" } }
        : url.pathname === "/api/learning-map" ? { concepts }
          : url.pathname === "/api/progress" ? progress
            : url.pathname === "/api/assignments/active" ? { assignment }
              : url.pathname === "/api/chat" ? { reply: "Let’s reason through one step at a time.", concept_id: concepts[1].concept_id }
                : { error: { code: "NOT_FOUND", message: "No fixture for this endpoint." } }
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data) })
      return
    }
    await route.continue()
  })
}

async function pixelDifference(page, first, second) {
  return page.evaluate(async ([a, b]) => {
    const decode = (src) => new Promise((resolve, reject) => { const image = new Image(); image.onload = () => resolve(image); image.onerror = reject; image.src = `data:image/png;base64,${src}` })
    const [one, two] = await Promise.all([decode(a), decode(b)])
    const canvas = document.createElement("canvas"); canvas.width = one.width; canvas.height = one.height
    const ctx = canvas.getContext("2d", { willReadFrequently: true }); ctx.drawImage(one, 0, 0); const x = ctx.getImageData(0, 0, canvas.width, canvas.height).data
    ctx.clearRect(0, 0, canvas.width, canvas.height); ctx.drawImage(two, 0, 0); const y = ctx.getImageData(0, 0, canvas.width, canvas.height).data
    let changed = 0; for (let i = 0; i < x.length; i += 4) if (Math.abs(x[i] - y[i]) + Math.abs(x[i + 1] - y[i + 1]) + Math.abs(x[i + 2] - y[i + 2]) > 24) changed++
    return changed / (x.length / 4) * 100
  }, [first.toString("base64"), second.toString("base64")])
}

let browser
try {
  browser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] })
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  await fixtures(context)
  await context.addInitScript(() => {
    if (!sessionStorage.getItem("primer.visualBootstrap")) {
      sessionStorage.setItem("primer.visualBootstrap", "1")
      if (location.pathname !== "/" && location.pathname !== "") {
        sessionStorage.setItem("primer.accessToken", "visual-test-token")
      }
      localStorage.setItem("primer.intro.v1", "1")
    }
  })
  const page = await context.newPage()
  // Story-station captures must use the public landing route: authenticated
  // /explore is the learner map and intentionally omits landing-only set pieces.
  await page.goto(`${base}/?motion=full&debug=1`)
  await page.locator(".primer-canvas canvas").waitFor({ state: "visible", timeout: 20000 })
  await page.waitForFunction(() => window.__world?.webgl && window.__world.webgl !== "pending", { timeout: 20000 })
  await page.waitForTimeout(1500)

  const canvas = page.locator(".primer-canvas canvas")
  await canvas.evaluate((node) => { window.__primerCanvasIdentity = node })
  const stationProgress = []
  for (const [name, p] of [["station-1", 0], ["station-2", .2], ["station-3", .4], ["station-4", .6], ["station-5", .8], ["station-6-final", 1], ["transition-1-2", .1]]) {
    await page.evaluate((progress) => scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * progress), p)
    if (name === "transition-1-2") {
      // Capture while the scroll is between anchors, before ScrollTrigger snap
      // returns the page to station 1.
      await page.waitForFunction(() => {
        const progress = window.__world?.progress ?? 0
        return progress > 0.03 && progress < 0.16
      }, { timeout: 5000 })
    } else {
      await page.waitForFunction((target) => Math.abs((window.__world?.progress ?? -1) - target) < 0.008, p, { timeout: 5000 })
      await page.waitForFunction(() => {
        const position = window.__world?.cameraPos
        if (!position) return false
        const current = [...position]
        const previous = window.__visualPreviousCamera ?? current
        window.__visualPreviousCamera = current
        const stable = Math.hypot(current[0] - previous[0], current[1] - previous[1], current[2] - previous[2]) < 0.006
        window.__visualStableCameraFrames = stable ? (window.__visualStableCameraFrames ?? 0) + 1 : 0
        return window.__visualStableCameraFrames >= 5
      }, { timeout: 10000 })
    }
    const state = await page.evaluate(() => window.__world ?? null)
    stationProgress.push({ name, state })
    await page.screenshot({ path: resolve(output, `${name}.png`) })
  }
  console.log(`GATE world state: ${JSON.stringify(stationProgress)}`)
  const canvasStillMounted = await page.locator(".primer-canvas canvas").count()
  if (canvasStillMounted !== 1) throw new Error(`Expected one mounted canvas, found ${canvasStillMounted}.`)

  await page.evaluate(() => scrollTo(0, 0)); await page.waitForTimeout(1200)
  const first = await canvas.screenshot(); await page.waitForTimeout(1500); const second = await canvas.screenshot()
  const diff = await pixelDifference(page, first, second)
  console.log(`GATE changing canvas pixels: ${diff.toFixed(2)}% over 1.5 seconds (threshold >0.50%; motion mode ${stationProgress[0]?.state?.motion ?? "unknown"})`)

  await page.evaluate(() => scrollTo(0, 0))
  await page.waitForTimeout(700)
  await page.getByRole("button", { name: /Enter Explore/ }).click()
  await page.locator(".descent-world.is-immersive").waitFor({ timeout: 3000 })
  await page.keyboard.press("Escape")
  await page.waitForFunction(() => !document.querySelector(".descent-world")?.classList.contains("is-immersive"), { timeout: 3000 })
  await page.getByRole("button", { name: "Concept list" }).click()
  await page.getByRole("button", { name: /Introduction to Polynomials/ }).click()
  await page.locator(".descent-world.is-immersive .descent-concept-panel").waitFor({ timeout: 3000 })
  await page.getByRole("button", { name: "Zoom in" }).click()
  await page.getByRole("button", { name: "Zoom out" }).click()
  await page.getByRole("button", { name: /Exit Explore/ }).click()
  await page.waitForFunction(() => !document.querySelector(".descent-world")?.classList.contains("is-immersive"), { timeout: 3000 })
  console.log("GATE immersive entry, Escape exit, concept selection, and visible exit control: passed")

  await page.evaluate(() => sessionStorage.setItem("primer.accessToken", "visual-test-token"))
  await page.goto(`${base}/explore?motion=full&debug=1`)
  await page.locator(".primer-canvas canvas").evaluate((node) => { window.__primerCanvasIdentity = node })
  await page.getByRole("link", { name: "Practice" }).click()
  await page.locator(".primer-app.is-route-transitioning").waitFor({ timeout: 2000 })
  await page.waitForURL("**/practice", { timeout: 5000 })
  if (!(await page.locator(".primer-canvas canvas").evaluate((node) => node === window.__primerCanvasIdentity))) {
    throw new Error("The persistent Canvas remounted during in-app navigation to Practice.")
  }
  await page.waitForFunction(() => {
    const p = window.__world?.cameraPos
    return Boolean(p && Math.hypot(p[0] + 2.6, p[1] - 0.65, p[2] - 5.8) < 0.2)
  }, { timeout: 8000 }).catch(async () => {
    const position = await page.evaluate(() => window.__world?.cameraPos ?? null)
    throw new Error(`Practice route camera did not settle at its destination; last camera position: ${JSON.stringify(position)}`)
  })
  await page.goBack()
  await page.waitForURL((url) => url.pathname === "/explore", { timeout: 5000 })
  if (!(await page.locator(".primer-canvas canvas").evaluate((node) => node === window.__primerCanvasIdentity))) {
    throw new Error("The persistent Canvas remounted during browser Back navigation.")
  }
  await page.waitForFunction(() => {
    const p = window.__world?.cameraPos
    return Boolean(p && Math.hypot(p[0], p[1] - 0.14, p[2] - 7.8) < 0.2)
  }, { timeout: 5000 })
  console.log("GATE route travel, delayed URL handoff, and browser-back restoration: passed")

  await page.evaluate(() => sessionStorage.removeItem("primer.accessToken"))
  await page.goto(`${base}/world?motion=full&debug=1`)
  await page.locator(".primer-canvas canvas").waitFor({ state: "visible", timeout: 20000 })
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight))
  await page.waitForFunction(() => document.querySelector(".world-canvas-fixed")?.classList.contains("scene-final"), { timeout: 5000 })
  await page.waitForFunction(() => {
    const canvas = document.querySelector(".primer-canvas canvas")
    return canvas !== null && Number(getComputedStyle(canvas).opacity) <= 0.01
  }, { timeout: 2000 })
  const finalPlanetOpacity = await page.locator(".primer-canvas canvas").evaluate((node) => getComputedStyle(node).opacity)
  if (Number(finalPlanetOpacity) > 0.01) throw new Error(`Expected the planet to fade during the closing heading, got opacity ${finalPlanetOpacity}.`)
  await page.screenshot({ path: resolve(output, "landing-final-desktop.png") })
  await page.evaluate(() => scrollTo(0, 0))
  await page.waitForFunction(() => !document.querySelector(".world-canvas-fixed")?.classList.contains("scene-final"), { timeout: 5000 })
  await page.waitForFunction(() => {
    const canvas = document.querySelector(".primer-canvas canvas")
    return canvas !== null && Number(getComputedStyle(canvas).opacity) >= 0.99
  }, { timeout: 2000 })
  console.log("GATE closing brand reveal fades only the planet and restores it on scroll-up: passed")

  const routes = ["/", "/world", "/explore", "/practice", "/progress", "/review", "/tutor", "/login", "/register"]
  const contrast = []
  for (const route of routes) {
    for (const [viewportName, viewport] of [["desktop", { width: 1440, height: 900 }], ["mobile", { width: 390, height: 844 }]]) {
      await page.setViewportSize(viewport)
      await page.evaluate((path) => {
        if (["/", "/login", "/register", "/world"].includes(path)) sessionStorage.removeItem("primer.accessToken")
        else sessionStorage.setItem("primer.accessToken", "visual-test-token")
      }, route)
      await page.goto(`${base}${route}?motion=full&debug=1`)
      await page.waitForTimeout(1200)
      const mountedCanvasCount = await page.locator(".primer-canvas canvas").count()
      if (mountedCanvasCount !== 1) throw new Error(`Expected one Canvas on ${route}, found ${mountedCanvasCount}.`)
      if (route === "/") {
        const conceptCount = await page.evaluate(() => window.__world?.conceptCount ?? 0)
        if (conceptCount !== 19) throw new Error(`Expected 19 learning concepts on the public landing, found ${conceptCount}.`)
        await page.waitForFunction(() => window.__world?.instanceCount === 19, { timeout: 5000 })
      }
      // Capture the current composition; fullPage on the 960vh world route can
      // exceed Chromium's screenshot surface limit and is redundant with the
      // six dedicated story-station captures above.
      await page.screenshot({ path: resolve(output, `${route.slice(1) || "home"}-${viewportName}.png`) })
      if (route === "/" && viewportName === "desktop") {
        await page.evaluate(() => window.scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * 0.26))
        await page.waitForFunction(() => Math.abs((window.__world?.progress ?? 0) - 0.26) < 0.02, { timeout: 5000 })
        const fogOpacity = await page.locator(".world-fog-wash").evaluate((node) => Number(getComputedStyle(node).opacity))
        if (fogOpacity < 0.3 || fogOpacity > 0.4) throw new Error(`Expected a restrained landing fog wash between 0.30 and 0.40 opacity, got ${fogOpacity}.`)
      }
      if (viewportName === "desktop") {
        const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()
        contrast.push({ route, issues: axe.violations.filter((v) => v.id === "color-contrast").flatMap((v) => v.nodes.map((n) => n.target)) })
      }
    }
  }
  console.log(`GATE route screenshots: ${routes.length * 2} saved to docs/screens/descent/`)
  console.log(`GATE axe color contrast: ${JSON.stringify(contrast)}`)

  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.goto(`${base}/?debug=1`)
  await page.waitForTimeout(1200)
  await page.evaluate(() => window.scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * 0.26))
  await page.waitForFunction(() => Math.abs((window.__world?.progress ?? 0) - 0.26) < 0.02, { timeout: 5000 })
  const reducedFogOpacity = await page.locator(".world-fog-wash").evaluate((node) => Number(getComputedStyle(node).opacity))
  if (reducedFogOpacity > 0.2) throw new Error(`Reduced-motion fog opacity exceeded 0.20: ${reducedFogOpacity}.`)
  await page.emulateMedia({ reducedMotion: "no-preference" })
  console.log("GATE reduced-motion fog cap: passed")

  await page.goto(`${base}/login?motion=full`)
  await page.getByLabel("Email address").fill("learner@example.test")
  await page.getByLabel("Password").fill("correct-password")
  const authRequests = []
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname
    if (["/api/login", "/api/me"].includes(path)) authRequests.push({ path, method: request.method(), body: request.method() === "POST" ? request.postDataJSON() : undefined })
  })
  const loginResponsePromise = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/login" && response.request().method() === "POST")
  await page.getByRole("button", { name: "Sign in" }).click()
  const loginResponse = await loginResponsePromise
  await page.waitForURL(/\/explore(?:\?|$)/, { timeout: 5000 })
  await page.waitForFunction(() => sessionStorage.getItem("primer.accessToken") === "visual-test-token")
  const loginPosts = authRequests.filter((item) => item.path === "/api/login" && item.method === "POST")
  const meGets = authRequests.filter((item) => item.path === "/api/me" && item.method === "GET")
  if (loginResponse.status() !== 200 || loginPosts.length !== 1 || meGets.length !== 1 || JSON.stringify(loginPosts[0].body) !== JSON.stringify({ email: "learner@example.test", password: "correct-password" })) {
    throw new Error(`Login UI contract failed: POST ${loginResponse.status()}, requests ${JSON.stringify(authRequests)}`)
  }
  console.log(`GATE login UI contract fixture: POST /api/login ${loginResponse.status()}, exact body, one request; GET /api/me once; session token persisted; redirect /explore`)

  await page.evaluate(() => sessionStorage.removeItem("primer.accessToken"))
  await page.goto(`${base}/login?motion=full`)
  const failedLoginCalls = []
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/login") failedLoginCalls.push(request)
  })
  const invalidResponsePromise = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/login" && response.request().method() === "POST")
  await page.getByLabel("Email address").fill("learner@example.test")
  await page.getByLabel("Password").fill("wrong-password")
  await page.getByRole("button", { name: "Sign in" }).click()
  const invalidResponse = await invalidResponsePromise
  await page.getByRole("alert").getByText("Email or password is incorrect.").waitFor()
  if (invalidResponse.status() !== 401 || failedLoginCalls.length !== 1 || await page.evaluate(() => sessionStorage.getItem("primer.accessToken")) !== null) {
    throw new Error(`Incorrect-credential UI contract failed: ${invalidResponse.status()}, ${failedLoginCalls.length} requests`)
  }
  console.log("GATE incorrect credentials: one POST /api/login, 401 displayed, no token stored, no redirect")
  await context.close()
  if (diff <= .5 || contrast.some((item) => item.issues.length)) process.exitCode = 1
} catch (error) {
  console.error(`Visual verification could not complete: ${error instanceof Error ? error.stack ?? error.message : error}`)
  process.exitCode = 1
} finally { await browser?.close() }

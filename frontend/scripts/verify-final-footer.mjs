import { chromium } from "@playwright/test"
import AxeBuilder from "@axe-core/playwright"
import { mkdir } from "node:fs/promises"
import { resolve } from "node:path"

const base = process.env.VISUAL_BASE_URL ?? "http://127.0.0.1:5198"
const output = resolve("docs/final-footer")
const statuses = ["estimated_strong", "learning", "learning", "available", "available", "available", "available", "needs_reinforcement", ...Array(11).fill("not_explored")]
const concepts = statuses.map((status, index) => ({
  concept_id: `concept-${index + 1}`,
  name: `Concept ${index + 1}`,
  description: "A connected idea.",
  prerequisites: index ? [`concept-${index}`] : [],
  status,
  available: status !== "not_explored",
  estimated_understanding: null,
  interaction_count: 0,
  correct_count: 0,
  last_activity_at: status === "available" && index === 5 ? "2026-11-20T12:00:00Z" : null,
}))

await mkdir(output, { recursive: true })
const browser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] })
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  await context.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname
    const data = path === "/api/me" ? { user: { id: 7, email: "learner@example.test", display_name: "Learner", role: "student" } }
      : path === "/api/learning-map" ? { concepts }
        : { error: { code: "NOT_FOUND", message: "No fixture for this endpoint." } }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data) })
  })
  await context.addInitScript(() => {
    if (["/explore", "/practice", "/progress", "/review", "/tutor"].includes(location.pathname)) {
      sessionStorage.setItem("primer.accessToken", "visual-test-token")
    }
    localStorage.setItem("primer.intro.v1", "1")
  })
  const page = await context.newPage()

  await page.goto(`${base}/?motion=full&debug=1`)
  await page.locator(".primer-canvas canvas").waitFor({ state: "visible", timeout: 20000 })
  await page.evaluate(() => window.dispatchEvent(new CustomEvent("primer:world-station", { detail: { index: 5 } })))
  await page.waitForFunction(() => (window.__world?.progress ?? 0) > 0.99, { timeout: 10000 })
  await page.waitForFunction(() => {
    const p = window.__world?.cameraPos
    return Boolean(p && Math.hypot(p[0], p[1] - .35, p[2] - 7.6) < .25)
  }, { timeout: 12000 })
  await page.locator(".horizon-footer").waitFor({ state: "visible" })
  await page.locator(".station-final .final-primer-wordmark").waitFor({ state: "visible" })
  await page.getByText("Explore what you know. Discover what you don't.").waitFor()
  await page.locator(".horizon-actions").getByRole("link", { name: "Start learning" }).waitFor()
  await page.locator(".horizon-actions").getByRole("link", { name: "Sign in" }).waitFor()
  if (await page.locator(".horizon-dot").count() !== 19) throw new Error("Public footer must show exactly 19 concept dots.")
  if (await page.locator(".horizon-lit-count").count()) throw new Error("The final footer still shows the lit-count readout.")
  if (await page.locator(".world-progress-readout").evaluate((node) => getComputedStyle(node).visibility) !== "hidden") throw new Error("World progress readout was not hidden at the horizon.")
  const publicWorldState = await page.evaluate(() => window.__world ?? null)
  console.log(`GATE public final camera: ${JSON.stringify(publicWorldState?.cameraPos ?? null)}`)
  await page.addStyleTag({ content: ".world-debug-hud{display:none!important}" })
  await page.screenshot({ path: resolve(output, "public-desktop.png") })

  const canvasImage = await page.locator(".primer-canvas canvas").screenshot()
  const litBottomFraction = await page.evaluate(async (base64) => {
    const image = new Image()
    image.src = `data:image/png;base64,${base64}`
    await image.decode()
    const sample = document.createElement("canvas")
    sample.width = image.width
    sample.height = image.height
    const ctx = sample.getContext("2d", { willReadFrequently: true })
    if (!ctx) return 0
    ctx.drawImage(image, 0, 0)
    const x0 = Math.floor(image.width * .25)
    const x1 = Math.floor(image.width * .75)
    const y0 = Math.floor(image.height * .68)
    const pixels = ctx.getImageData(x0, y0, x1 - x0, image.height - y0).data
    let lit = 0
    for (let i = 0; i < pixels.length; i += 4) if (pixels[i] + pixels[i + 1] + pixels[i + 2] > 90) lit++
    return lit / (pixels.length / 4)
  }, canvasImage.toString("base64"))
  console.log(`GATE final planet canvas lower-centre lit pixel fraction: ${(litBottomFraction * 100).toFixed(1)}%`)
  if (litBottomFraction < .08) throw new Error("The final planet limb did not produce enough visible pixels in the lower-centre canvas region.")

  await page.setViewportSize({ width: 390, height: 844 })
  await page.waitForTimeout(250)
  await page.screenshot({ path: resolve(output, "public-mobile.png") })
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  if (overflow > 1) {
    const offenders = await page.evaluate(() => [...document.querySelectorAll("body *")].map((node) => ({ selector: `${node.tagName.toLowerCase()}.${[...node.classList].join(".")}`, right: Math.round(node.getBoundingClientRect().right), left: Math.round(node.getBoundingClientRect().left) })).filter((item) => item.right > innerWidth + 1 || item.left < -1).slice(0, 12))
    throw new Error(`The mobile horizon overflows horizontally by ${overflow}px: ${JSON.stringify(offenders)}`)
  }
  for (const [name, viewport] of [
    ["tablet-landscape", { width: 1024, height: 768 }],
    ["tablet-portrait", { width: 768, height: 1024 }],
  ]) {
    await page.setViewportSize(viewport)
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
    await page.waitForFunction(() => (window.__world?.progress ?? 0) > .99, { timeout: 10000 })
    await page.waitForTimeout(120)
    const bounds = await page.locator(".final-primer-wordmark").evaluate((node) => {
      const rect = node.getBoundingClientRect()
      return { left: rect.left, right: rect.right, width: document.documentElement.scrollWidth }
    })
    if (bounds.left < -1 || bounds.right > viewport.width + 1 || bounds.width > viewport.width + 1) {
      throw new Error(`${name} horizon has horizontal clipping or overflow: ${JSON.stringify(bounds)}`)
    }
    await page.screenshot({ path: resolve(output, `public-${name}.png`) })
  }
  await page.setViewportSize({ width: 390, height: 844 })

  const publicAxe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()
  const critical = publicAxe.violations.filter((item) => ["serious", "critical"].includes(item.impact ?? ""))
  if (critical.length) throw new Error(`Public final section axe serious/critical issues: ${critical.map((item) => item.id).join(", ")}`)

  const horizonLinks = await page.locator(".horizon-content a, .horizon-footer a").evaluateAll((links) => links.map((link) => ({ href: link.getAttribute("href"), label: link.getAttribute("aria-label") || link.textContent?.trim() })))
  for (const href of ["/register", "/login", "/world"]) {
    if (!horizonLinks.some((link) => link.href === href)) throw new Error(`Public footer is missing the ${href} destination.`)
  }
  await page.locator(".horizon-actions a").first().focus()
  const focused = new Set()
  for (let i = 0; i < horizonLinks.length + 4; i++) {
    await page.keyboard.press("Tab")
    const href = await page.evaluate(() => document.activeElement instanceof HTMLAnchorElement ? document.activeElement.getAttribute("href") : null)
    if (href) focused.add(href)
  }
  const missingFocus = horizonLinks.filter((link) => link.href && !focused.has(link.href))
  if (missingFocus.length) throw new Error(`Keyboard Tab missed horizon links: ${missingFocus.map((link) => link.href).join(", ")}`)
  console.log(`GATE public CTA/footer targets and keyboard access: ${horizonLinks.length} links reachable`)

  await page.locator(".horizon-actions").getByRole("link", { name: "Sign in" }).click()
  await page.waitForURL("**/login", { timeout: 5000 })
  await page.getByRole("heading", { name: "A tutor that adapts." }).waitFor({ state: "visible", timeout: 10000 })
  if (await page.getByRole("heading", { name: "A tutor that adapts." }).count() !== 1) throw new Error("Login story heading is missing.")
  if (await page.locator(".auth-story .brand-lockup").count()) throw new Error("The duplicate top-left PRIMER lockup remains on login.")
  console.log("GATE login has a distinct tutor heading without the duplicate brand lockup: passed")

  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(`${base}/explore?motion=full&debug=1`)
  await page.locator(".primer-canvas canvas").waitFor({ state: "visible", timeout: 20000 })
  await page.locator(".descent-world").waitFor({ state: "visible" })
  await page.waitForFunction(() => getComputedStyle(document.querySelector(".world-nav")).opacity === "1")
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight * .48))
  await page.waitForFunction(() => (window.__world?.progress ?? 0) > .25 && (window.__world?.progress ?? 1) < .7, { timeout: 10000 })
  await page.waitForFunction(() => getComputedStyle(document.querySelector(".world-nav")).opacity === "0", { timeout: 5000 })
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
  await page.waitForFunction(() => (window.__world?.progress ?? 0) > 0.99, { timeout: 10000 })
  await page.waitForFunction(() => {
    const p = window.__world?.cameraPos
    return Boolean(p && Math.hypot(p[0], p[1] - .35, p[2] - 7.6) < .25)
  }, { timeout: 12000 })
  if (await page.locator(".horizon-dot").count() !== 19) throw new Error("Authenticated footer must show exactly 19 concept dots.")
  if (await page.locator(".horizon-lit-count").count()) throw new Error("The authenticated footer still shows the lit-count readout.")
  if (await page.locator(".world-nav").evaluate((node) => Number(getComputedStyle(node).opacity)) < .99) throw new Error("Navigation did not reappear at the final scene.")
  await page.getByRole("link", { name: "Continue learning" }).waitFor()
  const continueHref = await page.getByRole("link", { name: "Continue learning" }).getAttribute("href")
  if (continueHref !== "/practice?concept_id=concept-6") throw new Error(`Continue learning target mismatch: ${continueHref}`)
  await page.addStyleTag({ content: ".world-debug-hud{display:none!important}" })
  await page.screenshot({ path: resolve(output, "authenticated-desktop.png") })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.waitForTimeout(250)
  await page.screenshot({ path: resolve(output, "authenticated-mobile.png") })
  const authenticatedMobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  if (authenticatedMobileOverflow > 1) throw new Error(`Authenticated mobile horizon overflows by ${authenticatedMobileOverflow}px.`)
  const tutorLink = page.locator(".horizon-footer a", { hasText: "Tutor" })
  if (await tutorLink.getAttribute("href") !== "/tutor") throw new Error("Tutor footer link does not target /tutor.")

  const finalAxe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()
  const finalCritical = finalAxe.violations.filter((item) => ["serious", "critical"].includes(item.impact ?? ""))
  if (finalCritical.length) throw new Error(`Authenticated final section axe serious/critical issues: ${finalCritical.map((item) => item.id).join(", ")}`)

  await page.evaluate(() => window.scrollTo(0, 0))
  await page.waitForFunction(() => (window.__world?.progress ?? 1) < .01, { timeout: 10000 })
  if (await page.locator(".world-nav").evaluate((node) => Number(getComputedStyle(node).opacity)) < .99) throw new Error("Navigation did not reappear at the top of Explore.")
  if (await page.locator(".world-progress-readout").evaluate((node) => getComputedStyle(node).visibility) === "hidden") throw new Error("World controls stayed hidden after scrolling back up.")
  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
  await page.waitForFunction(() => (window.__world?.progress ?? 0) > .99, { timeout: 10000 })
  const reducedOpacity = await page.locator(".final-primer-reveal").evaluate((node) => Number(getComputedStyle(node).opacity))
  if (reducedOpacity < .99) throw new Error(`Reduced motion left the wordmark hidden at opacity ${reducedOpacity}.`)
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole("link", { name: "Continue learning" }).click()
  await page.waitForURL((url) => url.pathname === "/practice" && url.searchParams.get("concept_id") === "concept-6", { timeout: 10000 })
  console.log("GATE authenticated Continue learning navigates to the most recent available concept: passed")
  await page.goto(`${base}/tutor?motion=full&debug=1`)
  await page.locator(".tutor-page .tutor-content").waitFor({ state: "visible", timeout: 15000 })
  await page.locator(".experience-loader.is-complete").waitFor({ state: "attached", timeout: 15000 })
  await page.waitForTimeout(450)
  const tutorStyle = await page.locator(".tutor-page .tutor-content").evaluate((node) => {
    const style = getComputedStyle(node)
    return { background: style.backgroundColor, border: style.borderTopWidth, left: node.getBoundingClientRect().left }
  })
  if (tutorStyle.background !== "rgba(0, 0, 0, 0)" || tutorStyle.border !== "0px" || tutorStyle.left < (page.viewportSize()?.width ?? 1440) * .3) {
    throw new Error(`Tutor layout still has a surface or is not shifted right: ${JSON.stringify(tutorStyle)}`)
  }
  await page.addStyleTag({ content: ".world-debug-hud{display:none!important}" })
  await page.screenshot({ path: resolve(output, "tutor-desktop.png") })
  console.log("GATE authenticated route target, controls restore, reduced-motion, axe, and open right-aligned Tutor layout: passed")
  console.log(`Screenshots saved under ${output}`)
} finally {
  await browser.close()
}

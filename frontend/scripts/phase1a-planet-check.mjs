import assert from "node:assert/strict"
import { mkdir } from "node:fs/promises"
import { resolve } from "node:path"
import { chromium } from "@playwright/test"

const base = process.env.VISUAL_BASE_URL ?? "http://127.0.0.1:5198"
const output = resolve("docs/repair/screens/phase1a")
const conceptData = [
  ["intro", "Introduction to Polynomials", [], "estimated_strong"],
  ["terms_coeff", "Terms and Coefficients", ["intro"], "learning"],
  ["degree", "Degree of a Polynomial", ["intro"], "learning"],
  ["classify_terms", "Classification by Number of Terms", ["terms_coeff"], "available"],
  ["classify_degree", "Classification by Degree", ["degree"], "available"],
  ["value_at_point", "Value at a Point", ["intro"], "available"],
  ["zero_of_poly", "Zero of a Polynomial", ["value_at_point"], "available"],
  ["zero_linear", "Zero of a Linear Polynomial", ["zero_of_poly", "classify_degree"], "needs_reinforcement"],
  ["add_sub", "Polynomial Addition and Subtraction", ["terms_coeff"], "not_explored"],
  ["multiply", "Polynomial Multiplication", ["add_sub"], "not_explored"],
  ["identities_square", "Algebraic Identities: Squares", ["multiply"], "not_explored"],
  ["identities_cubic", "Algebraic Identities: Cubes", ["identities_square"], "not_explored"],
  ["long_division", "Polynomial Long Division", ["multiply", "degree"], "not_explored"],
  ["remainder_theorem", "Remainder Theorem", ["value_at_point", "long_division"], "not_explored"],
  ["factor_theorem", "Factor Theorem", ["remainder_theorem", "zero_of_poly"], "not_explored"],
  ["factor_common", "Common Factorisation", ["terms_coeff"], "not_explored"],
  ["factor_quadratic", "Quadratic Factorisation", ["factor_common", "multiply"], "not_explored"],
  ["factor_by_identities", "Factorisation Using Identities", ["identities_square", "factor_common"], "not_explored"],
  ["factor_cubic", "Cubic Factorisation", ["factor_theorem", "long_division"], "not_explored"],
].map(([slug, name, prerequisiteSlugs, status]) => ({
  concept_id: `c9.poly.${slug}`,
  name,
  description: name,
  prerequisites: prerequisiteSlugs.map((id) => `c9.poly.${id}`),
  status,
  available: ["estimated_strong", "learning", "available", "needs_reinforcement"].includes(status),
  estimated_understanding: null,
  interaction_count: 0,
  correct_count: 0,
  last_activity_at: null,
}))

await mkdir(output, { recursive: true })
const browser = await chromium.launch({
  headless: true,
  args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
})

try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  await context.route("**/api/**", async (route) => {
    const url = new URL(route.request().url())
    const data = url.pathname === "/api/me"
      ? { user: { id: 1, email: "learner@example.test", display_name: "Learner", role: "student" } }
      : url.pathname === "/api/learning-map"
        ? { concepts: conceptData }
        : {}
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(data) })
  })
  await context.addInitScript(() => {
    sessionStorage.setItem("primer.accessToken", "visual-test-token")
    localStorage.setItem("primer.intro.v1", "1")
  })
  const page = await context.newPage()
  const reports = []

  for (const [label, viewport] of [
    ["desktop", { width: 1440, height: 900 }],
    ["mobile", { width: 390, height: 844 }],
  ]) {
    await page.setViewportSize(viewport)
    await page.goto(`${base}/explore?motion=full&debug=1`)
    await page.locator(".primer-canvas canvas").waitFor({ state: "visible", timeout: 20000 })
    await page.waitForFunction(() => window.__world?.webgl === "WebGL2", { timeout: 20000 })
    await page.waitForFunction(() => window.__world?.conceptCount === 19, { timeout: 10000 })
    await page.waitForTimeout(1200)
    const screenshot = await page.screenshot({ path: resolve(output, `explore-${label}-after.png`) })
    const sample = await page.evaluate(async ({ screenshotBase64, viewportHeight }) => {
      const image = new Image()
      image.src = `data:image/png;base64,${screenshotBase64}`
      await image.decode()
      const canvas = document.createElement("canvas")
      canvas.width = image.width
      canvas.height = image.height
      const context = canvas.getContext("2d", { willReadFrequently: true })
      if (!context) throw new Error("Canvas 2D context unavailable for screenshot analysis")
      context.drawImage(image, 0, 0)
      const { data } = context.getImageData(0, 0, canvas.width, canvas.height)
      const centerX = canvas.width / 2
      const centerY = viewportHeight / 2
      const radius = viewportHeight * 0.105
      let red = 0, green = 0, blue = 0, nearWhite = 0, count = 0
      for (let y = Math.floor(centerY - radius); y < centerY + radius; y += 1) {
        for (let x = Math.floor(centerX - radius); x < centerX + radius; x += 1) {
          if ((x - centerX) ** 2 + (y - centerY) ** 2 > radius ** 2) continue
          const index = (y * canvas.width + x) * 4
          const r = data[index], g = data[index + 1], b = data[index + 2]
          red += r; green += g; blue += b
          if (r > 235 && g > 230 && b > 235) nearWhite += 1
          count += 1
        }
      }
      return {
        meanRgb: [red, green, blue].map((channel) => Number((channel / count).toFixed(1))),
        nearWhiteFraction: Number((nearWhite / count).toFixed(3)),
      }
    }, { screenshotBase64: screenshot.toString("base64"), viewportHeight: viewport.height })

    // The recorded current render has pink/lilac separation (R-G > 35) and no
    // near-white pixels in the sampled interior. Reject an overexposed disc if
    // it occupies most of this screenshot-derived planet region.
    assert.ok(sample.nearWhiteFraction < 0.5, `${label}: planet interior is majority near-white: ${JSON.stringify(sample)}`)
    assert.ok(sample.meanRgb[0] - sample.meanRgb[1] > 15, `${label}: pink/lilac separation is lost: ${JSON.stringify(sample)}`)
    reports.push({ viewport: label, conceptCount: 19, ...sample })

    await page.evaluate(() => scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * 0.4))
    await page.waitForFunction(() => Math.abs((window.__world?.progress ?? 0) - 0.4) < 0.02, { timeout: 10000 })
    await page.waitForTimeout(900)
    const sunriseImage = await page.screenshot({ path: resolve(output, `explore-${label}-sunrise-after.png`) })
    const sunrise = await page.evaluate(async ({ screenshotBase64, viewportHeight }) => {
      const image = new Image()
      image.src = `data:image/png;base64,${screenshotBase64}`
      await image.decode()
      const canvas = document.createElement("canvas")
      canvas.width = image.width
      canvas.height = image.height
      const context = canvas.getContext("2d", { willReadFrequently: true })
      if (!context) throw new Error("Canvas 2D context unavailable for screenshot analysis")
      context.drawImage(image, 0, 0)
      const { data } = context.getImageData(0, 0, canvas.width, canvas.height)
      const centerX = canvas.width / 2
      const centerY = viewportHeight / 2
      const radius = viewportHeight * 0.105
      let red = 0, green = 0, blue = 0, count = 0
      for (let y = Math.floor(centerY - radius); y < centerY + radius; y += 1) {
        for (let x = Math.floor(centerX - radius); x < centerX + radius; x += 1) {
          if ((x - centerX) ** 2 + (y - centerY) ** 2 > radius ** 2) continue
          const index = (y * canvas.width + x) * 4
          red += data[index]; green += data[index + 1]; blue += data[index + 2]; count += 1
        }
      }
      return { meanRgb: [red, green, blue].map((channel) => Number((channel / count).toFixed(1))) }
    }, { screenshotBase64: sunriseImage.toString("base64"), viewportHeight: viewport.height })
    assert.ok(sunrise.meanRgb[0] - sunrise.meanRgb[1] > 10, `${label}: planet lost pink/lilac definition during sunrise: ${JSON.stringify(sunrise)}`)
    reports.push({ sunriseViewport: label, ...sunrise })
  }

  const publicContext = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  await publicContext.addInitScript(() => localStorage.setItem("primer.intro.v1", "1"))
  const publicPage = await publicContext.newPage()
  for (const [label, viewport] of [
    ["desktop", { width: 1440, height: 900 }],
    ["mobile", { width: 390, height: 844 }],
  ]) {
    await publicPage.setViewportSize(viewport)
    await publicPage.goto(`${base}/?motion=full&debug=1`)
    await publicPage.locator(".primer-canvas canvas").waitFor({ state: "visible", timeout: 20000 })
    await publicPage.waitForFunction(() => window.__world?.webgl === "WebGL2", { timeout: 20000 })
    await publicPage.waitForTimeout(700)
    await publicPage.screenshot({ path: resolve(output, `public-${label}-hero-after.png`) })
    await publicPage.evaluate(() => scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * 0.26))
    await publicPage.waitForFunction(() => Math.abs((window.__world?.progress ?? 0) - 0.26) < 0.02, { timeout: 10000 })
    await publicPage.waitForTimeout(700)
    const fogOpacity = await publicPage.locator(".world-fog-wash").evaluate((node) => Number(getComputedStyle(node).opacity))
    assert.ok(fogOpacity > 0.15 && fogOpacity < 0.19, `${label}: whiteout fog wash opacity out of expected range: ${fogOpacity}`)
    await publicPage.screenshot({ path: resolve(output, `public-${label}-whiteout-after.png`) })
    reports.push({ publicViewport: label, whiteoutFogOpacity: Number(fogOpacity.toFixed(3)) })
  }

  await publicContext.close()
  console.log(`Phase 1A planet pixel and fog checks passed: ${JSON.stringify(reports)}`)
} finally {
  await browser.close()
}

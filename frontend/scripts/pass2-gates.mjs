import { chromium } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { mkdir, readFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const base = process.env.PASS2_BASE_URL ?? 'http://primer.local'
const root = resolve('../docs/screens')
const pass2 = resolve(root, 'pass2')
await mkdir(pass2, { recursive: true })

const names = [
  'Introduction to Polynomials','Terms and Coefficients','Degree of a Polynomial','Classification by Number of Terms','Classification by Degree','Value at a Point','Zero of a Polynomial','Zero of a Linear Polynomial','Polynomial Addition and Subtraction','Polynomial Multiplication','Algebraic Identities: Squares','Algebraic Identities: Cubes','Polynomial Long Division','Remainder Theorem','Factor Theorem','Common Factorisation','Quadratic Factorisation','Factorisation Using Identities','Cubic Factorisation',
]
const ids = ['intro','terms_coeff','degree','classify_terms','classify_degree','value_at_point','zero_of_poly','zero_linear','add_sub','multiply','identities_square','identities_cubic','long_division','remainder_theorem','factor_theorem','factor_common','factor_quadratic','factor_by_identities','factor_cubic'].map((id) => `c9.poly.${id}`)
const concepts = names.map((name, i) => ({
  concept_id: ids[i], name, description: `${name} in the shared learning graph.`,
  prerequisites: i ? [ids[i - 1]] : [],
  status: i < 2 ? 'estimated_strong' : i < 5 ? 'learning' : i === 7 ? 'needs_reinforcement' : i < 10 ? 'available' : 'not_explored',
  available: i < 10, estimated_understanding: i < 5 ? .72 + i * .04 : null,
  interaction_count: i < 5 ? 3 + i : 0, correct_count: i < 5 ? 2 + i : 0,
  last_activity_at: i < 2 ? '2026-11-18T12:00:00Z' : null,
}))
const progress = {
  concepts: concepts.map((concept) => ({ concept_id: concept.concept_id, name: concept.name, estimated_understanding: concept.estimated_understanding, interaction_count: concept.interaction_count, correct_count: concept.correct_count, last_activity_at: concept.last_activity_at })),
  recent_activity: [0, 1, 2, 3].map((i) => ({ concept_id: ids[i], concept_name: names[i], correct: i !== 3, estimated_understanding_after: .6 + i * .06, answered_at: `2026-11-${String(15 + i).padStart(2, '0')}T12:00:00Z` })),
}
const assignment = { assignment_id: 'fixture-assignment', question_id: 'fixture-question', external_id: 'fixture', concept_id: ids[1], difficulty: 1, question_text: 'Simplify the expression \\(2x + 3x\\).', hints: ['Combine like terms.'] }

async function installApiFixtures(context) {
  await context.addInitScript(() => { sessionStorage.setItem('primer.accessToken', 'test-only-playwright-token') })
  await context.route('**/*', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (!path.startsWith('/api/')) {
      const assetPath = path === '/' ? resolve('dist/index.html') : resolve('dist', `.${path}`)
      try {
        const body = await readFile(assetPath)
        const type = path.endsWith('.js') ? 'text/javascript' : path.endsWith('.css') ? 'text/css' : path.endsWith('.woff2') ? 'font/woff2' : path.endsWith('.woff') ? 'font/woff' : path.endsWith('.svg') ? 'image/svg+xml' : 'text/html'
        await route.fulfill({ status: 200, contentType: type, body })
      } catch {
        await route.fulfill({ status: 200, contentType: 'text/html', body: await readFile(resolve('dist/index.html')) })
      }
      return
    }
    const body = path === '/api/me' ? { user: { id: 1, email: 'learner@example.test', display_name: 'Learner', role: 'student' } }
      : path === '/api/learning-map' ? { concepts }
      : path === '/api/progress' ? progress
      : path === '/api/assignments/active' ? { assignment }
      : path === '/api/chat' ? { reply: 'Let’s reason through one step at a time.', concept_id: ids[1] }
      : { error: { code: 'NOT_FOUND', message: 'Test fixture has no matching endpoint.' } }
    await route.fulfill({ status: path === '/api/chat' ? 200 : 200, contentType: 'application/json', body: JSON.stringify(body) })
  })
}

async function diffRatio(page, first, second) {
  return page.evaluate(async ({ a, b }) => {
    const decode = (data) => new Promise((resolve, reject) => {
      const image = new Image(); image.onload = () => resolve(image); image.onerror = reject; image.src = `data:image/png;base64,${data}`
    })
    const [imageA, imageB] = await Promise.all([decode(a), decode(b)])
    const canvas = document.createElement('canvas'); canvas.width = imageA.width; canvas.height = imageA.height
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) throw new Error('Canvas pixel reader unavailable')
    ctx.drawImage(imageA, 0, 0); const pixelsA = ctx.getImageData(0, 0, canvas.width, canvas.height).data
    ctx.clearRect(0, 0, canvas.width, canvas.height); ctx.drawImage(imageB, 0, 0); const pixelsB = ctx.getImageData(0, 0, canvas.width, canvas.height).data
    let changed = 0
    for (let i = 0; i < pixelsA.length; i += 4) if (Math.abs(pixelsA[i] - pixelsB[i]) + Math.abs(pixelsA[i + 1] - pixelsB[i + 1]) + Math.abs(pixelsA[i + 2] - pixelsB[i + 2]) > 24) changed += 1
    return changed / (pixelsA.length / 4) * 100
  }, { a: first.toString('base64'), b: second.toString('base64') })
}

const browser = await chromium.launch({ headless: true, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] })
try {
  const introContext = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  await installApiFixtures(introContext)
  const introPage = await introContext.newPage()
  await introPage.goto(`${base}/`, { waitUntil: 'domcontentloaded' })
  await introPage.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await introPage.reload({ waitUntil: 'domcontentloaded' })
  await introPage.waitForSelector('.planet-intro')
  const introFrames = []
  for (const [i, seconds] of [0, 1, 2.5, 4, 6].entries()) {
    if (seconds) await introPage.waitForTimeout((seconds - [0, 1, 2.5, 4, 6][i - 1]) * 1000)
    const frame = await introPage.screenshot({ path: resolve(root, `intro-${seconds === 2.5 ? '2-5' : seconds}.png`) })
    introFrames.push(frame)
  }
  const introDiffs = []
  for (let i = 1; i < introFrames.length; i++) introDiffs.push(await diffRatio(introPage, introFrames[i - 1], introFrames[i]))
  console.log(`GATE 3 intro frames: saved 5 (${introDiffs.map((value) => `${value.toFixed(2)}%`).join(', ')} adjacent changed pixels); all visibly different: ${introDiffs.every((value) => value > .5)}`)
  await introContext.close()

  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
  await installApiFixtures(context)
  const page = await context.newPage()
  await page.goto(`${base}/explore`)
  await page.evaluate(() => localStorage.setItem('primer-intro-seen', '1'))
  await page.reload()
  await page.locator('.primer-canvas').waitFor({ state: 'visible', timeout: 20000 })
  await page.waitForTimeout(2000)
  const canvas = page.locator('.primer-canvas')
  const t2 = await canvas.screenshot()
  await page.waitForTimeout(3000)
  const t5 = await canvas.screenshot()
  const planetDiff = await diffRatio(page, t2, t5)
  console.log(`GATE 2 /explore planet pixel difference (t=2s vs t=5s): ${planetDiff.toFixed(2)}% (required >0.50%)`)

  await page.goto(`${base}/progress`)
  await page.locator('.journal-story').waitFor()
  const chapterStates = []
  for (let step = 0; step < 6; step++) {
    await page.evaluate((index) => { const max = document.documentElement.scrollHeight - innerHeight; scrollTo(0, max * index / 5) }, step)
    await page.waitForTimeout(550)
    const state = await page.locator('.journal-story').getAttribute('data-chapter')
    const illumination = await page.locator('.journal-planet').getAttribute('data-illumination')
    const shot = await page.screenshot({ path: resolve(pass2, `progress-step-${step + 1}.png`) })
    chapterStates.push({ state, illumination, shot })
  }
  const uniqueChapters = new Set(chapterStates.map((item) => item.state)).size
  const uniqueIllumination = new Set(chapterStates.map((item) => item.illumination)).size
  console.log(`GATE 4 /progress six scroll steps: chapters=${[...new Set(chapterStates.map((item) => item.state))].join(',')}; distinct illumination states=${uniqueIllumination}; story changes: ${uniqueChapters >= 4 && uniqueIllumination >= 4}`)

  const routes = ['/', '/explore', '/practice', '/progress', '/review', '/tutor']
  const contrastResults = []
  for (const routePath of routes) {
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto(`${base}${routePath}`)
    await page.waitForTimeout(routePath === '/' ? 350 : 900)
    if (routePath !== '/') await page.screenshot({ path: resolve(pass2, `${routePath.slice(1)}-desktop.png`) })
    if (routePath === '/') await page.screenshot({ path: resolve(pass2, 'home-desktop.png') })
    const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
    const contrast = axe.violations.filter((violation) => violation.id === 'color-contrast')
    contrastResults.push({ routePath, count: contrast.length, nodes: contrast.flatMap((violation) => violation.nodes.map((node) => node.target.join(', '))) })
    const brandCount = await page.locator('.world-nav-brand, .planet-wordmark').count()
    if (brandCount > 1) console.log(`GATE 6 duplicate brand failure ${routePath}: ${brandCount}`)
    await page.setViewportSize({ width: 390, height: 844 })
    await page.screenshot({ path: resolve(pass2, `${routePath === '/' ? 'home' : routePath.slice(1)}-mobile.png`) })
  }
  console.log(`GATE 5 axe contrast violations: ${JSON.stringify(contrastResults)}`)
  console.log(`GATE 7 responsive screenshots: ${routes.length * 2} files saved to docs/screens/pass2/`)
  await context.close()

  if (planetDiff <= .5 || introDiffs.some((value) => value <= .5) || uniqueChapters < 4 || uniqueIllumination < 4 || contrastResults.some((item) => item.count)) process.exitCode = 1
} finally {
  await browser.close()
}

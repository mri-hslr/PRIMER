import { mkdir } from "node:fs/promises"
import path from "node:path"
import { chromium } from "@playwright/test"

const phase = process.argv[2]
if (!phase) throw new Error("Pass a phase number, for example: npm run capture:phase -- 1")

const root = path.resolve(process.cwd(), "..")
const output = path.join(root, "docs", "screens")
const baseUrl = process.env.PRIMER_SCREENSHOT_URL ?? "http://127.0.0.1:4173"
const routePath = process.env.PRIMER_SCREENSHOT_PATH ?? "/world"
await mkdir(output, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
})

for (const viewport of [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }]) {
  const page = await browser.newPage({ viewport, deviceScaleFactor: 1, reducedMotion: "no-preference" })
  const errors = []
  page.on("pageerror", (error) => errors.push(error.message))
  page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()) })
  await page.goto(`${baseUrl}${routePath}`, { waitUntil: "networkidle" })
  if (routePath !== "/world") {
    await page.waitForTimeout(900)
    await page.screenshot({ path: path.join(output, `phase-${phase}-${viewport.name}.png`) })
    console.log(`${viewport.name}: saved ${routePath} page`)
    if (errors.length) console.error(`${viewport.name} browser errors:\n${errors.join("\n")}`)
    await page.close()
    continue
  }
  if (await page.getByRole("button", { name: "Skip introduction" }).count()) {
    if (phase === "3") {
      await page.waitForFunction(() => {
        const button = document.querySelector(".intro-begin")
        return button && Number.parseFloat(getComputedStyle(button).opacity) > 0.95
      }, { timeout: 5000 })
      await page.screenshot({ path: path.join(output, `phase-${phase}-${viewport.name}-intro.png`) })
      await page.getByRole("button", { name: "Begin" }).click()
    } else await page.getByRole("button", { name: "Skip introduction" }).click()
  }
  await page.locator("canvas").waitFor({ state: "visible", timeout: 20_000 })
  await page.waitForTimeout(1200)
  await page.screenshot({ path: path.join(output, `phase-${phase}-${viewport.name}.png`) })
  console.log(`${viewport.name}: heading ${JSON.stringify(await page.locator(".planet-heading").evaluate((element) => { const rect = element.getBoundingClientRect(); const style = getComputedStyle(element); return { x: rect.x, y: rect.y, width: rect.width, height: rect.height, display: style.display, opacity: style.opacity, zIndex: style.zIndex, color: style.color, background: style.backgroundColor, stack: document.elementsFromPoint(30, 30).slice(0, 4).map((item) => item.className?.toString()) } }))}`)
  console.log(`${viewport.name}: saved phase-${phase}-${viewport.name}.png`)
  await page.getByRole("button", { name: "List view" }).click()
  await page.waitForSelector(".planet-list-view")
  await page.screenshot({ path: path.join(output, `phase-${phase}-${viewport.name}-list.png`) })
  const cubic = page.locator(".planet-list-item").filter({ hasText: "Cubic Factorisation" })
  await cubic.click()
  await page.getByRole("heading", { name: "Cubic Factorisation" }).waitFor()
  await page.waitForTimeout(1300)
  await page.screenshot({ path: path.join(output, `phase-${phase}-${viewport.name}-detail.png`) })
  console.log(`${viewport.name}: list and concept detail interactions captured`)
  if (errors.length) console.error(`${viewport.name} browser errors:\n${errors.join("\n")}`)
  await page.close()
}

await browser.close()

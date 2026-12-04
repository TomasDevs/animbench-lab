import { createRequire } from 'node:module'
import { writeFileSync } from 'node:fs'
const require = createRequire(new URL('../../../animbench/package.json', import.meta.url))
const { chromium } = require('playwright')

const OUT = new URL('.', import.meta.url).pathname
const BASE = 'http://localhost:4173/animbench-lab/'
const techniques = (process.argv[2] ?? 'raf,css-transition,raf-left-top').split(',')
const scene = process.argv[3] ?? 'grid'
const complexity = Number(process.argv[4] ?? 2000)

const browser = await chromium.launch({ headless: false })
for (const technique of techniques) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
  await page.goto(`${BASE}bench.html?technique=${technique}&scene=${scene}&complexity=${complexity}&seed=42&window=8000&mode=bench`)
  await page.waitForFunction(() => window.__benchReady === true, null, { timeout: 30000 })
  if (process.env.NO_WILL_CHANGE) await page.addStyleTag({ content: '.scene-grid__item{will-change:auto!important}' })
  await new Promise((r) => setTimeout(r, 2000))
  await browser.startTracing(page, {
    categories: process.env.LEAN
      ? ['benchmark', 'disabled-by-default-devtools.timeline.frame', 'blink.user_timing']
      : ['devtools.timeline', 'disabled-by-default-devtools.timeline.frame', 'viz', 'cc', 'benchmark', 'blink', 'blink.user_timing'],
  })
  const anchor = await page.evaluate(() => { console.timeStamp('anchor'); performance.mark('anchor'); return performance.now() })
  await page.evaluate(() => { void window.__benchStart() })
  await page.waitForFunction(() => window.__benchDone === true, null, { timeout: 120000, polling: 1000 })
  const buffer = await browser.stopTracing()
  const result = await page.evaluate(() => window.__benchResult)
  const name = `${technique}-${scene}-${complexity}${process.env.NO_WILL_CHANGE ? '-nowc' : ''}${process.env.LEAN ? '-lean' : ''}`
  writeFileSync(`${OUT}${name}.trace.json`, buffer)
  writeFileSync(`${OUT}${name}.result.json`, JSON.stringify({ anchor, result }))
  console.log('done', name, (buffer.length / 1e6).toFixed(1), 'MB')
  await page.close()
}
await browser.close()

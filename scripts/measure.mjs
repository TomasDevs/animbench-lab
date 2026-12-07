#!/usr/bin/env node
// Runs measurement blocks one after another on any desktop system.
//
//   pnpm measure                       every block in data/final without results
//   pnpm measure lottie                one block
//   pnpm measure --data data/final-windows main-frames main-cpu
//   pnpm measure --check               one short run that only prints the conditions
//
// For each run it builds the app fresh, serves it from `vite preview` (never
// the dev server), checks the conditions it can check itself and runs the
// pinned animbench release. The tool enforces the rest: power source, refresh
// rate, hardware acceleration and keeping the machine awake during a batch.
//
// A block that already holds results is skipped: animbench appends to the
// output file, and two batches in one file would mix conditions.

import { spawn, spawnSync } from 'node:child_process'
import { createWriteStream, existsSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

const TOOL = 'animbench@0.2.1'
const PORT = 4173
const PAGE = `http://localhost:${PORT}/animbench-lab/bench.html`
const PAUSE_MS = 15_000

/** Plan order. Battery blocks (battery, battery-lpm…) run only when named: they need the charger unplugged. */
const ORDER = [
  'd10-trace-overhead',
  'main-frames',
  'main-cpu',
  'sweep-vo5',
  'left-top',
  'left-top-cpu',
  'lottie',
  'view-transition',
  'scroll-driven',
  'react-motion',
]
const explicitOnly = (block) => block.startsWith('battery')

const WINDOWS = process.platform === 'win32'
const ROOT = resolve(import.meta.dirname, '..')

function parseArgs(argv) {
  let data = 'data/final'
  let check = false
  const blocks = []
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--data') data = argv[++i] ?? data
    else if (argv[i] === '--check') check = true
    else if (argv[i] === '--help' || argv[i] === '-h') {
      console.log('Usage: pnpm measure [--data <dir>] [block ...]\n       pnpm measure --check')
      process.exit(0)
    } else blocks.push(argv[i])
  }
  return { data: resolve(ROOT, data), blocks, check }
}

function hasResults(dir) {
  return existsSync(join(dir, 'runs.ndjson'))
}

/** animbench writes summary.csv when a batch ends, even an aborted one; runs without it were cut off. */
function wasInterrupted(dir) {
  return existsSync(join(dir, 'config.json')) && hasResults(dir) && !existsSync(join(dir, 'summary.csv'))
}

function chooseBlocks(dataDir, named) {
  if (named.length > 0) return named
  const present = new Set(readdirSync(dataDir).filter((d) => existsSync(join(dataDir, d, 'config.json'))))
  const ordered = ORDER.filter((b) => present.has(b))
  const extra = [...present].filter((b) => !ORDER.includes(b) && !explicitOnly(b)).sort()
  return [...ordered, ...extra].filter((b) => !hasResults(join(dataDir, b)))
}

/** Runs a command to completion with inherited output; throws on failure. */
function run(command, args) {
  const result = spawnSync(command, args, { cwd: ROOT, stdio: 'inherit', shell: WINDOWS })
  if (result.status !== 0) throw new Error(`${command} ${args.join(' ')} failed`)
}

/** Only one display may be connected: an external one would change the GPU load. */
function displayCount() {
  if (process.platform === 'darwin') {
    const out = spawnSync('system_profiler', ['SPDisplaysDataType'], { encoding: 'utf8' }).stdout ?? ''
    return (out.match(/Online: Yes/g) ?? []).length || null
  }
  if (WINDOWS) {
    const out = spawnSync(
      'powershell',
      ['-NoProfile', '-Command', '(Get-CimInstance -Namespace root\\wmi -ClassName WmiMonitorBasicDisplayParams | Where-Object Active).Count'],
      { encoding: 'utf8' },
    ).stdout
    const n = Number.parseInt(out ?? '', 10)
    return Number.isFinite(n) ? n : null
  }
  return null
}

async function answers() {
  try {
    return (await fetch(PAGE)).ok
  } catch {
    return false
  }
}

async function waitForPreview(child, timeoutMs = 30_000) {
  const until = Date.now() + timeoutMs
  while (Date.now() < until) {
    if (child.exitCode !== null) throw new Error('preview exited before it answered')
    if (await answers()) return
    await new Promise((r) => setTimeout(r, 500))
  }
  throw new Error(`preview did not answer on ${PAGE}`)
}

function batch(configPath, logPath) {
  return new Promise((resolveRun) => {
    const log = createWriteStream(logPath)
    const child = spawn('npx', ['-y', TOOL, 'batch', configPath], { cwd: ROOT, shell: WINDOWS })
    for (const stream of [child.stdout, child.stderr]) {
      stream.on('data', (chunk) => {
        process.stdout.write(chunk)
        log.write(chunk)
      })
    }
    child.on('close', (code) => log.end(() => resolveRun(code ?? 1)))
  })
}

/**
 * A throwaway batch outside the data folder: one short traced run, so the
 * header shows power source, low power mode, power plan, display rate and
 * hardware acceleration before hours of measurement are spent.
 */
function writeCheckConfig() {
  const dir = mkdtempSync(join(tmpdir(), 'animbench-check-'))
  const config = {
    target: {
      url: PAGE,
      matrix: { technique: ['raf'], scene: ['grid'], complexity: ['500'], window: ['20000'], seed: ['42'], mode: ['bench'] },
    },
    timing: { readyTimeoutMs: 30_000, runTimeoutMs: 300_000, cooldownMs: 0, traceFrames: true },
    batch: { repetitions: 1, warmupRuns: 0, shuffle: false, seed: 1, minFramesInWindow: 100 },
    browser: { headless: false, viewport: { width: 1280, height: 720 }, requireHardwareAcceleration: true, target: 'desktop' },
    output: { ndjsonPath: 'runs.ndjson', csvPath: 'summary.csv' },
    labels: { block: 'check' },
  }
  writeFileSync(join(dir, 'config.json'), JSON.stringify(config, null, 2))
  return dir
}

/**
 * The page is always measured in a 1280 x 720 viewport, so the resolution of
 * the display only matters if the browser window does not fit on it. The page
 * cannot see the real screen (Playwright emulates it), but the tool records the
 * host display. Windows reports physical pixels, so scaling must be 100 %.
 */
const WINDOW_NEEDS = { width: 1280, height: 720 + 110 }

export function screenFit(dir) {
  const file = join(dir, 'runs.ndjson')
  if (!existsSync(file)) return null
  const first = JSON.parse(readFileSync(file, 'utf8').split('\n')[0])
  const resolution = first.environment?.host?.display?.resolution
  const match = /^(\d+)x(\d+)$/.exec(resolution ?? '')
  if (!match) return 'display: resolution not reported; make sure a 1280 x 720 page plus the browser bar fits on screen'
  const [width, height] = [Number(match[1]), Number(match[2])]
  const scaling = WINDOWS ? ' at 100 % scaling' : ''
  if (width < WINDOW_NEEDS.width || height < WINDOW_NEEDS.height) {
    return `WARNING: display ${resolution} is too small for the measured window (needs about ${WINDOW_NEEDS.width} x ${WINDOW_NEEDS.height}${scaling})`
  }
  return `display: ${resolution}, the measured window fits${scaling}`
}

/** One line per block: run counts and whether every run shares its conditions. */
function summarise(dir) {
  const file = join(dir, 'runs.ndjson')
  if (!existsSync(file)) return 'no results written'
  const runs = readFileSync(file, 'utf8').trim().split('\n').map((line) => JSON.parse(line))
  const valid = runs.filter((r) => r.valid).length
  const kinds = new Set(
    runs.map((r) => JSON.stringify([r.toolVersion, r.environment?.browser, r.environment?.host?.display?.name])),
  )
  const mixed = kinds.size > 1 ? ', WARNING: conditions differ between runs' : ''
  return `${runs.length} runs, ${valid} valid${mixed}`
}

async function main() {
  const { data, blocks: named, check } = parseArgs(process.argv.slice(2))
  if (!check && existsSync(data)) {
    const cut = readdirSync(data).filter((b) => wasInterrupted(join(data, b)))
    if (cut.length > 0) {
      throw new Error(
        `interrupted: ${cut.join(', ')}. Rename runs.ndjson in that folder (for example to runs-interrupted.ndjson) and run again; the block will be measured from the start.`,
      )
    }
  }
  const blocks = check ? [] : chooseBlocks(data, named)
  if (!check && blocks.length === 0) {
    console.log(`Nothing to measure in ${data}: every block already has results.`)
    return
  }
  for (const block of blocks) {
    const dir = join(data, block)
    if (!existsSync(join(dir, 'config.json'))) throw new Error(`${block}: no config.json in ${dir}`)
    if (hasResults(dir)) throw new Error(`${block}: results already exist; move runs.ndjson away to measure again`)
  }

  const displays = displayCount()
  if (displays !== null && displays !== 1) {
    throw new Error(`${displays} displays connected; disconnect every external display first`)
  }
  if (displays === null) console.log('Display count could not be read; make sure only the built-in display is connected.')

  // Another server on the port would be measured instead of this build.
  if (await answers()) throw new Error(`port ${PORT} is already serving; stop that server first`)

  console.log(check ? 'Check run, nothing is saved to the data folder\n' : `Blocks: ${blocks.join(', ')}\n`)
  run('pnpm', ['build'])
  run('npx', ['-y', TOOL, 'install-browser'])

  const preview = spawn('pnpm', ['exec', 'vite', 'preview', '--strictPort', '--port', String(PORT)], {
    cwd: ROOT,
    shell: WINDOWS,
    stdio: 'ignore',
  })
  const results = []
  try {
    await waitForPreview(preview)
    if (check) {
      const dir = writeCheckConfig()
      const code = await batch(join(dir, 'config.json'), join(dir, 'batch.log'))
      results.push(`check: exit ${code}, ${summarise(dir)}; read the Power and Display lines above`)
      const fit = screenFit(dir)
      if (fit) results.push(fit)
    }
    for (const [index, block] of blocks.entries()) {
      if (index > 0) await new Promise((r) => setTimeout(r, PAUSE_MS))
      const dir = join(data, block)
      console.log(`\n=== ${block} (${index + 1}/${blocks.length}) ${new Date().toLocaleTimeString()} ===`)
      const code = await batch(join(dir, 'config.json'), join(dir, 'batch.log'))
      results.push(`${block}: exit ${code}, ${summarise(dir)}`)
    }
  } finally {
    // With a shell in between, only the whole tree takes vite down on Windows.
    if (WINDOWS && preview.pid) spawnSync('taskkill', ['/pid', String(preview.pid), '/T', '/F'])
    else preview.kill()
  }
  console.log(`\nDone ${new Date().toLocaleTimeString()}`)
  for (const line of results) console.log(`  ${line}`)
}

// Only when run directly, so importing the module never starts a measurement.
if (process.argv[1] && resolve(process.argv[1]) === resolve(import.meta.filename)) main().catch((error) => {
  console.error(`measure: ${error.message}`)
  process.exit(1)
})

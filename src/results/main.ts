import '../style.css'
import './results.css'
import { applyTheme, readTheme, themeToggle } from '../theme.ts'
import { applyLang, carry, decimal, langToggle, readLang, techniqueName, toggleClass, type Lang } from '../i18n.ts'
import { hrefWith } from '../theme.ts'
// The datasets are chosen here, in one place: the main matrix of the final
// measurement on each device, and next to it the hardware load (main-cpu) and
// the power conditions, written by analysis/final.py.
import macSummary from '../../analysis/output/final/main-frames/summary.json'
import macPage from '../../analysis/output/final/page.json'
import asusSummary from '../../analysis/output/final-windows-asus/main-frames/summary.json'
import asusPage from '../../analysis/output/final-windows-asus/page.json'

/**
 * Results page. Never measured: it reads the summary the analysis script writes
 * and draws it.
 *
 * Each device tells one story, and the charts use emphasis rather than six
 * categorical hues to tell it: the techniques the story is about in the accent,
 * the rest in a recessive gray. On the Mac one technique, CSS transitions,
 * falls away at high load while the rest stay on the display ceiling. On the
 * slower Windows laptop every technique falls, and the two the compositor runs
 * keep clearly more frames than the rest. Smoothness is judged from the frames
 * that reached the display (D10); the main thread's own frame rate follows as a
 * supplement. Every value is also in the table, so nothing depends on hover or
 * on telling colors apart.
 */

type Combination = {
  scene: string
  complexity: number
  technique: string
  runs: number
  refreshRatio: number
  refreshRatioMin: number
  refreshRatioMax: number
  overBudget: number
  p1Fps: number
  meanFps: number
  maxIntervalMs: number
  runRefreshRatios: number[]
  buckets: number[]
  differsFrom: number
  equivalentTo: number
  compared: number
  movedRefreshRatio: number
  movedRefreshRatioMin: number
  movedRefreshRatioMax: number
  droppedFrames: number
  movedDiffersFrom: number
  movedEquivalentTo: number
  movedCompared: number
}

type Metric = 'movedRefreshRatio' | 'refreshRatio'

type CpuRow = {
  scene: string
  complexity: number
  technique: string
  runs: number
  rendererCpu: number
  mainThreadBusy: number
  mainThreadLayout: number
  gpuBusy: number
}

type PowerLevel = { display: number; probe: number; dropped: number; runs: number }
type Verdict = { shift: number; ci95: number[]; different: boolean; equivalent: boolean }
type PowerRow = {
  technique: string
  mains: PowerLevel
  battery: PowerLevel
  /** Null where the low power block has no valid run (Energy Saver on the Asus, D22). */
  lowPower: PowerLevel | null
  batteryVsMains: { display: Verdict; probe: Verdict }
  lowPowerVsBattery: { display: Verdict | null; probe: Verdict | null }
}

type PageData = { cpu: CpuRow[]; power?: PowerRow[] }

type Summary = {
  dataset: string
  devices: string[]
  displays: string[]
  browsers: string[]
  firstDay: string
  lastDay: string
  validRuns: number
  equivalenceMargin: number | null
  combinations: Combination[]
}

type DeviceId = 'mac' | 'asus'
type Device = {
  name: string
  summary: Summary
  page: PageData
  /** The techniques the device's story is about, drawn in the accent. */
  focus: string[]
  /** macOS reports GPU busy for the whole system, Windows for the browser's GPU process. */
  gpuSystemWide: boolean
  /**
   * Complexity of the CPU chart. The top level by default; lower where the
   * processor is saturated at the top and every technique draws the same bar.
   */
  cpuChartAt?: number
  /**
   * What the power chart compares: battery against low power mode on the Mac,
   * mains against battery where the low power block yielded almost no valid run.
   */
  powerChart: 'lowPower' | 'battery'
}

// Typed against the shape analyze.py writes; a mismatch fails the type check.
const DEVICES: Record<DeviceId, Device> = {
  mac: { name: 'MacBook Air M3', summary: macSummary, page: macPage, focus: ['css-transition'], gpuSystemWide: true, powerChart: 'lowPower' },
  asus: { name: 'ASUS VivoBook 14', summary: asusSummary, page: asusPage, focus: ['waapi', 'css-keyframes'], gpuSystemWide: false, cpuChartAt: 500, powerChart: 'battery' },
}
const DEVICE_ORDER: DeviceId[] = ['mac', 'asus']

/** Same model as theme and language: the choice lives in the URL; the Mac is the default. */
function readDevice(): DeviceId {
  return new URLSearchParams(window.location.search).get('device') === 'asus' ? 'asus' : 'mac'
}

let deviceId = readDevice()
let device = DEVICES[deviceId]
let data: Summary = device.summary
let extra: PageData = device.page
const isFocus = (technique: string): boolean => device.focus.includes(technique)

const REFERENCE = 'raf'
const SCENES = ['grid', 'composite'] as const
const LABELS: Record<string, string> = {
  raf: 'requestAnimationFrame',
  'css-transition': 'CSS transitions',
  'css-keyframes': 'CSS keyframes',
  waapi: 'Web Animations API',
  gsap: 'GSAP',
  motion: 'Motion',
  'scroll-driven': 'Scroll-driven',
}
const BUCKET_LABELS = ['1', '2', '3', '4', '5+']
const SVG = 'http://www.w3.org/2000/svg'

const STRINGS = {
  en: {
    title: 'animbench-lab results',
    crumb: 'Results',
    pilotStrong: 'Pilot data. ',
    pilot: 'A verification run used to tune the method, not the thesis results. It has no CPU sampling and a 10 s window at every complexity. Frames are counted on the main thread: where the compositor runs the animation, the display can still receive every frame (deviation D10 in the measurement plan).',
    validRuns: (n: number) => `${n} valid runs`,
    ratioTitle: 'Frames that reached the display',
    ratioLead: 'Share of the display’s refresh rate in which the picture moved, from the compositor trace. Median of ten runs in the steady-state window; 1.00 means a new picture on every refresh.',
    probeTitle: 'Frames of the main thread',
    probeLead: 'The same share counted on the page’s main thread. Where the compositor runs the animation, the display can stay smooth while the main thread falls behind.',
    ratioAria: (scene: string) => `Refresh ratio by complexity on the ${scene} scene`,
    others: 'Other techniques',
    elements: (n: number) => `${n} elements`,
    bucketTitle: (n: number) => `How long frames took at ${n} elements`,
    bucketLead: 'Share of main-thread frames lasting one, two or more frame budgets. A pile at 2 means the main thread keeps up with only every other frame.',
    bucketAria: (technique: string, scene: string) => `Share of frames by length in frame budgets, ${technique} on ${scene}`,
    bucketHit: (bucket: string, share: string) => `${bucket} frame budgets: ${share}`,
    bucketTip: (bucket: string) => `${bucket} × frame budget`,
    ofFrames: (technique: string) => `of frames, ${technique}`,
    tableTitle: 'All values',
    tableLead: 'Pairwise Mann–Whitney tests with Holm correction against the other techniques of the same scene and complexity, on the display share.',
    margin: (m: string) => ` Equivalent means the 90 % interval of the difference lies within ±${m}.`,
    columns: ['Technique', 'Display', 'Range', 'Dropped frames', 'Main thread', 'Against the others'],
    differs: (n: number, of: number) => `differs from ${n} of ${of}`,
    equivalent: (n: number, of: number) => `equivalent to ${n} of ${of}`,
    undecided: 'undecided',
    footer: 'Computed from the raw frame timestamps by analysis/analyze.py. The method and its reasoning are in docs/measurement-protocol.md and docs/final-measurement-plan.md.',
    techniques: 'What each technique is: Techniques',
    theme: { light: 'Switch to light theme', dark: 'Switch to dark theme' },
    cpuTitle: 'Hardware load',
    cpuLead: (n: number) => `CPU time of the page’s renderer process at ${n} elements, in cores: 1.00 means one core busy for the whole steady-state window. Measured in a separate batch with sampling once a second, median of ten runs.`,
    cpuLayout: 'Layout took no main-thread time for any technique: every one of them animates only transform and opacity.',
    cpuAria: (scene: string, n: number) => `Renderer CPU by technique on the ${scene} scene at ${n} elements`,
    cores: (v: string) => `${v} cores`,
    cpuTableLead: 'Every complexity. Main thread is the share of the window the page’s main thread was busy.',
    cpuColumns: ['Technique', 'Renderer CPU', 'Main thread', 'GPU'],
    powerTitle: 'On battery and in low power mode',
    powerLead: (n: number) => `Grid, ${n} elements. The same block on mains, on battery, and on battery with macOS Low Power Mode on, which slows the processor down.`,
    powerBattery: 'On battery every technique was equivalent to mains, on the display and on the main thread.',
    powerBatteryMixed: 'On battery most techniques were equivalent to mains; the table lists the comparison.',
    powerLowLead: 'Frames that reached the display, on battery (ring) and in low power mode (dot). Techniques the compositor runs keep the display at full rate; techniques computed on the main thread lose frames with it.',
    powerAria: 'Display share on battery and in low power mode by technique',
    onBattery: 'On battery',
    lowPower: 'Low power mode',
    powerColumns: ['Technique', 'Mains', 'Battery', 'Low power', 'Dropped frames', 'Main thread, low power', 'Low power against battery'],
    powerLeadSaver: (n: number) => `Grid, ${n} elements. The same block on mains and on battery, both in the Best performance power mode, and on battery with Windows Energy Saver on.`,
    powerBatteryLoss: (lo: string, hi: string) => `On battery every technique lost ${lo} to ${hi} of the display share against mains; the order of the techniques stayed the same.`,
    powerMainsLead: 'Frames that reached the display, on mains (ring) and on battery (dot).',
    saverTableLead: 'Display share; dropped frames and main thread on battery.',
    saverNote: (valid: number, of: number) => `With Energy Saver on, the idle frame rate before the animation fell to 1 to 6 Hz in most runs; the probe sizes its buffer from it, the buffer overflowed and those runs were discarded. Only ${valid} of ${of} runs are valid, so the Energy Saver column is an indication only (deviation D22).`,
    onMains: 'On mains',
    saver: 'Energy Saver',
    powerColumnsSaver: ['Technique', 'Mains', 'Battery', 'Dropped', 'Main thread', 'Battery against mains', 'Energy Saver (runs)'],
    shiftDiffers: (s: string) => `${s}, differs`,
    shiftEquivalent: (s: string) => `${s}, equivalent`,
    shiftUndecided: (s: string) => `${s}, undecided`,
    and: ' and ',
    deviceNav: 'Device',
    story: {
      mac: 'The measuring computer. At 2000 elements five techniques stay on the display ceiling and CSS transitions fall slightly behind; their main thread keeps up with far fewer frames.',
      asus: 'An older laptop with a 57.3 Hz display. Up to 500 elements every technique stays on the ceiling; at 2000 every technique falls, and the two the compositor runs, Web Animations API and CSS keyframes, keep about half more frames than the rest.',
    } satisfies Record<DeviceId, string>,
    traceNote: 'The trace overhead check did not fit its margin on this device, because overloaded runs scatter widely; the medians with and without the trace agreed. Techniques are therefore compared only with each other here (deviation D20).',
    gpuSystem: ' GPU is the share of time the graphics processor was busy, for the whole system.',
    gpuProcess: ' GPU is the share of time the browser’s GPU process kept the graphics processor busy.',
    powerPending: 'The battery and Energy Saver blocks of this device are still being measured.',
    cpuSaturated: (lo: string, hi: string) => `At 2000 elements the processor is saturated for every technique (${lo} to ${hi} cores), so the chart shows 500; the difference stays on the main thread, busy 99 % of the time with the script-driven techniques and about 70 % with the rest (table).`,
  },
  cs: {
    title: 'animbench-lab výsledky',
    crumb: 'Výsledky',
    pilotStrong: 'Pilotní data. ',
    pilot: 'Ověřovací běh k odladění metody, ne výsledky práce. Nemá vzorkování CPU a při každé složitosti používá okno 10 s. Snímky se počítají v hlavním vlákně: kde animaci obstarává kompozitor, může displej dostávat všechny snímky (odchylka D10 v plánu měření).',
    validRuns: (n: number) => `${n} platných běhů`,
    ratioTitle: 'Snímky, které dorazily na displej',
    ratioLead: 'Podíl obnovovací frekvence displeje, ve kterém se obraz pohnul, podle záznamu kompozitoru. Medián deseti běhů v okně ustáleného stavu; 1,00 znamená nový obraz při každém obnovení.',
    probeTitle: 'Snímky hlavního vlákna',
    probeLead: 'Týž podíl počítaný v hlavním vlákně stránky. Kde animaci obstarává kompozitor, může displej zůstat plynulý, i když hlavní vlákno nestíhá.',
    ratioAria: (scene: string) => `Podíl frekvence podle složitosti ve scéně ${scene}`,
    others: 'Ostatní techniky',
    elements: (n: number) => `${n} prvků`,
    bucketTitle: (n: number) => `Jak dlouho trvaly snímky při ${n} prvcích`,
    bucketLead: 'Podíl snímků hlavního vlákna trvajících jeden, dva a více snímkových rozpočtů. Hromada u 2 znamená, že hlavní vlákno stíhá jen každý druhý snímek.',
    bucketAria: (technique: string, scene: string) => `Podíl snímků podle délky v rozpočtech, ${technique} ve scéně ${scene}`,
    bucketHit: (bucket: string, share: string) => `${bucket} snímkové rozpočty: ${share}`,
    bucketTip: (bucket: string) => `${bucket} × snímkový rozpočet`,
    ofFrames: (technique: string) => `snímků, ${technique}`,
    tableTitle: 'Všechny hodnoty',
    tableLead: 'Párové Mannovy–Whitneyho testy s Holmovou korekcí proti ostatním technikám téže scény a složitosti, na podílu snímků na displeji.',
    margin: (m: string) => ` Shodná znamená, že 90% interval rozdílu leží v mezích ±${m}.`,
    columns: ['Technika', 'Displej', 'Rozpětí', 'Zahozené snímky', 'Hlavní vlákno', 'Proti ostatním'],
    differs: (n: number, of: number) => `liší se od ${n} z ${of}`,
    equivalent: (n: number, of: number) => `shodná s ${n} z ${of}`,
    undecided: 'nerozhodnuto',
    footer: 'Spočteno ze surových časových značek snímků skriptem analysis/analyze.py. Metoda a její zdůvodnění jsou v docs/measurement-protocol.md a docs/final-measurement-plan.md.',
    techniques: 'Co je která technika: Techniky',
    theme: { light: 'Přepnout na světlý motiv', dark: 'Přepnout na tmavý motiv' },
    cpuTitle: 'Vytížení hardwaru',
    cpuLead: (n: number) => `Čas procesoru, který při ${n} prvcích spotřeboval vykreslovací proces stránky, v jádrech: 1,00 znamená jedno jádro vytížené po celé okno ustáleného stavu. Měřeno v samostatné dávce se vzorkováním jednou za sekundu, medián deseti běhů.`,
    cpuLayout: 'Výpočet rozvržení (layout) nezabral u žádné techniky žádný čas hlavního vlákna: všechny animují jen transform a opacity.',
    cpuAria: (scene: string, n: number) => `CPU vykreslovacího procesu podle techniky ve scéně ${scene} při ${n} prvcích`,
    cores: (v: string) => `${v} jádra`,
    cpuTableLead: 'Všechny složitosti. Hlavní vlákno je podíl okna, kdy bylo hlavní vlákno stránky zaneprázdněné.',
    cpuColumns: ['Technika', 'CPU vykreslování', 'Hlavní vlákno', 'GPU'],
    powerTitle: 'Na baterii a v úsporném režimu',
    powerLead: (n: number) => `Grid, ${n} prvků. Tentýž blok při napájení ze sítě, z baterie a z baterie se zapnutým Režimem nízké spotřeby v macOS, který zpomaluje procesor.`,
    powerBattery: 'Na baterii byly všechny techniky rovnocenné s napájením ze sítě, na displeji i v hlavním vlákně.',
    powerBatteryMixed: 'Na baterii byla většina technik rovnocenná s napájením ze sítě; srovnání uvádí tabulka.',
    powerLowLead: 'Snímky, které dorazily na displej, na baterii (kroužek) a v úsporném režimu (tečka). Techniky, které obstarává kompozitor, drží displej na plné frekvenci; techniky počítané v hlavním vlákně spolu s ním snímky ztrácejí.',
    powerAria: 'Podíl snímků na displeji na baterii a v úsporném režimu podle techniky',
    onBattery: 'Na baterii',
    lowPower: 'Úsporný režim',
    powerColumns: ['Technika', 'Síť', 'Baterie', 'Úsporný režim', 'Zahozené snímky', 'Hlavní vlákno, úsporný', 'Úsporný proti baterii'],
    powerLeadSaver: (n: number) => `Grid, ${n} prvků. Tentýž blok při napájení ze sítě a z baterie, v obou případech v režimu napájení Nejlepší výkon, a z baterie se zapnutým Spořičem energie ve Windows.`,
    powerBatteryLoss: (lo: string, hi: string) => `Na baterii ztratila každá technika proti napájení ze sítě ${lo} až ${hi} podílu snímků na displeji; pořadí technik zůstalo stejné.`,
    powerMainsLead: 'Snímky, které dorazily na displej, při napájení ze sítě (kroužek) a z baterie (tečka).',
    saverTableLead: 'Podíl snímků na displeji; zahozené snímky a hlavní vlákno na baterii.',
    saverNote: (valid: number, of: number) => `Se zapnutým Spořičem energie klesla klidová frekvence před animací u většiny běhů na 1 až 6 Hz; sonda podle ní nastavuje velikost paměti na časy snímků, paměť přetekla a běhy se zahodily. Platné jsou jen ${valid} z ${of} běhů, sloupec se Spořičem energie je proto jen orientační (odchylka D22).`,
    onMains: 'Ze sítě',
    saver: 'Spořič energie',
    powerColumnsSaver: ['Technika', 'Síť', 'Baterie', 'Zahozené', 'Hlavní vlákno', 'Baterie proti síti', 'Spořič (běhy)'],
    shiftDiffers: (s: string) => `${s}, liší se`,
    shiftEquivalent: (s: string) => `${s}, shodná`,
    shiftUndecided: (s: string) => `${s}, nerozhodnuto`,
    and: ' a ',
    deviceNav: 'Zařízení',
    story: {
      mac: 'Měřicí počítač. Při 2000 prvcích zůstává pět technik na stropu displeje a CSS přechody mírně zaostávají; jejich hlavní vlákno stíhá výrazně méně snímků.',
      asus: 'Starší notebook s displejem 57,3 Hz. Do 500 prvků jsou všechny techniky na stropu; při 2000 prvcích propadnou všechny a dvě techniky obstarávané kompozitorem, Web Animations API a CSS klíčové snímky, dodají asi o polovinu více snímků než ostatní.',
    } satisfies Record<DeviceId, string>,
    traceNote: 'Kontrola režie záznamu se na tomto zařízení nevešla do meze, protože přetížené běhy se hodně rozptylují; mediány se záznamem a bez něj se shodovaly. Techniky se proto porovnávají jen mezi sebou (odchylka D20).',
    gpuSystem: ' GPU je podíl času, kdy pracovala grafická karta, za celý systém.',
    gpuProcess: ' GPU je podíl času, kdy grafickou kartu vytěžoval proces grafické karty prohlížeče.',
    powerPending: 'Bloky na baterii a se Spořičem energie se na tomto zařízení ještě měří.',
    cpuSaturated: (lo: string, hi: string) => `Při 2000 prvcích je procesor vytížený na hranici u všech technik (${lo} až ${hi} jádra), graf proto ukazuje 500 prvků; rozdíl zůstává v hlavním vlákně, zaneprázdněném z 99 % u technik řízených skriptem a asi ze 70 % u ostatních (tabulka).`,
  },
} satisfies Record<Lang, unknown>

let t = STRINGS[readLang()]

const label = (id: string): string => techniqueName(id, LABELS[id] ?? id)
/** Scene ids are lowercase identifiers; technique names keep their own case. */
const sceneName = (id: string): string => id.charAt(0).toUpperCase() + id.slice(1)
const SCENE_ORDER = ['grid', 'composite', 'parallax']
const percent = (v: number, digits = 0): string => `${decimal(v * 100, digits)} %`
const ratio = (v: number): string => decimal(v, 3)

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text !== undefined) node.textContent = text
  return node
}

function svg<K extends keyof SVGElementTagNameMap>(
  tag: K,
  attrs: Record<string, string | number> = {},
): SVGElementTagNameMap[K] {
  const node = document.createElementNS(SVG, tag)
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value))
  return node
}

function combos(scene: string, complexity?: number): Combination[] {
  return data.combinations.filter(
    (c) => c.scene === scene && (complexity === undefined || c.complexity === complexity),
  )
}

// Tooltip ------------------------------------------------------------------

const tooltip = el('div', 'viz-tooltip')
tooltip.setAttribute('role', 'status')
tooltip.hidden = true

/** Rows are [value, label, emphasised]; the value leads, as the reader wants it. */
function showTooltip(anchor: Element, title: string, rows: [string, string, boolean][]): void {
  tooltip.replaceChildren(el('div', 'viz-tooltip__title', title))
  for (const [value, name, emphasised] of rows) {
    const row = el('div', 'viz-tooltip__row')
    const key = el('span', emphasised ? 'viz-key viz-key--focus' : 'viz-key viz-key--muted')
    row.append(key, el('strong', undefined, value), el('span', 'muted', name))
    tooltip.append(row)
  }
  tooltip.hidden = false
  const box = anchor.getBoundingClientRect()
  const tip = tooltip.getBoundingClientRect()
  const left = Math.min(window.innerWidth - tip.width - 8, Math.max(8, box.left + box.width / 2 - tip.width / 2))
  tooltip.style.left = `${left + window.scrollX}px`
  tooltip.style.top = `${box.top + window.scrollY - tip.height - 8}px`
}

function hideTooltip(): void {
  tooltip.hidden = true
}

// Chart 1: refresh ratio by complexity ---------------------------------------

const RATIO_W = 320
const RATIO_H = 210
const PAD = { top: 16, right: 74, bottom: 30, left: 38 }

function ratioChart(scene: string, metric: Metric): HTMLElement {
  const figure = el('figure', 'viz')
  const caption = el('figcaption', 'viz__title')
  caption.append(el('span', undefined, sceneName(scene)))
  figure.append(caption)

  const rows = combos(scene)
  const complexities = [...new Set(rows.map((c) => c.complexity))].sort((a, b) => a - b)
  const techniques = [...new Set(rows.map((c) => c.technique))]
  // The focus series are drawn last so they sit on top of the gray ones.
  techniques.sort((a, b) => Number(isFocus(a)) - Number(isFocus(b)))

  const plotW = RATIO_W - PAD.left - PAD.right
  const plotH = RATIO_H - PAD.top - PAD.bottom
  // Ordinal positions: the three levels are a design choice, not a continuum.
  const x = (i: number): number => PAD.left + (complexities.length === 1 ? plotW / 2 : (i / (complexities.length - 1)) * plotW)
  const y = (v: number): number => PAD.top + (1 - v) * plotH

  const root = svg('svg', { viewBox: `0 0 ${RATIO_W} ${RATIO_H}`, class: 'viz__svg', role: 'img' })
  root.setAttribute('aria-label', t.ratioAria(scene))

  for (const tick of [0, 0.25, 0.5, 0.75, 1]) {
    root.append(svg('line', { x1: PAD.left, x2: PAD.left + plotW, y1: y(tick), y2: y(tick), class: tick === 0 ? 'viz-axis' : 'viz-grid' }))
    const text = svg('text', { x: PAD.left - 6, y: y(tick), class: 'viz-tick', 'text-anchor': 'end', 'dominant-baseline': 'middle' })
    text.textContent = decimal(tick, 2)
    root.append(text)
  }
  complexities.forEach((c, i) => {
    const text = svg('text', { x: x(i), y: RATIO_H - 10, class: 'viz-tick', 'text-anchor': 'middle' })
    text.textContent = String(c)
    root.append(text)
  })

  for (const technique of techniques) {
    const focus = isFocus(technique)
    const points = complexities.map((c, i) => {
      const combo = rows.find((r) => r.technique === technique && r.complexity === c)
      return combo ? ([x(i), y(combo[metric])] as [number, number]) : null
    }).filter((p): p is [number, number] => p !== null)
    root.append(svg('polyline', {
      points: points.map((p) => p.join(',')).join(' '),
      class: focus ? 'viz-line viz-line--focus' : 'viz-line viz-line--muted',
    }))
    for (const [px, py] of points) {
      root.append(svg('circle', { cx: px, cy: py, r: 4, class: focus ? 'viz-dot viz-dot--focus' : 'viz-dot viz-dot--muted' }))
    }
  }

  // Direct labels at the right edge: the focus group and the rest, each at its
  // mean and as a range when its values spread.
  const last = complexities.at(-1)
  const atLast = rows.filter((r) => r.complexity === last)
  const groups = [atLast.filter((r) => isFocus(r.technique)), atLast.filter((r) => !isFocus(r.technique))]
  const endX = x(complexities.length - 1) + 9
  const placed = groups.map((group) => {
    if (!group.length) return null
    const values = group.map((r) => r[metric])
    const low = Math.min(...values)
    const high = Math.max(...values)
    const mean = values.reduce((a, b) => a + b, 0) / values.length
    return { y: y(mean), text: high - low < 0.005 ? ratio(low) : `${ratio(low)}–${ratio(high)}` }
  })
  const [focusLabel, restLabel] = placed
  // When both labels would sit on one line, the upper one moves up and the lower one down.
  if (focusLabel && restLabel && Math.abs(focusLabel.y - restLabel.y) < 12) {
    const mid = (focusLabel.y + restLabel.y) / 2
    const focusUp = focusLabel.y <= restLabel.y
    focusLabel.y = mid + (focusUp ? -7 : 7)
    restLabel.y = mid + (focusUp ? 7 : -7)
  }
  placed.forEach((p, i) => {
    if (!p) return
    const text = svg('text', { x: endX, y: p.y, class: i === 0 ? 'viz-label' : 'viz-label viz-label--muted', 'dominant-baseline': 'middle' })
    text.textContent = p.text
    root.append(text)
  })

  // Crosshair and one hit band per complexity, keyboard reachable.
  const crosshair = svg('line', { y1: PAD.top, y2: PAD.top + plotH, class: 'viz-crosshair', visibility: 'hidden' })
  root.append(crosshair)
  complexities.forEach((c, i) => {
    const half = complexities.length > 1 ? plotW / (complexities.length - 1) / 2 : plotW / 2
    const band = svg('rect', {
      x: x(i) - half, y: PAD.top, width: half * 2, height: plotH,
      class: 'viz-hit', tabindex: 0,
    })
    band.setAttribute('aria-label', t.elements(c))
    const show = (): void => {
      crosshair.setAttribute('x1', String(x(i)))
      crosshair.setAttribute('x2', String(x(i)))
      crosshair.setAttribute('visibility', 'visible')
      const list = rows.filter((r) => r.complexity === c).sort((a, b) => a[metric] - b[metric])
      showTooltip(band, `${sceneName(scene)}, ${t.elements(c)}`,
        list.map((r) => [ratio(r[metric]), label(r.technique), isFocus(r.technique)]))
    }
    const hide = (): void => {
      crosshair.setAttribute('visibility', 'hidden')
      hideTooltip()
    }
    band.addEventListener('pointerenter', show)
    band.addEventListener('pointerleave', hide)
    band.addEventListener('focus', show)
    band.addEventListener('blur', hide)
    root.append(band)
  })

  figure.append(root)
  return figure
}

// Chart 2: frame length distribution ------------------------------------------

const BUCKET_W = 160
const BUCKET_H = 150
const BPAD = { top: 18, right: 8, bottom: 30, left: 34 }

function bucketChart(scene: string, technique: string, complexity: number): HTMLElement {
  const figure = el('figure', 'viz viz--small')
  const caption = el('figcaption', 'viz__title')
  caption.append(el('span', undefined, label(technique)), el('span', undefined, sceneName(scene)))
  figure.append(caption)
  const combo = combos(scene, complexity).find((c) => c.technique === technique)
  if (!combo) return figure

  const focus = isFocus(technique)
  const plotW = BUCKET_W - BPAD.left - BPAD.right
  const plotH = BUCKET_H - BPAD.top - BPAD.bottom
  const slot = plotW / BUCKET_LABELS.length
  const barW = Math.min(18, slot - 6)
  const y = (v: number): number => BPAD.top + (1 - v) * plotH

  const root = svg('svg', { viewBox: `0 0 ${BUCKET_W} ${BUCKET_H}`, class: 'viz__svg', role: 'img' })
  root.setAttribute('aria-label', t.bucketAria(label(technique), scene))

  for (const tick of [0, 0.5, 1]) {
    root.append(svg('line', { x1: BPAD.left, x2: BPAD.left + plotW, y1: y(tick), y2: y(tick), class: tick === 0 ? 'viz-axis' : 'viz-grid' }))
    const text = svg('text', { x: BPAD.left - 5, y: y(tick), class: 'viz-tick', 'text-anchor': 'end', 'dominant-baseline': 'middle' })
    text.textContent = percent(tick)
    root.append(text)
  }

  combo.buckets.forEach((share, i) => {
    const cx = BPAD.left + slot * i + slot / 2
    const h = share * plotH
    const label_ = svg('text', { x: cx, y: BUCKET_H - 10, class: 'viz-tick', 'text-anchor': 'middle' })
    label_.textContent = BUCKET_LABELS[i] ?? ''
    root.append(label_)
    if (h > 0.5) {
      // Rounded data end, square at the baseline.
      const r = Math.min(4, h, barW / 2)
      const left = cx - barW / 2
      const top = y(share)
      const base = y(0)
      root.append(svg('path', {
        d: `M${left},${base} V${top + r} Q${left},${top} ${left + r},${top} H${left + barW - r} Q${left + barW},${top} ${left + barW},${top + r} V${base} Z`,
        class: focus ? 'viz-bar viz-bar--focus' : 'viz-bar viz-bar--muted',
      }))
    }
    // Value on the cap only where it matters: the buckets that hold frames.
    if (share >= 0.05) {
      const t = svg('text', { x: cx, y: y(share) - 4, class: 'viz-label viz-label--small', 'text-anchor': 'middle' })
      t.textContent = percent(share)
      root.append(t)
    }
    const hit = svg('rect', { x: cx - slot / 2, y: BPAD.top, width: slot, height: plotH, class: 'viz-hit', tabindex: 0 })
    hit.setAttribute('aria-label', t.bucketHit(BUCKET_LABELS[i] ?? '', percent(share, 1)))
    const show = (): void => showTooltip(hit, t.bucketTip(BUCKET_LABELS[i] ?? ''),
      [[percent(share, 1), t.ofFrames(label(technique)), focus]])
    hit.addEventListener('pointerenter', show)
    hit.addEventListener('pointerleave', hideTooltip)
    hit.addEventListener('focus', show)
    hit.addEventListener('blur', hideTooltip)
    root.append(hit)
  })

  figure.append(root)
  return figure
}

// Table ------------------------------------------------------------------------

function verdict(c: Combination): string {
  if (c.movedCompared === 0) return '–'
  const parts = []
  if (c.movedDiffersFrom) parts.push(t.differs(c.movedDiffersFrom, c.movedCompared))
  if (c.movedEquivalentTo) parts.push(t.equivalent(c.movedEquivalentTo, c.movedCompared))
  return parts.length ? parts.join(', ') : t.undecided
}

function resultsTable(): HTMLElement {
  const wrap = el('div', 'table-wrap')
  const table = el('table', 'results-table')
  const head = el('tr')
  // Numeric columns are right-aligned; the first and last hold text.
  t.columns.forEach((h, i) => {
    head.append(el('th', i > 0 && i < t.columns.length - 1 ? 'num' : undefined, h))
  })
  table.append(el('thead'))
  table.tHead?.append(head)
  const body = el('tbody')

  const scenes = [...new Set(data.combinations.map((c) => c.scene))]
    .sort((a, b) => SCENE_ORDER.indexOf(a) - SCENE_ORDER.indexOf(b))
  for (const scene of scenes) {
    const complexities = [...new Set(combos(scene).map((c) => c.complexity))].sort((a, b) => a - b)
    for (const complexity of complexities) {
      const group = el('tr', 'results-table__group')
      const cell = el('th', undefined, `${sceneName(scene)} · ${t.elements(complexity)}`)
      cell.colSpan = 6
      cell.scope = 'colgroup'
      group.append(cell)
      body.append(group)

      const sorted = combos(scene, complexity)
        .sort((a, b) => a.movedRefreshRatio - b.movedRefreshRatio || a.refreshRatio - b.refreshRatio)
      for (const c of sorted) {
        const row = el('tr', isFocus(c.technique) ? 'is-focus' : undefined)
        row.append(
          el('td', undefined, label(c.technique)),
          el('td', 'num', ratio(c.movedRefreshRatio)),
          el('td', 'num muted', `${ratio(c.movedRefreshRatioMin)}–${ratio(c.movedRefreshRatioMax)}`),
          el('td', 'num', decimal(c.droppedFrames, 0)),
          el('td', 'num', ratio(c.refreshRatio)),
          el('td', 'muted', verdict(c)),
        )
        body.append(row)
      }
    }
  }
  table.append(body)
  wrap.append(table)
  return wrap
}

// Chart 3: renderer CPU at the top complexity ----------------------------------

const CPU_W = 320
const CPU_ROW = 22
const CPAD = { top: 6, right: 44, bottom: 22, left: 128 }

function cpuChart(scene: string, complexity: number): HTMLElement {
  const figure = el('figure', 'viz')
  const caption = el('figcaption', 'viz__title')
  caption.append(el('span', undefined, sceneName(scene)))
  figure.append(caption)

  const rows = extra.cpu
    .filter((r) => r.scene === scene && r.complexity === complexity)
    .sort((a, b) => b.rendererCpu - a.rendererCpu)
  // One shared scale for both scenes, rounded up to the next half core.
  const top = Math.ceil(Math.max(...extra.cpu.filter((r) => r.complexity === complexity).map((r) => r.rendererCpu)) * 2) / 2
  const height = CPAD.top + rows.length * CPU_ROW + CPAD.bottom
  const plotW = CPU_W - CPAD.left - CPAD.right
  const x = (v: number): number => CPAD.left + (v / top) * plotW
  const barH = 12

  const root = svg('svg', { viewBox: `0 0 ${CPU_W} ${height}`, class: 'viz__svg', role: 'img' })
  root.setAttribute('aria-label', t.cpuAria(scene, complexity))

  const plotBottom = CPAD.top + rows.length * CPU_ROW
  for (let tick = 0; tick <= top + 1e-9; tick += 0.5) {
    root.append(svg('line', { x1: x(tick), x2: x(tick), y1: CPAD.top, y2: plotBottom, class: tick === 0 ? 'viz-axis' : 'viz-grid' }))
    const text = svg('text', { x: x(tick), y: height - 8, class: 'viz-tick', 'text-anchor': 'middle' })
    text.textContent = decimal(tick, 1)
    root.append(text)
  }

  rows.forEach((r, i) => {
    const focus = isFocus(r.technique)
    const cy = CPAD.top + i * CPU_ROW + CPU_ROW / 2
    const name = svg('text', { x: CPAD.left - 8, y: cy, class: focus ? 'viz-label' : 'viz-tick viz-tick--name', 'text-anchor': 'end', 'dominant-baseline': 'middle' })
    name.textContent = label(r.technique)
    root.append(name)
    // Square at the baseline, rounded at the data end.
    const end = x(r.rendererCpu)
    const left = x(0)
    const rad = Math.min(4, (end - left) / 2, barH / 2)
    const y0 = cy - barH / 2
    root.append(svg('path', {
      d: `M${left},${y0} H${end - rad} Q${end},${y0} ${end},${y0 + rad} V${y0 + barH - rad} Q${end},${y0 + barH} ${end - rad},${y0 + barH} H${left} Z`,
      class: focus ? 'viz-bar viz-bar--focus' : 'viz-bar viz-bar--muted',
    }))
    const value = svg('text', { x: end + 5, y: cy, class: focus ? 'viz-label' : 'viz-label viz-label--muted', 'dominant-baseline': 'middle' })
    value.textContent = decimal(r.rendererCpu, 2)
    root.append(value)

    const hit = svg('rect', { x: 0, y: cy - CPU_ROW / 2, width: CPU_W, height: CPU_ROW, class: 'viz-hit', tabindex: 0 })
    hit.setAttribute('aria-label', `${label(r.technique)}: ${t.cores(decimal(r.rendererCpu, 2))}`)
    const show = (): void => showTooltip(hit, `${label(r.technique)}, ${sceneName(scene)}`, [
      [decimal(r.rendererCpu, 2), t.cpuColumns[1] ?? '', focus],
      [percent(r.mainThreadBusy), t.cpuColumns[2] ?? '', false],
      [percent(r.gpuBusy), t.cpuColumns[3] ?? '', false],
    ])
    hit.addEventListener('pointerenter', show)
    hit.addEventListener('pointerleave', hideTooltip)
    hit.addEventListener('focus', show)
    hit.addEventListener('blur', hideTooltip)
    root.append(hit)
  })

  figure.append(root)
  return figure
}

function groupRow(text: string, span: number): HTMLTableRowElement {
  const group = el('tr', 'results-table__group')
  const cell = el('th', undefined, text)
  cell.colSpan = span
  cell.scope = 'colgroup'
  group.append(cell)
  return group
}

function headRow(columns: string[], numeric: (i: number) => boolean): HTMLTableSectionElement {
  const head = el('thead')
  const row = el('tr')
  columns.forEach((h, i) => row.append(el('th', numeric(i) ? 'num' : undefined, h)))
  head.append(row)
  return head
}

function cpuTable(): HTMLElement {
  const wrap = el('div', 'table-wrap')
  const table = el('table', 'results-table')
  table.append(headRow(t.cpuColumns, (i) => i > 0))
  const body = el('tbody')
  const scenes = [...new Set(extra.cpu.map((c) => c.scene))].sort((a, b) => SCENE_ORDER.indexOf(a) - SCENE_ORDER.indexOf(b))
  for (const scene of scenes) {
    const complexities = [...new Set(extra.cpu.filter((c) => c.scene === scene).map((c) => c.complexity))].sort((a, b) => a - b)
    for (const complexity of complexities) {
      body.append(groupRow(`${sceneName(scene)} · ${t.elements(complexity)}`, t.cpuColumns.length))
      const rows = extra.cpu.filter((c) => c.scene === scene && c.complexity === complexity)
        .sort((a, b) => b.rendererCpu - a.rendererCpu)
      for (const r of rows) {
        const row = el('tr', isFocus(r.technique) ? 'is-focus' : undefined)
        row.append(
          el('td', undefined, label(r.technique)),
          el('td', 'num', decimal(r.rendererCpu, 2)),
          el('td', 'num', percent(r.mainThreadBusy)),
          el('td', 'num', percent(r.gpuBusy)),
        )
        body.append(row)
      }
    }
  }
  table.append(body)
  wrap.append(table)
  return wrap
}

// Chart 4: battery against low power mode -------------------------------------
//
// The accent stays on the device's focus, as everywhere on its page. On the Mac
// that is CSS transitions; the compositor story needs no colour of its own
// there: the two techniques the compositor runs are the rows whose ring and dot
// coincide at 1.00, while every main-thread technique draws a visible gap.

/** Runs of the two Energy Saver halves on the Asus, 42 each, warm-up included (D22). */
const SAVER_RUNS = 84
const POWER_W = 760
const POWER_ROW = 26
const PPAD = { top: 8, right: 52, bottom: 24, left: 150 }

type PowerEnds = {
  from: (r: PowerRow) => number
  to: (r: PowerRow) => number
  dropped: (r: PowerRow) => number
  fromName: string
  toName: string
}

/** Battery (ring) to low power mode (dot) on the Mac; mains to battery where low power has no data. */
function powerEnds(): PowerEnds {
  if (device.powerChart === 'battery') {
    return {
      from: (r) => r.mains.display, to: (r) => r.battery.display, dropped: (r) => r.battery.dropped,
      fromName: t.onMains, toName: t.onBattery,
    }
  }
  return {
    from: (r) => r.battery.display, to: (r) => r.lowPower?.display ?? r.battery.display,
    dropped: (r) => r.lowPower?.dropped ?? 0, fromName: t.onBattery, toName: t.lowPower,
  }
}

function powerChart(power: PowerRow[]): HTMLElement {
  const figure = el('figure', 'viz')
  const ends = powerEnds()
  const rows = [...power].sort((a, b) => ends.to(b) - ends.to(a))
  const low = Math.min(...rows.map(ends.to))
  const high = Math.max(...rows.map(ends.from), ...rows.map(ends.to))
  // Dots, not bars, so the axis may start above zero; it still shows its own floor.
  const floor = Math.min(0.75, Math.floor((low - 0.02) * 20) / 20)
  // And it ends just past the highest value: 1.00 on the Mac, lower on a slower device.
  const ceiling = Math.min(1, Math.ceil((high + 0.02) * 20) / 20)
  const height = PPAD.top + rows.length * POWER_ROW + PPAD.bottom
  const plotW = POWER_W - PPAD.left - PPAD.right
  const x = (v: number): number => PPAD.left + ((v - floor) / (ceiling - floor)) * plotW

  const root = svg('svg', { viewBox: `0 0 ${POWER_W} ${height}`, class: 'viz__svg', role: 'img' })
  root.setAttribute('aria-label', t.powerAria)

  const plotBottom = PPAD.top + rows.length * POWER_ROW
  for (let tick = floor; tick <= ceiling + 1e-9; tick += 0.05) {
    root.append(svg('line', { x1: x(tick), x2: x(tick), y1: PPAD.top, y2: plotBottom, class: Math.abs(tick - floor) < 1e-9 ? 'viz-axis' : 'viz-grid' }))
    const text = svg('text', { x: x(tick), y: height - 8, class: 'viz-tick', 'text-anchor': 'middle' })
    text.textContent = decimal(tick, 2)
    root.append(text)
  }

  rows.forEach((r, i) => {
    const focus = isFocus(r.technique)
    const cy = PPAD.top + i * POWER_ROW + POWER_ROW / 2
    const name = svg('text', { x: PPAD.left - 10, y: cy, class: focus ? 'viz-label' : 'viz-tick viz-tick--name', 'text-anchor': 'end', 'dominant-baseline': 'middle' })
    name.textContent = label(r.technique)
    root.append(name)
    const from = x(ends.from(r))
    const to = x(ends.to(r))
    root.append(svg('line', { x1: from, x2: to, y1: cy, y2: cy, class: focus ? 'viz-line viz-line--focus' : 'viz-line viz-line--muted' }))
    root.append(svg('circle', { cx: from, cy, r: 4.5, class: focus ? 'viz-ring viz-ring--focus' : 'viz-ring viz-ring--muted' }))
    root.append(svg('circle', { cx: to, cy, r: 4, class: focus ? 'viz-dot viz-dot--focus' : 'viz-dot viz-dot--muted' }))
    // The value of the dot, on the side away from the ring.
    const value = svg('text', {
      x: to - 9, y: cy, class: focus ? 'viz-label' : 'viz-label viz-label--muted',
      'text-anchor': 'end', 'dominant-baseline': 'middle',
    })
    value.textContent = ratio(ends.to(r))
    if (to > from - 4) {
      // Ring and dot coincide: the label goes to the right of both.
      value.setAttribute('x', String(Math.max(from, to) + 9))
      value.setAttribute('text-anchor', 'start')
    }
    root.append(value)

    const hit = svg('rect', { x: 0, y: cy - POWER_ROW / 2, width: POWER_W, height: POWER_ROW, class: 'viz-hit', tabindex: 0 })
    hit.setAttribute('aria-label', `${label(r.technique)}: ${ends.fromName} ${ratio(ends.from(r))}, ${ends.toName} ${ratio(ends.to(r))}`)
    const show = (): void => showTooltip(hit, label(r.technique), [
      [ratio(ends.from(r)), ends.fromName, false],
      [ratio(ends.to(r)), ends.toName, focus],
      [decimal(ends.dropped(r), 0), t.powerColumns[4] ?? '', false],
    ])
    hit.addEventListener('pointerenter', show)
    hit.addEventListener('pointerleave', hideTooltip)
    hit.addEventListener('focus', show)
    hit.addEventListener('blur', hideTooltip)
    root.append(hit)
  })

  figure.append(root)
  return figure
}

function shiftText(v: Verdict | null): string {
  if (v === null) return '–'
  const s = `${v.shift > 0 ? '+' : v.shift < 0 ? '−' : ''}${decimal(Math.abs(v.shift), 3)}`
  if (v.different) return t.shiftDiffers(s)
  if (v.equivalent) return t.shiftEquivalent(s)
  return t.shiftUndecided(s)
}

function powerTable(power: PowerRow[]): HTMLElement {
  const wrap = el('div', 'table-wrap')
  const table = el('table', 'results-table')
  const body = el('tbody')
  if (device.powerChart === 'battery') {
    // Energy Saver last and with its run count: two valid runs at most (D22).
    const columns = t.powerColumnsSaver
    table.append(headRow(columns, (i) => i > 0 && i !== 5))
    for (const r of [...power].sort((a, b) => a.battery.display - b.battery.display)) {
      const row = el('tr', isFocus(r.technique) ? 'is-focus' : undefined)
      row.append(
        el('td', undefined, label(r.technique)),
        el('td', 'num', ratio(r.mains.display)),
        el('td', 'num', ratio(r.battery.display)),
        el('td', 'num', decimal(r.battery.dropped, 0)),
        el('td', 'num', ratio(r.battery.probe)),
        el('td', 'muted', shiftText(r.batteryVsMains.display)),
        el('td', 'num', r.lowPower ? `${ratio(r.lowPower.display)} (${r.lowPower.runs})` : '–'),
      )
      body.append(row)
    }
    table.append(body)
    wrap.append(table)
    return wrap
  }
  table.append(headRow(t.powerColumns, (i) => i > 0 && i < t.powerColumns.length - 1))
  for (const r of [...power].sort((a, b) => (a.lowPower?.display ?? 0) - (b.lowPower?.display ?? 0))) {
    const row = el('tr', isFocus(r.technique) ? 'is-focus' : undefined)
    row.append(
      el('td', undefined, label(r.technique)),
      el('td', 'num', ratio(r.mains.display)),
      el('td', 'num', ratio(r.battery.display)),
      el('td', 'num', r.lowPower ? ratio(r.lowPower.display) : '–'),
      el('td', 'num', r.lowPower ? decimal(r.lowPower.dropped, 0) : '–'),
      el('td', 'num', r.lowPower ? ratio(r.lowPower.probe) : '–'),
      el('td', 'muted', shiftText(r.lowPowerVsBattery.display)),
    )
    body.append(row)
  }
  table.append(body)
  wrap.append(table)
  return wrap
}

function powerLegend(ends: PowerEnds): HTMLElement {
  const list = el('div', 'viz-legend')
  const item = (cls: string, text: string): HTMLElement => {
    const span = el('span', 'viz-legend__item')
    span.append(el('span', `viz-key ${cls}`), document.createTextNode(text))
    return span
  }
  list.append(
    item('viz-key--ring', ends.fromName),
    item('viz-key--dot', ends.toName),
    item('viz-key--focus', focusName()),
    item('viz-key--muted', t.others),
  )
  return list
}

// Page -------------------------------------------------------------------------

function focusName(): string {
  return device.focus.map(label).join(t.and)
}

/** Links that swap the device in place, like the theme and language toggles. */
function deviceSwitch(): HTMLElement {
  const nav = el('nav', 'device-switch')
  nav.setAttribute('aria-label', t.deviceNav)
  for (const id of DEVICE_ORDER) {
    const link = el('a', 'device-switch__item', DEVICES[id].name)
    link.href = hrefWith('device', id === 'mac' ? null : id)
    if (id === deviceId) link.setAttribute('aria-current', 'page')
    link.addEventListener('click', (event) => {
      event.preventDefault()
      window.history.replaceState(null, '', hrefWith('device', id === 'mac' ? null : id))
      rerender()
      // Keyboard activation (detail 0) keeps focus on the switch; a click does not need it.
      if (event.detail === 0) document.querySelector<HTMLElement>('.device-switch__item[aria-current]')?.focus()
    })
    nav.append(link)
  }
  return nav
}

function legend(): HTMLElement {
  const list = el('div', 'viz-legend')
  const item = (cls: string, text: string): HTMLElement => {
    const span = el('span', 'viz-legend__item')
    span.append(el('span', `viz-key ${cls}`), document.createTextNode(text))
    return span
  }
  list.append(item('viz-key--focus', focusName()), item('viz-key--muted', t.others))
  return list
}

function render(): void {
  const app = document.querySelector<HTMLDivElement>('#app')
  if (!app) return
  t = STRINGS[readLang()]
  deviceId = readDevice()
  device = DEVICES[deviceId]
  data = device.summary
  extra = device.page
  document.title = t.title
  const base = import.meta.env.BASE_URL
  // Built off-document and swapped in at once, so a re-render never flashes empty.
  const page = document.createDocumentFragment()

  const header = el('header', 'masthead')
  const row = el('div', 'masthead__row')
  const title = el('h1')
  const home = el('a', 'crumb', 'animbench-lab')
  home.href = carry(base)
  title.append(home, document.createTextNode(` / ${t.crumb}`))
  const toggles = el('div', 'masthead__toggles')
  toggles.append(langToggle(rerender), themeToggle(rerender, t.theme, readTheme()))
  row.append(title, toggles)
  header.append(row, deviceSwitch())

  if (data.dataset !== 'final') {
    const notice = el('p', 'notice')
    notice.append(
      el('strong', undefined, t.pilotStrong),
      document.createTextNode(t.pilot),
    )
    header.append(notice)
  }

  const facts = el('p', 'lead')
  const day = data.firstDay === data.lastDay ? data.firstDay : `${data.firstDay} – ${data.lastDay}`
  facts.textContent = `${t.validRuns(data.validRuns)} · ${data.devices.join(', ')} · ${data.displays.join(', ')} · ${data.browsers.join(', ')} · ${day}`
  header.append(el('p', 'lead device-story', t.story[deviceId]), facts)
  if (deviceId === 'asus') header.append(el('p', 'notice', t.traceNote))
  page.append(header)

  const s1 = el('section', 'block')
  s1.append(
    el('h2', undefined, t.ratioTitle),
    el('p', 'muted block__lead', t.ratioLead),
    legend(),
  )
  const pair = el('div', 'viz-row')
  for (const scene of SCENES) pair.append(ratioChart(scene, 'movedRefreshRatio'))
  s1.append(pair)
  page.append(s1)

  const sProbe = el('section', 'block')
  sProbe.append(
    el('h2', undefined, t.probeTitle),
    el('p', 'muted block__lead', t.probeLead),
  )
  const probePair = el('div', 'viz-row')
  for (const scene of SCENES) probePair.append(ratioChart(scene, 'refreshRatio'))
  sProbe.append(probePair)
  page.append(sProbe)

  const top = Math.max(...data.combinations.map((c) => c.complexity))
  const s2 = el('section', 'block')
  s2.append(
    el('h2', undefined, t.bucketTitle(top)),
    el('p', 'muted block__lead', t.bucketLead),
  )
  const grid = el('div', 'viz-row viz-row--four')
  for (const scene of SCENES) {
    grid.append(bucketChart(scene, device.focus[0] ?? REFERENCE, top), bucketChart(scene, REFERENCE, top))
  }
  s2.append(grid)
  page.append(s2)

  if (extra.cpu.length) {
    const cpuMax = Math.max(...extra.cpu.map((c) => c.complexity))
    const cpuTop = device.cpuChartAt ?? cpuMax
    const s4 = el('section', 'block')
    s4.append(el('h2', undefined, t.cpuTitle), el('p', 'muted block__lead', t.cpuLead(cpuTop)))
    if (cpuTop !== cpuMax) {
      const atMax = extra.cpu.filter((c) => c.complexity === cpuMax).map((c) => c.rendererCpu)
      s4.append(el('p', 'muted block__lead', t.cpuSaturated(decimal(Math.min(...atMax), 2), decimal(Math.max(...atMax), 2))))
    }
    s4.append(legend())
    const cpuPair = el('div', 'viz-row')
    for (const scene of SCENES) cpuPair.append(cpuChart(scene, cpuTop))
    s4.append(cpuPair)
    if (extra.cpu.every((c) => c.mainThreadLayout === 0)) s4.append(el('p', 'muted block__lead', t.cpuLayout))
    s4.append(el('p', 'muted block__lead', t.cpuTableLead + (device.gpuSystemWide ? t.gpuSystem : t.gpuProcess)), cpuTable())
    page.append(s4)
  }

  const power = extra.power ?? []
  if (power.length) {
    const s5 = el('section', 'block')
    const allEquivalent = power.every((r) => r.batteryVsMains.display.equivalent && r.batteryVsMains.probe.equivalent)
    s5.append(el('h2', undefined, t.powerTitle))
    if (device.powerChart === 'battery') {
      const losses = power.map((r) => -r.batteryVsMains.display.shift)
      const saverRuns = power.reduce((sum, r) => sum + (r.lowPower?.runs ?? 0), 0)
      s5.append(
        el('p', 'muted block__lead', `${t.powerLeadSaver(top)} ${t.powerBatteryLoss(decimal(Math.min(...losses), 3), decimal(Math.max(...losses), 3))}`),
        el('p', 'muted block__lead', t.powerMainsLead),
      )
      s5.append(powerLegend(powerEnds()), powerChart(power), el('p', 'muted block__lead', `${t.saverNote(saverRuns, SAVER_RUNS)} ${t.saverTableLead}`), powerTable(power))
    } else {
      s5.append(
        el('p', 'muted block__lead', `${t.powerLead(top)} ${allEquivalent ? t.powerBattery : t.powerBatteryMixed}`),
        el('p', 'muted block__lead', t.powerLowLead),
        powerLegend(powerEnds()),
        powerChart(power),
        powerTable(power),
      )
    }
    page.append(s5)
  } else {
    const s5 = el('section', 'block')
    s5.append(el('h2', undefined, t.powerTitle), el('p', 'muted block__lead', t.powerPending))
    page.append(s5)
  }

  const s3 = el('section', 'block')
  const margin = data.equivalenceMargin === null ? '' : t.margin(decimal(data.equivalenceMargin, 2))
  s3.append(
    el('h2', undefined, t.tableTitle),
    el('p', 'muted block__lead', t.tableLead + margin),
    resultsTable(),
  )
  page.append(s3)

  const footer = el('footer', 'footnote')
  const techniquesLink = el('a', undefined, t.techniques)
  techniquesLink.href = carry(base + 'techniques.html')
  const techniquesLine = el('p')
  techniquesLine.append(techniquesLink)
  footer.append(el('p', undefined, t.footer), techniquesLine)
  page.append(footer)
  app.replaceChildren(page)
  hideTooltip()
  document.body.append(tooltip)
}

/** Toggles rewrite the URL and call this, so every link is rebuilt from it. */
function rerender(): void {
  const focused = toggleClass(document.activeElement)
  render()
  // Keeps keyboard focus on the toggle that was just used.
  if (focused) document.querySelector<HTMLElement>(`.${focused}`)?.focus()
}

applyTheme(readTheme())
applyLang(readLang())
render()

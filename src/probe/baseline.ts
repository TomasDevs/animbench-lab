import type { Baseline } from '../types/probe.ts'

/** Refresh rates displays actually run at. Used to snap the measured value. */
const KNOWN_RATES = [24, 30, 48, 50, 60, 75, 90, 100, 120, 144, 165, 240]

/**
 * How far a measured rate may lie from a known one and still snap to it.
 * Timestamps are coarsened to 0.1 ms, which moves a 240 Hz median by up to
 * 1.6 %; real panels off the list sit further away (one laptop runs at
 * 57.31 Hz, 4.5 % below 60) and must keep their own rate (D18).
 */
const SNAP_TOLERANCE = 0.02

function median(values: number[]): number {
  if (values.length === 0) return 0
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  if (sorted.length % 2 === 1) return sorted[mid] ?? 0
  return ((sorted[mid - 1] ?? 0) + (sorted[mid] ?? 0)) / 2
}

/**
 * Snaps a measured rate to the nearest plausible display rate.
 *
 * The idle loop rarely lands exactly on 60.000 Hz, and reporting 59.94 as the
 * device budget would make the achieved/achievable ratio slightly wrong for
 * every run. Anything further than SNAP_TOLERANCE from a known rate is kept as
 * measured, so an unusual display is not silently misreported.
 */
function snapRefreshRate(measured: number): number | null {
  let best = measured
  let bestDistance = Infinity
  for (const rate of KNOWN_RATES) {
    const distance = Math.abs(rate - measured)
    if (distance < bestDistance) {
      bestDistance = distance
      best = rate
    }
  }
  return bestDistance / measured <= SNAP_TOLERANCE ? best : null
}

/**
 * Rate from the mean of the regular intervals. The median of coarsened
 * timestamps lands on 17.4 or 17.5 ms for a 17.45 ms panel; the mean of the
 * intervals near the median recovers the rate to a few hundredths of a hertz.
 */
function preciseRate(deltas: number[], medianDelta: number): number {
  const regular = deltas.filter((d) => Math.abs(d - medianDelta) <= medianDelta * 0.1)
  const mean = regular.reduce((sum, d) => sum + d, 0) / (regular.length || 1)
  return mean > 0 ? 1000 / mean : 1000 / medianDelta
}

/**
 * Measures the idle frame interval before the animation starts.
 *
 * Nothing is animated while this runs, so the result reflects what the device
 * can achieve rather than what the technique achieved. Results are later
 * expressed as a ratio of the two.
 */
export function measureBaseline(durationMs = 1000): Promise<Baseline> {
  return new Promise((resolve) => {
    const timestamps: number[] = []
    let start = 0

    const tick = (now: number): void => {
      if (start === 0) start = now
      timestamps.push(now)

      if (now - start < durationMs) {
        requestAnimationFrame(tick)
        return
      }

      const deltas = timestamps.slice(1).map((t, i) => t - (timestamps[i] ?? t))
      // Drop the first delta: the loop's own first frame is often long.
      const settled = deltas.length > 1 ? deltas.slice(1) : deltas
      const medianDelta = median(settled)

      const measuredRefreshHz = medianDelta > 0 ? 1000 / medianDelta : 0
      const refreshRateHz =
        medianDelta > 0 ? (snapRefreshRate(measuredRefreshHz) ?? preciseRate(settled, medianDelta)) : 0

      resolve({
        // Derived from the snapped rate, not from the measured median: the tool
        // takes the budget from here and the ratio from refreshRateHz, so a
        // snapped rate paired with a raw interval would silently disagree.
        frameIntervalMs: refreshRateHz > 0 ? 1000 / refreshRateHz : medianDelta,
        refreshRateHz,
        measuredRefreshHz,
        samples: settled,
        duration: timestamps.length > 0 ? now - start : 0,
      })
    }

    requestAnimationFrame(tick)
  })
}

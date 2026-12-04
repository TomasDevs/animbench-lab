import type { Adapter, AdapterContext, AdapterMeta } from '../types/adapter.ts'
import type { Keyframe } from '../types/animation.ts'
import { interpolate, progressAt } from './interpolate.ts'

/**
 * The reference loop moving elements through left and top instead of transform.
 *
 * Deliberately breaks rule 3, so it never enters the main matrix. It exists to
 * measure what the rule avoids: driver, timing and path match the reference and
 * only the property differs, so any gap to raf is the cost of layout.
 *
 * The loop is a copy of the reference rather than a shared base, so the
 * reference itself stays exactly as validated and measured.
 *
 * Grid only: composite needs scale and rotate, which have no layout property.
 */
export class RafLeftTopAdapter implements Adapter {
  static readonly meta: AdapterMeta = {
    id: 'raf-left-top',
    label: 'requestAnimationFrame (left/top)',
    scenes: ['grid'],
  }

  #ctx: AdapterContext | null = null
  #handle = 0
  #startTime = 0

  init(ctx: AdapterContext): void {
    this.#ctx = ctx
    // Offsets apply to a relatively positioned box without moving it out of its
    // grid cell, so the time-zero picture is unchanged.
    for (const element of ctx.elements) element.style.position = 'relative'
    this.#applyAt(0)
  }

  start(): void {
    if (!this.#ctx || this.#handle !== 0) return
    this.#startTime = performance.now()

    const tick = (now: number): void => {
      const finished = this.#applyAt(now - this.#startTime)
      if (finished) {
        this.#handle = 0
        return
      }
      this.#handle = requestAnimationFrame(tick)
    }
    this.#handle = requestAnimationFrame(tick)
  }

  stop(): void {
    if (this.#handle !== 0) {
      cancelAnimationFrame(this.#handle)
      this.#handle = 0
    }
  }

  dispose(): void {
    this.stop()
    const ctx = this.#ctx
    if (ctx) {
      for (const element of ctx.elements) {
        element.style.position = ''
        element.style.left = ''
        element.style.top = ''
      }
    }
    this.#ctx = null
  }

  #applyAt(elapsed: number): boolean {
    const ctx = this.#ctx
    if (!ctx) return true

    const { spec, elements } = ctx
    let allDone = true

    for (let i = 0; i < elements.length; i++) {
      const element = elements[i]
      if (!element) continue

      const progress = progressAt(spec, elapsed, i)
      if (progress === null) {
        allDone = false
        write(element, interpolate(spec, 0))
        continue
      }

      const total = spec.duration * spec.iterations
      if (elapsed - i * spec.stagger < total) allDone = false

      write(element, interpolate(spec, progress))
    }

    return allDone
  }
}

function write(element: HTMLElement, frame: Keyframe): void {
  element.style.left = `${frame.translateX}px`
  element.style.top = `${frame.translateY}px`
  element.style.opacity = String(frame.opacity)
}

export default RafLeftTopAdapter

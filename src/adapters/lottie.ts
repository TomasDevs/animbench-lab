import lottie from 'lottie-web'
import type { AnimationItem } from 'lottie-web'
import type { Adapter, AdapterContext, AdapterMeta } from '../types/adapter.ts'
import { buildLottieSource, type LottieBox } from '../scenes/lottie-source.ts'

/**
 * Lottie adapter. Separate regime, not the main matrix.
 *
 * Lottie plays a prepared document and renders it into a structure of its own,
 * which breaks the rule that an adapter must not touch the scene. The scene's
 * elements are hidden and the player draws its own equivalent alongside them.
 * That is the reason this technique cannot be compared element for element with
 * the others, and why it is measured separately.
 *
 * The document is generated from the same AnimationSpec rather than exported
 * from a design tool, so the motion is identical by construction. What differs
 * is who draws it.
 */
export class LottieAdapter implements Adapter {
  static readonly meta: AdapterMeta = {
    id: 'lottie',
    label: 'Lottie',
    scenes: ['grid', 'composite'],
  }

  #ctx: AdapterContext | null = null
  #animation: AnimationItem | null = null
  #host: HTMLElement | null = null

  init(ctx: AdapterContext): void {
    this.#ctx = ctx

    // Every layer is placed on its element as laid out at time zero, with the
    // element's own size and fill, so the picture before start matches the
    // scene. Transforms are identity at time zero, so the box is the layout box.
    const rootBox = ctx.root.getBoundingClientRect()
    const boxes: LottieBox[] = ctx.elements.map((element) => {
      const box = element.getBoundingClientRect()
      return {
        centerX: box.left - rootBox.left + box.width / 2,
        centerY: box.top - rootBox.top + box.height / 2,
        width: box.width,
        height: box.height,
        fill: parseFill(getComputedStyle(element).backgroundColor),
      }
    })

    // The scene's own elements are hidden rather than removed: the generator
    // still owns them, and removing nodes would change what dispose() restores.
    for (const element of ctx.elements) element.style.visibility = 'hidden'

    // Pinned to the root's box in viewport pixels, so one document pixel is
    // one CSS pixel whatever the root's positioning context is.
    const host = document.createElement('div')
    host.dataset.lottieHost = 'true'
    host.style.cssText =
      `position:fixed;left:${rootBox.left}px;top:${rootBox.top}px;` +
      `width:${rootBox.width}px;height:${rootBox.height}px;pointer-events:none`
    ctx.root.append(host)
    this.#host = host

    this.#animation = lottie.loadAnimation({
      container: host,
      renderer: 'svg',
      loop: ctx.spec.iterations > 1,
      autoplay: false,
      animationData: buildLottieSource(
        ctx.spec,
        boxes,
        rootBox.width,
        rootBox.height,
      ),
    })
  }

  start(): void {
    this.#animation?.play()
  }

  stop(): void {
    this.#animation?.pause()
  }

  dispose(): void {
    this.#animation?.destroy()
    this.#animation = null
    this.#host?.remove()
    this.#host = null

    const ctx = this.#ctx
    if (ctx) {
      for (const element of ctx.elements) element.style.visibility = ''
    }
    this.#ctx = null
  }
}

/** Computed colours serialise as rgb() or rgba(); Lottie wants 0 to 1. */
function parseFill(color: string): [number, number, number, number] {
  const [r = 0, g = 0, b = 0, a = 1] = (color.match(/[\d.]+/g) ?? []).map(Number)
  return [r / 255, g / 255, b / 255, a]
}

export default LottieAdapter

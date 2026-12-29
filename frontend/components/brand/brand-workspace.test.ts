import { describe, expect, it } from 'vitest'
import { onBrandTextColor } from './brand-workspace'

/** WCAG AA for normal text. */
const MIN_CONTRAST = 4.5

// Computed here rather than imported, so a mistake in the app's own luminance
// code cannot hide itself. https://www.w3.org/TR/WCAG21/#dfn-contrast-ratio
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5]
    .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(a: string, b: string): number {
  const [lighter, darker] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (lighter + 0.05) / (darker + 0.05)
}

const toHex = (...rgb: number[]) =>
  `#${rgb.map((v) => v.toString(16).padStart(2, '0')).join('')}`.toUpperCase()

describe('onBrandTextColor', () => {
  it.each([
    ['amber', '#F59E0B'],
    ['orange', '#F97316'],
    ['green', '#22C55E'],
  ])('is readable on %s (%s)', (_name, brand) => {
    expect(contrast(onBrandTextColor(brand), brand)).toBeGreaterThanOrEqual(MIN_CONTRAST)
  })

  it('is readable on every brand color', () => {
    // Every 5th value per channel: 140,608 colors, both ends included.
    let worst = { brand: '', text: '', ratio: Infinity }
    for (let r = 0; r <= 255; r += 5)
      for (let g = 0; g <= 255; g += 5)
        for (let b = 0; b <= 255; b += 5) {
          const brand = toHex(r, g, b)
          const text = onBrandTextColor(brand)
          const ratio = contrast(text, brand)
          if (ratio < worst.ratio) worst = { brand, text, ratio }
        }
    expect(
      worst.ratio,
      `worst case: ${worst.text} text on ${worst.brand}`,
    ).toBeGreaterThanOrEqual(MIN_CONTRAST)
  })
})

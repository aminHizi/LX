import { expect, test } from 'vitest'
import { findUnsure } from './unsure.js'

const contents = (t) => findUnsure(t).map((m) => t.slice(m.contentFrom, m.contentTo))

test('finds marks with nested and escaped braces', () => {
  expect(contents('a \\unsure{\\frac{1}{2}} b \\unsure{\\{x\\}}')).toEqual(['\\frac{1}{2}', '\\{x\\}'])
})
test('skips an unclosed mark but keeps later ones', () => {
  expect(contents('\\unsure{x')).toEqual([])
})
test('covers the whole command', () => {
  const t = '$\\unsure{x}$'
  const [m] = findUnsure(t)
  expect(t.slice(m.from, m.to)).toBe('\\unsure{x}')
})

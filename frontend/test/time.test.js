import { describe, expect, it } from 'vitest'
import { clockAt, duration, quantity, toLocalInput } from '../src/lib/time.js'

describe('time helpers', () => {
  const serve = '2026-11-08T18:00:00+00:00'
  it('turns minutes before serving into UK clock times', () => {
    expect(clockAt(serve, 0)).toBe('18:00')
    expect(clockAt(serve, -95)).toBe('16:25')
  })
  it('handles British Summer Time', () => {
    expect(clockAt('2026-07-05T17:00:00+00:00', 0)).toBe('18:00')
  })
  it('writes durations in hours and minutes', () => {
    expect(duration(45)).toBe('45 min')
    expect(duration(-125)).toBe('2 h 5 min')
    expect(duration(120)).toBe('2 h')
  })
  it('formats quantities', () => {
    expect(quantity(1500, 'g')).toBe('1.5 kg')
    expect(quantity(300, 'ml')).toBe('300 ml')
    expect(quantity(12, 'each')).toBe('12')
  })
  it('fills datetime inputs in UK time', () => {
    expect(toLocalInput('2026-07-05T17:00:00+00:00')).toBe('2026-07-05T18:00')
  })
})

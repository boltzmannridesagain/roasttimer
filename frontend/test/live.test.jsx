import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { chefStatus, until } from '../src/lib/live.js'
import ChefNowNext from '../src/components/ChefNowNext.jsx'

const plan = {
  serve_at: '2026-11-08T18:00:00+00:00',
  tasks: [{ step: '1', done: true }, { step: '2', done: false }, { step: '3', done: false }, { step: '4', done: false }],
  chefs: [{ id: '9', name: 'Sam', items: [
    { step: '1', name: 'Peel', dish_name: 'Potatoes', start: -90, end: -70, part: 'all' },
    { step: '2', name: 'Roast the chicken', dish_name: 'Chicken', start: -62, end: -57, part: 'start' },
    { step: '3', name: 'Chop', dish_name: 'Carrots', start: -40, end: -35, part: 'all' },
    { step: '4', name: 'Carve', dish_name: 'Chicken', start: -15, end: -5, part: 'all' },
  ] }],
}

describe('cooking day', () => {
  it("works out a chef's now, next and later, skipping done jobs", () => {
    const s = chefStatus(plan, '9', -60)
    expect(s.now.map((i) => i.name)).toEqual(['Roast the chicken'])
    expect(s.next.name).toBe('Chop')
    expect(s.later.map((i) => i.name)).toEqual(['Carve'])
  })
  it('says how long until things', () => {
    expect(until(4.2)).toBe('in 5 min')
    expect(until(-1)).toBe('now')
    expect(until(75)).toBe('in 1 h 15 min')
  })
  it('highlights the next job shortly before it starts', () => {
    const { container } = render(<ChefNowNext plan={plan} chefId="9" nowMin={-44} />)
    expect(screen.getByText(/Next in 4 min/)).toBeTruthy()
    expect(container.querySelector('.next.soon')).toBeTruthy()
  })
})

describe('the next job card', () => {
  it('ticks the next job off with Done', () => {
    const onDone = vi.fn()
    render(<ChefNowNext plan={plan} chefId="9" nowMin={-44} onDone={onDone} />)
    fireEvent.click(screen.getByText('Done'))
    expect(onDone).toHaveBeenCalledWith('3')
  })
})

describe('steps written for helpers (part 5)', () => {
  it('says how to do the next job, and the safety check on the last cooking step', () => {
    const notes = { '3': { how: 'Into batons about the thickness of a finger.' }, '2': { how: 'Turn halfway.', check: 'No pink meat.' } }
    const { rerender } = render(<ChefNowNext plan={plan} chefId="9" nowMin={-44} notes={notes} />)
    expect(screen.getByText('Into batons about the thickness of a finger.')).toBeTruthy()
    rerender(<ChefNowNext plan={plan} chefId="9" nowMin={-60} notes={notes} />)
    expect(screen.getByText('Turn halfway.')).toBeTruthy()
    expect(screen.getByText('Check: No pink meat.')).toBeTruthy()
  })
})

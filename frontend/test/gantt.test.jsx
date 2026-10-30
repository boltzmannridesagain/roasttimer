import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Gantt from '../src/components/Gantt.jsx'
import Timeline from '../src/components/Timeline.jsx'

const meal = { dishes: [{ id: 1, steps: [{ id: 10, appliance_kind: 'oven' }, { id: 11, appliance_kind: null }] }] }
const plan = {
  serve_at: '2026-11-08T18:00:00+00:00', start: -105, status: 'planned', problems: [],
  tasks: [
    { step: '10', dish: '1', dish_name: 'Roast chicken', name: 'Roast the chicken', start: -105, end: -15, duration: 90, segments: [{ start: -105, end: -100 }, { start: -20, end: -15 }] },
    { step: '11', dish: '1', dish_name: 'Roast chicken', name: 'Rest the chicken', start: -15, end: 0, duration: 15, segments: [] },
  ],
}

describe('plan views', () => {
  it('draws one row per dish with oven bars and hands-on marks', () => {
    const { container } = render(<Gantt meal={meal} plan={plan} />)
    expect(screen.getByText('Roast chicken')).toBeTruthy()
    expect(container.querySelectorAll('rect.kind-oven')).toHaveLength(1)
    expect(container.querySelectorAll('rect.hands-on')).toHaveLength(2)
  })
  it('lists steps with clock times, ending in serving', () => {
    render(<Timeline plan={plan} />)
    expect(screen.getByText('16:15')).toBeTruthy()
    expect(screen.getByText('Serve')).toBeTruthy()
  })
})

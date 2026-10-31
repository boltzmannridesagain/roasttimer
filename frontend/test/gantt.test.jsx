import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Gantt from '../src/components/Gantt.jsx'
import Timeline from '../src/components/Timeline.jsx'

const meal = { dishes: [{ id: 1, steps: [{ id: 10, appliance_kind: 'oven' }, { id: 11, appliance_kind: null }, { id: 12, appliance_kind: null }] }] }
const plan = {
  serve_at: '2026-11-08T18:00:00+00:00', start: -115, status: 'planned', problems: [], delay: 0,
  oven_settings: [{ unit: 'o', unit_name: 'Oven', start: -105, end: -15, temp: 180 }],
  reminders: [{ at: -120, text: 'Turn on the oven to 180°C', unit: 'o' }],
  tasks: [
    { step: '12', dish: '1', dish_name: 'Roast chicken', name: 'Prepare the chicken', start: -115, end: -105, duration: 10, segments: [{ start: -115, end: -105, part: 'all', chef: 'a', chef_name: 'Sam' }] },
    { step: '10', dish: '1', dish_name: 'Roast chicken', name: 'Roast the chicken', start: -105, end: -15, duration: 90, unit: 'o', unit_name: 'Oven', segments: [{ start: -105, end: -100, part: 'start', chef: 'a', chef_name: 'Sam' }, { start: -20, end: -15, part: 'finish', chef: 'a', chef_name: 'Sam' }] },
    { step: '11', dish: '1', dish_name: 'Roast chicken', name: 'Rest the chicken', start: -15, end: 0, duration: 15, segments: [] },
  ],
}

describe('plan chart', () => {
  it('draws the oven band, one row per dish, and bars coloured by where they happen', () => {
    const { container } = render(<Gantt meal={meal} plan={plan} />)
    expect(screen.getByText('Roast chicken')).toBeTruthy()
    expect(screen.getByText('180°')).toBeTruthy()
    expect(container.querySelectorAll('.gbar.kind-oven')).toHaveLength(1)
    expect(container.querySelectorAll('.gbar.kind-counter')).toHaveLength(1)
    expect(container.querySelectorAll('.gbar.kind-rest')).toHaveLength(1)
    expect(container.querySelectorAll('.hands')).toHaveLength(2) // Put in and take out.
    expect(screen.getByText('18:00 serve')).toBeTruthy()
  })
  it('selects a step when its bar is tapped', () => {
    const onSelect = vi.fn()
    render(<Gantt meal={meal} plan={plan} onSelect={onSelect} />)
    fireEvent.click(screen.getByLabelText('Roast the chicken, 16:15 to 17:45'))
    expect(onSelect).toHaveBeenCalledWith('10')
  })
  it('shows rows per cook', () => {
    render(<Gantt meal={meal} plan={plan} view="cook" />)
    expect(screen.getByText('Sam')).toBeTruthy()
  })
  it('lists steps with clock times, ending in serving', () => {
    render(<Timeline plan={plan} />)
    expect(screen.getByText('16:15')).toBeTruthy()
    expect(screen.getByText('Serve')).toBeTruthy()
  })
})

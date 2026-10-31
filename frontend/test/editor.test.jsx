import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import MealEditor, { stepSummary } from '../src/components/MealEditor.jsx'
import { HouseholdProvider } from '../src/lib/household.jsx'
import { stubFetch } from './fetchStub.js'

const meal = {
  id: 1, name: 'Sunday lunch', serve_at: '2026-11-08T13:00:00+00:00', guests: 6,
  chefs: [{ chef: 1, name: 'You', windows: [] }],
  dishes: [{ id: 5, name: 'Roast beef', quantity: 1500, unit: 'g', pieces: 1, steps: [
    { id: 50, name: 'Season the beef', duration: 5, hands_on: 'all', appliance_kind: null, attend_start: 0, attend_end: 0, attend_mid: 0, hold_after: 60 },
    { id: 51, name: 'Roast the beef', duration: 80, hands_on: 'ends', appliance_kind: 'oven', attend_start: 3, attend_end: 5, attend_mid: 0, temp_min: 160, temp_max: 180, hold_after: 0 },
    { id: 52, name: 'Rest the beef', duration: 20, hands_on: 'ends', appliance_kind: null, attend_start: 0, attend_end: 0, attend_mid: 0, hold_after: 30 },
  ] }],
}

function setup() {
  stubFetch({ me: { guest: true, appliances: [{ id: 1, kind: 'oven', name: 'Oven', capacity: 3, count: 1 }], chefs: [] },
    skills: [{ key: 'oven', name: 'Handling the oven' }], categories: [], dishes: [], templates: [] })
  const actions = { meal: vi.fn(), dish: vi.fn(), step: vi.fn(), removeStep: vi.fn(), removeDish: vi.fn(), addStep: vi.fn(),
    addDish: vi.fn(), applyTemplate: vi.fn(), setChef: vi.fn(), removeChef: vi.fn() }
  render(<HouseholdProvider><MealEditor meal={meal} actions={actions} /></HouseholdProvider>)
  return actions
}

describe('edit meal', () => {
  it('describes steps in plain words', () => {
    expect(stepSummary(meal.dishes[0].steps[0]).text).toBe('5 min at the counter')
    expect(stepSummary(meal.dishes[0].steps[1]).text).toBe('80 min in the oven')
    expect(stepSummary(meal.dishes[0].steps[2]).text).toBe('20 min, hands-off')
  })

  it('changes the number of people and the amount with the steppers', () => {
    const actions = setup()
    fireEvent.click(screen.getByLabelText('One more'))
    expect(actions.meal).toHaveBeenCalledWith({ guests: 7 })
    fireEvent.click(screen.getByLabelText('More Roast beef'))
    expect(actions.dish).toHaveBeenCalledWith(5, { quantity: 1600 })
  })

  it('shows every detail of a step only when you open it, and saves changes', () => {
    const actions = setup()
    fireEvent.click(screen.getByText(/Roast beef/, { selector: 'button' }))
    expect(screen.getByText('80 min in the oven')).toBeTruthy()
    expect(screen.queryByLabelText('Lowest oven temperature')).toBeNull()
    fireEvent.click(screen.getByText('Roast the beef'))
    const lowest = screen.getByLabelText('Lowest oven temperature')
    fireEvent.change(lowest, { target: { value: '170' } })
    fireEvent.blur(lowest)
    expect(actions.step).toHaveBeenCalledWith(51, { temp_min: 170 })
    fireEvent.click(screen.getByLabelText('Remove Roast the beef'))
    expect(actions.removeStep).toHaveBeenCalledWith(51)
  })
})

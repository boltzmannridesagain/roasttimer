import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import MealEditor, { stepSummary } from '../src/components/MealEditor.jsx'
import { HouseholdProvider } from '../src/lib/household.jsx'
import { bigMoments, effortLine, serves } from '../src/lib/plan.js'
import { kindGroup } from '../src/lib/kinds.js'
import { stubFetch } from './fetchStub.js'

const meal = {
  id: 1, name: 'Dinner party', serve_at: '2026-11-08T19:00:00+00:00', guests: 6,
  chefs: [{ chef: 1, name: 'You', windows: [] }],
  courses: [{ id: 3, name: 'Starter', serve_at: '2026-11-08T19:00:00+00:00' }, { id: 4, name: 'Dessert', serve_at: '2026-11-08T20:30:00+00:00' }],
  dishes: [{ id: 5, name: 'Lasagne', quantity: 2000, unit: 'g', pieces: 1, course: null, made_ahead: false,
    make_ahead: { note: 'Assemble it the day before.' }, steps: [
      { id: 50, name: 'Layer the lasagne', duration: 15, hands_on: 'all', appliance_kind: null, day_before: true },
      { id: 51, name: 'Bake the lasagne', duration: 55, hands_on: 'ends', appliance_kind: 'oven', attend_start: 2, attend_end: 2 },
    ] },
  { id: 6, name: 'Burgers', quantity: 6, unit: 'each', pieces: 1, course: null, made_ahead: false, make_ahead: null, steps: [
    { id: 60, name: 'Barbecue the burgers', duration: 12, hands_on: 'ends', appliance_kind: 'bbq', attend_start: 2, attend_end: 2 },
  ] }],
}

function setup() {
  stubFetch({ me: { guest: true, appliances: [{ id: 1, kind: 'oven', name: 'Oven', capacity: 3, count: 1 }], chefs: [] },
    skills: [], categories: [], dishes: [], templates: [] })
  const actions = { meal: vi.fn(), dish: vi.fn(), step: vi.fn(), removeStep: vi.fn(), removeDish: vi.fn(), addStep: vi.fn(),
    addDish: vi.fn(), applyTemplate: vi.fn(), setChef: vi.fn(), removeChef: vi.fn(),
    addCourse: vi.fn(), course: vi.fn(), removeCourse: vi.fn() }
  render(<HouseholdProvider><MealEditor meal={meal} actions={actions} /></HouseholdProvider>)
  return actions
}

describe('courses and making ahead', () => {
  it('lists courses, puts a dish in one, and adds another 45 minutes after the last', () => {
    const actions = setup()
    expect(screen.getAllByLabelText('Course').map((i) => i.value)).toEqual(['Starter', 'Dessert'])
    fireEvent.change(screen.getByLabelText('Course for Lasagne'), { target: { value: '4' } })
    expect(actions.dish).toHaveBeenCalledWith(5, { course: 4 })
    fireEvent.click(screen.getByText('+ Add a course'))
    expect(actions.addCourse).toHaveBeenCalledWith(expect.objectContaining({ name: 'Main' }))
    expect(actions.addCourse.mock.calls[0][0].serve_at).toMatch(/T21:15$/)
  })

  it('offers making ahead only for dishes that can be', () => {
    const actions = setup()
    fireEvent.click(screen.getByLabelText(/Make it the day before/))
    expect(actions.dish).toHaveBeenCalledWith(5, { made_ahead: true })
    expect(screen.getAllByText(/Make it the day before/)).toHaveLength(1)
  })

  it('says where any appliance is', () => {
    expect(stepSummary(meal.dishes[1].steps[0]).text).toBe('12 min on the barbecue')
    expect(kindGroup('air_fryer')).toBe('heat')
    expect(kindGroup('slow_cooker')).toBe('hob')
  })

  it('shows a serve moment for each course', () => {
    const plan = {
      start: -60, delay: 0, reminders: [], chefs: [{ minutes: 20 }],
      courses: [{ id: 3, name: 'Starter', at: 0 }, { id: 4, name: 'Dessert', at: 90 }],
      tasks: [{ step: '1', start: -60, end: 0, duration: 60, final: true, serve: 0, name: 'Make soup', segments: [] },
        { step: '2', start: 50, end: 90, duration: 40, final: true, serve: 90, name: 'Bake pudding', segments: [] }],
    }
    expect(serves(plan).map((s) => s.text)).toEqual(['Serve the starter', 'Serve the dessert'])
    const moments = bigMoments(plan, {})
    expect(moments.filter((m) => m.kind === 'serve').map((m) => m.at)).toEqual([0, 90])
    expect(effortLine(plan)).toBe('most of it is the cooking looking after itself')
  })
})

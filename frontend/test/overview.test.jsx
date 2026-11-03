import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import PlanOverview from '../src/components/PlanOverview.jsx'
import { bigMoments, phases, shortReminder, stepKinds } from '../src/lib/plan.js'

const meal = {
  name: 'Sunday lunch', guests: 6, serve_at: '2026-11-08T13:00:00+00:00',
  dishes: [{ id: 1, name: 'Roast beef', quantity: 1500, unit: 'g', steps: [{ id: 1, appliance_kind: null }, { id: 2, appliance_kind: 'oven' }] },
    { id: 2, name: 'Carrots', quantity: 500, unit: 'g', steps: [{ id: 3, appliance_kind: 'hob' }] }],
  chefs: [{ chef: 'y', name: 'You', windows: [] }, { chef: 's', name: 'Sam', windows: [{ from: '2026-11-08T12:00:00+00:00', to: null }] }],
}
const plan = {
  serve_at: '2026-11-08T13:00:00+00:00', start: -145, delay: 0, status: 'planned',
  problems: [{ kind: 'wait', message: 'A few things wait a little longer than ideal (up to 3 minutes more): carrots.', suggestion: 'Keep them warm.' }],
  explanation: [{ kind: 'busiest', start: -30, end: 0, minutes: 25, people: 2, text: 'Busiest half hour…' }],
  reminders: [{ at: -130, text: 'Turn on the oven to 210°C', unit: 'o' }, { at: -95, text: 'Turn the oven down to 170°C', unit: 'o' }, { at: 0, text: 'Turn off the oven', unit: 'o' }],
  chefs: [{ id: 'y', name: 'You', minutes: 30, items: [] }, { id: 's', name: 'Sam', minutes: 10, items: [] }],
  tasks: [
    { step: '1', dish: '1', dish_name: 'Roast beef', name: 'Season the beef', start: -145, end: -140, duration: 5, segments: [{ start: -145, end: -140, part: 'all', chef: 'y', chef_name: 'You' }] },
    { step: '2', dish: '1', dish_name: 'Roast beef', name: 'Roast the beef', start: -115, end: -35, duration: 80, segments: [{ start: -115, end: -112, part: 'start', chef: 'y', chef_name: 'You' }, { start: -40, end: -35, part: 'finish', chef: 'y', chef_name: 'You' }] },
    { step: '3', dish: '2', dish_name: 'Carrots', name: 'Boil the carrots', start: -15, end: 0, duration: 15, segments: [{ start: -15, end: -13, part: 'start', chef: 's', chef_name: 'Sam' }] },
  ],
}

describe('meal summary', () => {
  it('picks the big moments: the first job, the oven, the longest oven job in and out, then serving', () => {
    const moments = bigMoments(plan, stepKinds(meal))
    expect(moments.map((m) => m.text)).toEqual(['Start: season the beef', 'Oven on, 210°C', 'Roast beef in', 'Oven down to 170°C', 'Roast beef out', 'Serve'])
  })
  it('shortens oven reminders', () => {
    expect(shortReminder('Turn the oven up to 220°C')).toBe('Oven up to 220°C')
    expect(shortReminder('Turn off the top oven')).toBe('Top oven off')
  })
  it('splits the work at quiet stretches and marks the busy bit', () => {
    const list = phases(plan)
    expect(list.map((p) => p.title)).toEqual(['Getting started', 'Meanwhile', 'The final stretch'])
    expect(list[0].quietUntil).toBe(-40) // Turning the oven down at -95 is a (small) job too.
    expect(list[1].quietUntil).toBe(-15)
    expect(list[2].busy).toBe(true)
    expect(list[1].busy).toBe(false)
    expect(list[2].cooks).toEqual(['Sam'])
  })
  it('labels plating up from when the first dish done in the last few minutes comes off', () => {
    const list = phases({ ...plan, plating: [{ serve: 0, from: -8 }] })
    const last = list[list.length - 1].items
    expect(last.map((i) => [i.at, i.name])).toContainEqual([-8, 'Plate up as each thing is ready'])
  })
  it('leads with when it is on the table, when to start, and that it fits', () => {
    render(<MemoryRouter><PlanOverview meal={{ ...meal, plan }} /></MemoryRouter>)
    expect(screen.getByText('On the table at 13:00')).toBeTruthy()
    expect(screen.getByText('Everything fits')).toBeTruthy()
    expect(screen.getByText(/A few things wait a little longer/)).toBeTruthy()
    expect(screen.getByText('Getting started')).toBeTruthy()
    expect(screen.getAllByText(/nothing to do\. Time for a cup of tea/).length).toBeGreaterThan(0)
    expect(screen.getByText('From 12:00 · 10 minutes of jobs')).toBeTruthy()
  })
})

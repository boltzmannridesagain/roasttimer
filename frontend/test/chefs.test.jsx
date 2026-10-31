import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HouseholdProvider } from '../src/lib/household.jsx'
import Chefs from '../src/pages/Chefs.jsx'
import ChefLists from '../src/components/ChefLists.jsx'
import { stubFetch } from './fetchStub.js'

const skills = [{ key: 'peel', name: 'Peeling' }, { key: 'carve', name: 'Carving' }]
const me = { guest: true, user: null, appliances: [], chefs: [{ id: 5, name: 'Sam', notes: '', skills: ['peel'] }] }

describe('chefs page', () => {
  it('ticks and unticks skills', async () => {
    const calls = stubFetch({ me, skills, categories: [], 'PATCH chefs/5': {} })
    render(<HouseholdProvider><Chefs /></HouseholdProvider>)
    const carving = await screen.findByLabelText('Carving')
    expect(screen.getByLabelText('Peeling').checked).toBe(true)
    expect(carving.checked).toBe(false)
    fireEvent.click(carving)
    await waitFor(() => expect(calls).toContainEqual({ method: 'PATCH', path: 'chefs/5', body: { skills: ['peel', 'carve'] } }))
  })

  it('adds a chef by name', async () => {
    const calls = stubFetch({ me, skills, categories: [], 'POST chefs': {} })
    render(<HouseholdProvider><Chefs /></HouseholdProvider>)
    fireEvent.change(await screen.findByLabelText("New chef's name"), { target: { value: 'Jo' } })
    fireEvent.click(screen.getByText('+ Add chef'))
    await waitFor(() => expect(calls).toContainEqual({ method: 'POST', path: 'chefs', body: { name: 'Jo' } }))
  })
})

describe('chef lists', () => {
  it("shows each chef's jobs in order with which part of the step", () => {
    const plan = {
      serve_at: '2026-11-08T18:00:00+00:00',
      chefs: [{ id: '1', name: 'Sam', minutes: 25, items: [
        { start: -90, end: -85, name: 'Roast the chicken', part: 'start' },
        { start: -60, end: -40, name: 'Peel the potatoes', part: 'all' },
      ] }],
    }
    render(<ChefLists plan={plan} />)
    expect(screen.getByText('16:30')).toBeTruthy()
    expect(screen.getByText('(start)')).toBeTruthy()
    expect(screen.getByText(/25 min hands-on/)).toBeTruthy()
  })
})

describe('jobs nobody is ticked for', () => {
  it('are marked in the chef lists', () => {
    const plan = { serve_at: '2026-11-08T18:00:00+00:00', chefs: [{ id: '1', name: 'Lucas', minutes: 10, items: [
      { start: -20, end: -10, name: 'Carve the lamb', part: 'all', unskilled: true },
    ] }] }
    render(<ChefLists plan={plan} />)
    expect(screen.getByText('not ticked for this')).toBeTruthy()
  })
})

import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HouseholdProvider } from '../src/lib/household.jsx'
import Kitchen from '../src/pages/Kitchen.jsx'
import { timelineItems } from '../src/components/Timeline.jsx'
import { stubFetch } from './fetchStub.js'

const me = {
  guest: true, user: null, chefs: [],
  appliances: [
    { id: 1, kind: 'oven', name: 'Oven', count: 1, capacity: 3, is_fan: true, max_temp: 250 },
    { id: 2, kind: 'hob', name: 'Hob', count: 4, capacity: 1, is_fan: true, max_temp: 250 },
  ],
}

describe('kitchen page', () => {
  it('shows each appliance with its settings', async () => {
    stubFetch({ me, skills: [], categories: [] })
    render(<HouseholdProvider><Kitchen /></HouseholdProvider>)
    expect(await screen.findByLabelText('Oven name')).toBeTruthy()
    expect(screen.getByLabelText('Rings').value).toBe('4')
    expect(screen.getByLabelText('Shelves (trays at once)').value).toBe('3')
  })

  it('saves a change when you leave the field, and adds appliances', async () => {
    const calls = stubFetch({ me, skills: [], categories: [], 'PATCH appliances/1': {}, 'POST appliances': {} })
    render(<HouseholdProvider><Kitchen /></HouseholdProvider>)
    const shelves = await screen.findByLabelText('Shelves (trays at once)')
    fireEvent.change(shelves, { target: { value: '4' } })
    fireEvent.blur(shelves)
    fireEvent.click(screen.getByText('+ Microwave'))
    await waitFor(() => {
      expect(calls).toContainEqual({ method: 'PATCH', path: 'appliances/1', body: { capacity: 4 } })
      expect(calls).toContainEqual({ method: 'POST', path: 'appliances', body: { kind: 'microwave' } })
    })
  })
})

describe('timeline', () => {
  it('puts oven reminders before steps at the same time', () => {
    const items = timelineItems({
      tasks: [{ step: '1', start: -60 }, { step: '2', start: -30 }],
      reminders: [{ at: -75, text: 'Turn on the oven to 180°C' }, { at: -30, text: 'Turn the oven up to 210°C' }],
    })
    expect(items.map((i) => i.type)).toEqual(['reminder', 'task', 'reminder', 'task'])
  })
})

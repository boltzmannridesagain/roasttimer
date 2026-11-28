import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { alertsDue } from '../src/lib/alerts.js'
import CookPage from '../src/pages/CookPage.jsx'
import { stubFetch } from './fetchStub.js'

const items = [
  { step: '1', name: 'Peel the potatoes', start: -90, end: -75 },
  { step: '2', name: 'Make the gravy', start: -15, end: -5 },
]

describe("a cook's phone nudging them (part 3)", () => {
  it('nudges a minute before a job and again when it starts', () => {
    expect(alertsDue(items, -17, -16.5)).toEqual([])
    expect(alertsDue(items, -16.5, -15.9).map((a) => [a.item.name, a.kind])).toEqual([['Make the gravy', 'soon']])
    expect(alertsDue(items, -15.5, -14.9).map((a) => [a.item.name, a.kind])).toEqual([['Make the gravy', 'now']])
  })

  it('never nudges twice for the same moment', () => {
    const first = alertsDue(items, -16.2, -15.8)
    const second = alertsDue(items, -15.8, -15.4)
    expect(first.length + second.length).toBe(1)
  })

  it('turns alerts on with a tap and keeps the screen on while cooking', async () => {
    const request = vi.fn(() => Promise.resolve({ release: () => Promise.resolve() }))
    Object.defineProperty(navigator, 'wakeLock', { value: { request }, configurable: true })
    const plan = { serve_at: '2099-11-08T18:00:00+00:00', delay: 0, tasks: [],
      chefs: [{ id: '2', name: 'Sam', minutes: 10, items: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, part: 'all' }] }] }
    stubFetch({ 'cook/sam-tok': { name: 'Sunday lunch', guests: 6, plan, me: { id: '2', name: 'Sam' }, expired: false,
      started_at: '2099-11-08T16:00:00+00:00', can_tick: true, my_steps: ['2'] } })
    render(<MemoryRouter initialEntries={['/cook/sam-tok']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    fireEvent.click(await screen.findByText('Turn on alerts'))
    expect(await screen.findByText(/The screen stays on while you cook/)).toBeTruthy()
    expect(request).toHaveBeenCalledWith('screen')
  })
})

describe('the kitchen screen', () => {
  it("shows every cook's now and next in big type, from the meal's link", async () => {
    const plan = { serve_at: '2099-11-08T18:00:00+00:00', delay: 0, tasks: [], reminders: [{ at: -60, text: 'Turn the oven up to 210°C' }],
      chefs: [
        { id: '1', name: 'You', minutes: 20, items: [{ step: '1', name: 'Peel the potatoes', dish_name: 'Mash', start: -90, end: -75, part: 'all' }] },
        { id: '2', name: 'Sam', minutes: 10, items: [{ step: '2', name: 'Make the gravy', dish_name: 'Gravy', start: -15, end: -5, part: 'all' }] },
      ] }
    stubFetch({ 'cook/tok123': { name: 'Sunday lunch', guests: 6, plan, me: null, expired: false } })
    render(<MemoryRouter initialEntries={['/cook/tok123']}><Routes><Route path="/cook/:token" element={<CookPage />} /></Routes></MemoryRouter>)
    fireEvent.click(await screen.findByText('Show as a kitchen screen'))
    expect(await screen.findByText('Leave the kitchen screen')).toBeTruthy()
    expect(document.querySelector('.kitchen-screen')).toBeTruthy()
    expect(screen.getByText(/Peel the potatoes/)).toBeTruthy()
    expect(screen.getByText(/Make the gravy/)).toBeTruthy()
    expect(screen.getByText('Turn the oven up to 210°C')).toBeTruthy()
  })
})

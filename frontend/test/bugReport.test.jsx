import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { HouseholdProvider } from '../src/lib/household.jsx'
import ChatPanel from '../src/components/ChatPanel.jsx'
import { detailsText } from '../src/lib/bugReport.js'
import { stubFetch } from './fetchStub.js'

vi.mock('html2canvas', () => ({ default: async () => ({ toDataURL: () => 'data:image/png;base64,AAAA' }) }))

const meal = { id: 7, name: 'Sunday roast', plan: { status: 'planned' }, plan_stale: false, plan_built_at: '2026-11-08T12:00:00Z' }
const allowance = { used: 0, limit: 1000, remaining: 1000, guest: true }

describe('bug button', () => {
  it('writes the details someone needs to look the moment up', () => {
    const text = detailsText({ meal, messages: [{ id: 4, kind: 'assistant' }, { id: 5, kind: 'user' }], error: 'Boom', pending: null })
    expect(text).toContain('Meal: 7 "Sunday roast"')
    expect(text).toContain('Last reply: message 4')
    expect(text).toContain('Plan: planned')
    expect(text).toContain('Error on screen: Boom')
  })

  it('saves a screenshot with the details and copies where they are', async () => {
    const copied = []
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (t) => { copied.push(t) } } })
    const calls = stubFetch({
      me: { guest: true, appliances: [], chefs: [], bug_reports: true }, skills: [],
      'meals/7/chat': { messages: [], allowance },
      'POST meals/7/bug-report': { details: 'var/bug-reports/x-m7.txt', screenshot: 'var/bug-reports/x-m7.png' },
    })
    render(<HouseholdProvider><ChatPanel meal={meal} onMeal={() => {}} /></HouseholdProvider>)
    await waitFor(() => expect(calls.some((c) => c.path === 'me')).toBe(true))
    await new Promise((r) => setTimeout(r, 0))
    fireEvent.click(screen.getByLabelText('Copy details for a bug report'))
    await waitFor(() => expect(copied).toHaveLength(1))
    const sent = calls.find((c) => c.path === 'meals/7/bug-report')
    expect(sent.body.screenshot).toBe('data:image/png;base64,AAAA')
    expect(copied[0]).toContain('Screenshot: var/bug-reports/x-m7.png')
    expect(copied[0]).toContain('Saved: var/bug-reports/x-m7.txt')
  })

  it('only copies the details when bug reports are off', async () => {
    const copied = []
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (t) => { copied.push(t) } } })
    const calls = stubFetch({ me: { guest: true, appliances: [], chefs: [], bug_reports: false }, skills: [], 'meals/7/chat': { messages: [], allowance } })
    render(<HouseholdProvider><ChatPanel meal={meal} onMeal={() => {}} /></HouseholdProvider>)
    await waitFor(() => expect(calls.some((c) => c.path === 'me')).toBe(true))
    await new Promise((r) => setTimeout(r, 0))
    fireEvent.click(screen.getByLabelText('Copy details for a bug report'))
    await waitFor(() => expect(copied).toHaveLength(1))
    expect(calls.some((c) => c.path === 'meals/7/bug-report')).toBe(false)
  })
})

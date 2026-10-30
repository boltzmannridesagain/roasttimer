import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { PlanSummary } from '../src/components/PlanView.jsx'
import Timeline from '../src/components/Timeline.jsx'

const base = { serve_at: '2026-11-08T18:00:00+00:00', start: -60, delay: 0, reminders: [], explanation: [], problems: [] }
const task = { step: '7', dish: '1', dish_name: 'Carrots', name: 'Boil the carrots', start: -15, end: 0, duration: 15, segments: [] }

describe('plan summary', () => {
  it('shows a late plan with the time it can be ready and why', () => {
    render(<PlanSummary plan={{ ...base, status: 'late', delay: 15, ready_at: '18:15',
      problems: [{ kind: 'late', message: "Everything can't be ready by 18:00." }, { kind: 'windows', message: "The people cooking aren't free when the work needs doing.", suggestion: 'Let someone start earlier.' }],
      explanation: [{ kind: 'start', text: 'Start at 17:00 with "Peel".' }] }} />)
    expect(screen.getByText(/can't be ready on time/)).toBeTruthy()
    expect(screen.getByText('18:15')).toBeTruthy()
    expect(screen.getByText('Let someone start earlier.')).toBeTruthy()
    expect(screen.getByText('Start at 17:00 with "Peel".')).toBeTruthy()
  })
})

describe('moving a step', () => {
  it('fixes a step at a new time on the day of the meal', () => {
    const step = vi.fn()
    render(<Timeline plan={{ ...base, status: 'planned', tasks: [task] }} actions={{ step }} />)
    fireEvent.click(screen.getByText('Move'))
    fireEvent.change(screen.getByLabelText('New start time for Boil the carrots'), { target: { value: '17:30' } })
    fireEvent.click(screen.getByText('Fix here'))
    expect(step).toHaveBeenCalledWith(7, { pinned_start: '2026-11-08T17:30' })
  })

  it('lets a fixed step go again', () => {
    const step = vi.fn()
    render(<Timeline plan={{ ...base, status: 'planned', tasks: [{ ...task, pinned: true }] }} actions={{ step }} />)
    expect(screen.getByText('fixed time')).toBeTruthy()
    fireEvent.click(screen.getByText('Unfix'))
    expect(step).toHaveBeenCalledWith(7, { pinned_start: null })
  })
})

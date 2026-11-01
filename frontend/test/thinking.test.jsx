import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Thinking from '../src/components/Thinking.jsx'
import ChatPanel from '../src/components/ChatPanel.jsx'
import { CAPTIONS, pickScenes } from '../src/lib/thinking.js'
import { SCENES } from '../src/components/ThinkingScenes.jsx'

const roast = { id: 7, dishes: [
  { name: 'Roast chicken', steps: [{ name: 'Roast', appliance_kind: 'oven' }, { name: 'Carve', appliance_kind: null }] },
  { name: 'Gravy', steps: [{ name: 'Simmer', appliance_kind: 'hob' }] },
] }

describe('picking the thinking scenes', () => {
  it('starts with what the message is about, fills up from the meal, and always ends on the plan', () => {
    expect(pickScenes('Add Yorkshire puddings', roast)).toEqual(['mixer', 'oven', 'pot', 'plan'])
    expect(pickScenes('Burgers on the barbecue for 10', null)).toEqual(['bbq', 'plan'])
    expect(pickScenes('Can I bake the cake the morning before?', null)).toEqual(['mixer', 'oven', 'plan'])
    expect(pickScenes('Move dinner to 7:30', null)).toEqual(['timer', 'plan'])
  })

  it('reads where the steps cook, then dish and step names, then prep at the counter', () => {
    const party = { dishes: [{ name: 'Birthday cake', steps: [] }, { name: 'Chips', steps: [{ name: 'Fry', appliance_kind: 'air_fryer' }] }] }
    expect(pickScenes('Thanks!', party)).toEqual(['airfryer', 'mixer', 'plan'])
    const tea = { dishes: [{ name: 'Beef stew', steps: [{ name: 'Brown', appliance_kind: 'hob' }, { name: 'Cook', appliance_kind: 'slow_cooker' }] }] }
    expect(pickScenes('Thanks!', tea)).toEqual(['pot', 'slow', 'plan'])
    expect(pickScenes('Thanks!', { dishes: [{ name: 'Cheese board', steps: [{ name: 'Arrange', appliance_kind: null }] }] })).toEqual(['chop', 'plan'])
  })

  it('a time in a dish name is not a reason for the clock', () => {
    expect(pickScenes('Thanks!', { dishes: [{ name: '5 minute fudge', steps: [] }] })).toEqual(['timer', 'peas', 'plan'])
  })

  it('plays the clock and the peas when there is nothing to go on', () => {
    expect(pickScenes('Thanks!', { dishes: [] })).toEqual(['timer', 'peas', 'plan'])
  })

  it('has a drawing and captions for every scene it can pick', () => {
    for (const scene of Object.keys(CAPTIONS)) expect(SCENES[scene]).toBeTruthy()
    expect(Object.keys(SCENES).sort()).toEqual(Object.keys(CAPTIONS).sort())
  })
})

describe('the thinking bubble', () => {
  afterEach(() => vi.useRealTimers())

  it('goes round its scenes every few seconds, and screen readers hear one plain line', () => {
    vi.useFakeTimers()
    const { container } = render(<Thinking message="Burgers on the barbecue" meal={null} />)
    const bubble = container.querySelector('.thinking')
    expect(bubble.dataset.scene).toBe('bbq')
    expect(screen.getByText('Lighting the coals…')).toBeTruthy()
    expect(screen.getByText('Working it out…').className).toBe('sr-only')
    act(() => { vi.advanceTimersByTime(3000) })
    expect(bubble.dataset.scene).toBe('plan')
    expect(screen.getByText('Writing it all down…')).toBeTruthy()
    act(() => { vi.advanceTimersByTime(3000) })
    expect(bubble.dataset.scene).toBe('bbq')
    expect(screen.getByText('Finding room on the grill…')).toBeTruthy()
  })

  it('shows in the chat while it waits for the answer', async () => {
    let answer
    global.fetch = vi.fn((url, options = {}) => {
      if (options.method === 'POST') return new Promise((resolve) => { answer = resolve })
      return Promise.resolve({ ok: true, status: 200, json: async () => ({ messages: [], allowance: null }) })
    })
    const { container } = render(<ChatPanel meal={roast} onMeal={() => {}} />)
    fireEvent.change(await screen.findByLabelText('Message'), { target: { value: 'Add Yorkshire puddings' } })
    fireEvent.click(screen.getByText('Send'))
    expect((await screen.findByText('Working it out…')).closest('.thinking').dataset.scene).toBe('mixer')
    await act(async () => { answer({ ok: true, status: 200, json: async () => ({ messages: [], allowance: null }) }) })
    expect(container.querySelector('.thinking')).toBeNull()
  })
})

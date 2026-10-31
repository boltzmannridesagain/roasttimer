import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import ChatPanel from '../src/components/ChatPanel.jsx'
import { Markdown } from '../src/lib/markdown.jsx'
import { stubFetch } from './fetchStub.js'

const meal = { id: 7 }
const allowance = { used: 0, limit: 1000, remaining: 750, guest: true }

describe('chat panel', () => {
  it('sends a message and shows what changed and the reply, then passes the new meal up', async () => {
    const calls = stubFetch({
      'meals/7/chat': { messages: [], allowance },
      'POST meals/7/chat': { allowance, meal: { id: 7, guests: 6 }, messages: [
        { id: 1, kind: 'user', text: 'Roast for 6', notes: [] },
        { id: 2, kind: 'tool', text: '', notes: ['Added Roast chicken (2.25 kg)'] },
        { id: 3, kind: 'assistant', text: 'Start at **15:23**.', notes: [] },
      ] },
    })
    const onMeal = vi.fn()
    render(<ChatPanel meal={meal} onMeal={onMeal} />)
    fireEvent.change(await screen.findByLabelText('Message'), { target: { value: 'Roast for 6' } })
    fireEvent.click(screen.getByText('Send'))
    expect(await screen.findByText('Added Roast chicken (2.25 kg)')).toBeTruthy()
    expect(screen.getByText('15:23').tagName).toBe('STRONG')
    expect(onMeal).toHaveBeenCalledWith({ id: 7, guests: 6 })
    expect(calls).toContainEqual({ method: 'POST', path: 'meals/7/chat', body: { message: 'Roast for 6' } })
    expect(screen.getByText(/75% left/)).toBeTruthy()
  })

  it('offers to undo the chat\'s last change, and shows the meal it puts back', async () => {
    const undo = { label: 'Add carrots', changes: ['Added Carrots (300 g)'] }
    const calls = stubFetch({
      'meals/7/chat': { messages: [], allowance },
      'POST meals/7/chat/undo': { meal: { id: 7, undo: null }, messages: [{ id: 9, kind: 'tool', text: '', notes: ['Undone: Added Carrots (300 g)'] }] },
    })
    const onMeal = vi.fn()
    render(<ChatPanel meal={{ id: 7, undo }} onMeal={onMeal} />)
    expect(screen.getByText('Added Carrots (300 g)')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Undo/ }))
    expect(await screen.findByText('Undone: Added Carrots (300 g)')).toBeTruthy()
    expect(calls).toContainEqual({ method: 'POST', path: 'meals/7/chat/undo', body: {} })
    expect(onMeal).toHaveBeenCalledWith({ id: 7, undo: null })
  })

  it('has no undo when there is nothing to undo', async () => {
    stubFetch({ 'meals/7/chat': { messages: [], allowance } })
    render(<ChatPanel meal={meal} onMeal={() => {}} />)
    await screen.findByLabelText('Message')
    expect(screen.queryByRole('button', { name: /Undo/ })).toBeNull()
  })

  it('sends the question from the home page straight away', async () => {
    const calls = stubFetch({ 'meals/7/chat': { messages: [], allowance }, 'POST meals/7/chat': { messages: [], allowance } })
    render(<ChatPanel meal={meal} onMeal={() => {}} firstMessage="Lamb for 4 at 1pm" />)
    await waitFor(() => expect(calls).toContainEqual({ method: 'POST', path: 'meals/7/chat', body: { message: 'Lamb for 4 at 1pm' } }))
  })

  it('shows the allowance message when the chat is refused, and keeps the draft', async () => {
    global.fetch = vi.fn(async (url, options = {}) => (options.method === 'POST'
      ? { ok: false, status: 429, json: async () => ({ error: "You've used today's chat allowance for guests." }) }
      : { ok: true, status: 200, json: async () => ({ messages: [], allowance }) }))
    render(<ChatPanel meal={meal} onMeal={() => {}} />)
    const box = await screen.findByLabelText('Message')
    fireEvent.change(box, { target: { value: 'Hello' } })
    fireEvent.click(screen.getByText('Send'))
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(box.value).toBe('Hello')
  })
})

describe('markdown', () => {
  it('renders bullets and bold but never HTML', () => {
    const { container } = render(<Markdown text={'Menu\n- **Beef** 1.5 kg\n- <b>x</b>'} />)
    expect(container.querySelectorAll('li')).toHaveLength(2)
    expect(container.querySelector('strong').textContent).toBe('Beef')
    expect(container.querySelector('b')).toBeNull()
  })
})

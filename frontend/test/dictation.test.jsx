import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import ChatPanel from '../src/components/ChatPanel.jsx'
import { stubFetch } from './fetchStub.js'

// A stand-in for the browser's speech recognition, so the tests can "say" things.
class FakeRecognition {
  static last = null
  constructor() { FakeRecognition.last = this; this.started = false; this.aborted = false }
  start() { this.started = true }
  stop() { this.onend && this.onend() }
  abort() { this.aborted = true; this.onend && this.onend() }
  hear(...phrases) { this.onresult({ results: phrases.map((p) => [{ transcript: p }]) }) }
}

const allowance = { used: 0, limit: 10, remaining: 10, guest: false }
afterEach(() => { delete window.webkitSpeechRecognition })

describe('voice typing', () => {
  it('puts what is heard into the box after anything already typed, and sends nothing by itself', async () => {
    window.webkitSpeechRecognition = FakeRecognition
    const calls = stubFetch({ 'meals/7/chat': { messages: [], allowance } })
    render(<ChatPanel meal={{ id: 7 }} onMeal={() => {}} />)
    const box = await screen.findByLabelText('Message')
    fireEvent.change(box, { target: { value: 'Roast for 6' } })
    fireEvent.click(screen.getByLabelText('Speak your message'))
    expect(FakeRecognition.last.started).toBe(true)
    expect(box.placeholder).toBe('Listening… press the mic again to stop')
    act(() => FakeRecognition.last.hear('at 8pm', 'with Yorkshires'))
    expect(box.value).toBe('Roast for 6 at 8pm with Yorkshires')
    fireEvent.click(screen.getByLabelText('Stop listening'))
    expect(screen.getByLabelText('Speak your message')).toBeTruthy()
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })

  it('stops listening when you start typing', async () => {
    window.webkitSpeechRecognition = FakeRecognition
    stubFetch({ 'meals/7/chat': { messages: [], allowance } })
    render(<ChatPanel meal={{ id: 7 }} onMeal={() => {}} />)
    fireEvent.click(await screen.findByLabelText('Speak your message'))
    fireEvent.change(screen.getByLabelText('Message'), { target: { value: 'typed instead' } })
    expect(FakeRecognition.last.aborted).toBe(true)
  })

  it('says plainly when the microphone is blocked', async () => {
    window.webkitSpeechRecognition = FakeRecognition
    stubFetch({ 'meals/7/chat': { messages: [], allowance } })
    render(<ChatPanel meal={{ id: 7 }} onMeal={() => {}} />)
    fireEvent.click(await screen.findByLabelText('Speak your message'))
    act(() => FakeRecognition.last.onerror({ error: 'not-allowed' }))
    expect(screen.getByText('The microphone is blocked. Allow it from the icon in the address bar.')).toBeTruthy()
  })

  it('has no mic where the browser has no speech recognition', async () => {
    stubFetch({ 'meals/7/chat': { messages: [], allowance } })
    render(<ChatPanel meal={{ id: 7 }} onMeal={() => {}} />)
    await screen.findByLabelText('Message')
    expect(screen.queryByLabelText('Speak your message')).toBeNull()
  })
})

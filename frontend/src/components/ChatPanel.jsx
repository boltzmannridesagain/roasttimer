import { useEffect, useRef, useState } from 'react'
import { get, post } from '../lib/api.js'
import { Markdown } from '../lib/markdown.jsx'

// The chat beside the plan. Every change it makes is an ordinary edit, so it shows up in the plan and
// in Edit meal straight away, and can be changed by hand.
export default function ChatPanel({ meal, onMeal, firstMessage }) {
  const [messages, setMessages] = useState([])
  const [allowance, setAllowance] = useState(null)
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState(null)
  const [error, setError] = useState(null)
  const sentFirst = useRef(false)
  const bottom = useRef(null)

  useEffect(() => {
    get(`meals/${meal.id}/chat`).then((data) => {
      setMessages(data.messages)
      setAllowance(data.allowance)
    }).catch((e) => setError(e.message))
  }, [meal.id])

  useEffect(() => {
    if (firstMessage && !sentFirst.current) {
      sentFirst.current = true
      send(firstMessage)
    }
  }, [firstMessage]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (bottom.current && bottom.current.scrollIntoView) bottom.current.scrollIntoView({ block: 'end' }) }, [messages, pending])

  async function send(text) {
    const message = text.trim()
    if (!message || pending) return
    setPending(message)
    setDraft('')
    setError(null)
    try {
      const data = await post(`meals/${meal.id}/chat`, { message })
      setMessages((old) => [...old, ...data.messages])
      setAllowance(data.allowance)
      if (data.meal) onMeal(data.meal)
    } catch (e) {
      setError(e.message)
      setDraft(message)
    } finally {
      setPending(null)
    }
  }

  const left = allowance && allowance.limit ? Math.round((allowance.remaining / allowance.limit) * 100) : null

  return (
    <aside className="chat" aria-label="Chat">
      <div className="chat-log" aria-live="polite">
        {messages.length === 0 && !pending && (
          <div className="chat-hint">
            <p><strong>Tell me what you're cooking.</strong></p>
            <p className="muted">For example: "A roast dinner for 6 at 8pm", "Make it beef", "Sam can help from 6 but only peels", "We've only got one oven".</p>
          </div>
        )}
        {messages.map((m) => m.kind === 'tool' ? (
          <ul key={m.id} className="chat-notes">{m.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
        ) : (
          <div key={m.id} className={`bubble ${m.kind}`}>
            {m.kind === 'assistant' ? <Markdown text={m.text} /> : m.text}
          </div>
        ))}
        {pending && (
          <>
            <div className="bubble user">{pending}</div>
            <div className="bubble assistant thinking">Working it out…</div>
          </>
        )}
        <div ref={bottom} />
      </div>
      {error && <p className="error chat-error" role="alert">{error}</p>}
      <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(draft) }}>
        <textarea
          value={draft}
          rows={2}
          placeholder="Ask or tell me anything about this meal…"
          aria-label="Message"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(draft) } }}
        />
        <button type="submit" className="primary" disabled={!draft.trim() || !!pending}>Send</button>
      </form>
      {left !== null && (
        <p className="allowance muted">
          {allowance.guest ? 'Guest chat' : 'Chat'} allowance today: {left}% left
          {allowance.guest && <> · <a href="/signup/">sign up</a> for more</>}
        </p>
      )}
    </aside>
  )
}

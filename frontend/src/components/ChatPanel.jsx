import { useEffect, useRef, useState } from 'react'
import { get, post } from '../lib/api.js'
import { Markdown } from '../lib/markdown.jsx'
import { useHousehold } from '../lib/household.jsx'
import { copyBugDetails, detailsText } from '../lib/bugReport.js'
import Question, { answerText } from './Question.jsx'
import MicButton from './MicButton.jsx'
import Thinking from './Thinking.jsx'
import { useDictation } from '../lib/dictation.js'
import { Undo } from './Icons.jsx'

// The chat beside the plan. Every change it makes is an ordinary edit, so it shows up in the plan and
// in Edit meal straight away, and can be changed by hand.
export default function ChatPanel({ meal, onMeal, firstMessage }) {
  const [messages, setMessages] = useState([])
  const [allowance, setAllowance] = useState(null)
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState(null)
  const [error, setError] = useState(null)
  const [bugState, setBugState] = useState(null) // null, 'saving' or 'copied'
  const [undoing, setUndoing] = useState(false)
  const sentFirst = useRef(false)
  const bottom = useRef(null)
  const box = useRef(null)
  const dictation = useDictation(setDraft)
  const { household } = useHousehold() || {}

  function reportBug() {
    if (bugState === 'saving') return
    const text = detailsText({ meal, messages, error, pending })
    setBugState('saving')
    copyBugDetails({ mealId: meal.id, text, save: !!(household && household.bug_reports) })
      .then(() => { setBugState('copied'); setTimeout(() => setBugState(null), 1500) }, () => setBugState(null))
  }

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

  async function send(text, answer) {
    const message = answer ? answerText(answer, (openQuestion && openQuestion.questions) || []) : text.trim()
    if (!message || pending) return
    dictation.cancel()
    setPending(message)
    if (!answer) setDraft('')
    setError(null)
    try {
      const data = await post(`meals/${meal.id}/chat`, answer ? { answer } : { message })
      // Whatever was sent answers any open question.
      setMessages((old) => [...old.map((m) => (m.kind === 'question' && !m.answered ? { ...m, answered: true, answer: message } : m)), ...data.messages])
      setAllowance(data.allowance)
      if (data.meal) onMeal(data.meal)
    } catch (e) {
      setError(e.message)
      setDraft(message)
    } finally {
      setPending(null)
    }
  }

  // Puts the meal back as it was before the chat's last change. The note it leaves is what the chat reads next time.
  async function undoLast() {
    if (pending || undoing) return
    setUndoing(true)
    setError(null)
    try {
      const data = await post(`meals/${meal.id}/chat/undo`)
      setMessages((old) => [...old, ...data.messages])
      if (data.meal) onMeal(data.meal)
    } catch (e) {
      setError(e.message)
    } finally {
      setUndoing(false)
    }
  }

  // The chat's question is open while it's the last thing said (change notes aside) and not yet answered.
  const lastSaid = [...messages].reverse().find((m) => m.kind !== 'tool')
  const openQuestion = lastSaid && lastSaid.kind === 'question' && !lastSaid.answered ? lastSaid : null
  const left = allowance && allowance.limit ? Math.round((allowance.remaining / allowance.limit) * 100) : null

  return (
    <aside className="chat" aria-label="Chat">
      <header className="chat-head">
        <span>Chat</span>
        <button type="button" className="icon bug" onClick={reportBug}
          title="Copy details for a bug report" aria-label="Copy details for a bug report">
          {bugState === 'saving' ? '…' : bugState === 'copied' ? '✓' : (
            <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="currentColor">
              <path d="M12 3a4 4 0 0 1 4 4v.3A6 6 0 0 1 18 11h2a1 1 0 1 1 0 2h-2v1h2a1 1 0 1 1 0 2h-2.3A6 6 0 0 1 12 21a6 6 0 0 1-5.7-5H4a1 1 0 1 1 0-2h2v-1H4a1 1 0 1 1 0-2h2a6 6 0 0 1 2-3.7V7a4 4 0 0 1 4-4zm-1 8v7.9a4 4 0 0 0 2 0V11h-2z" />
            </svg>
          )}
        </button>
      </header>
      <div className="chat-log" aria-live="polite">
        {messages.length === 0 && !pending && (
          <div className="chat-hint">
            <p><strong>Tell me what you're cooking.</strong></p>
            <p className="muted">For example: "Curry for 6 at 8pm", "Add garlic bread", "Dessert an hour after the main", "Can I make the lasagne the day before?", "Sam can help from 6 but only peels", "We've only got one oven", "The packet says 25 minutes".</p>
          </div>
        )}
        {messages.map((m) => m.kind === 'tool' ? (
          <ul key={m.id} className="chat-notes">{m.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
        ) : m.kind === 'question' ? (
          <Question key={m.id} message={m} active={!pending && m === openQuestion}
            onAnswer={(answer) => send('', answer)} />
        ) : (
          <div key={m.id} className={`bubble ${m.kind}`}>
            {m.kind === 'assistant' ? <Markdown text={m.text} /> : m.text}
          </div>
        ))}
        {pending && (
          <>
            <div className="bubble user">{pending}</div>
            <Thinking message={pending} meal={meal} />
          </>
        )}
        <div ref={bottom} />
      </div>
      {meal.undo && !pending && (
        <div className="chat-undo">
          <button type="button" className="pill small" onClick={undoLast} disabled={undoing}
            title={`Puts the meal back as it was before you said "${meal.undo.label}". Anything changed since then goes back too.`}>
            <Undo width="16" height="16" /> {undoing ? 'Undoing…' : 'Undo'}
          </button>
          <span className="muted small">{meal.undo.changes.length ? meal.undo.changes.join(' · ') : "The chat's last changes"}</span>
        </div>
      )}
      {error && <p className="error chat-error" role="alert">{error}</p>}
      {dictation.problem && <p className="error chat-error" role="alert">{dictation.problem}</p>}
      <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(draft) }}>
        <textarea
          ref={box}
          value={draft}
          rows={2}
          placeholder={dictation.listening ? 'Listening… press the mic again to stop'
            : openQuestion ? 'Or type your answer…' : 'Ask or tell me anything about this meal…'}
          aria-label="Message"
          onChange={(e) => { if (dictation.listening) dictation.cancel(); setDraft(e.target.value) }}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(draft) } }}
        />
        <MicButton dictation={dictation} text={draft} disabled={!!pending} onFocus={() => box.current && box.current.focus()} />
        <button type="submit" className="primary" disabled={!draft.trim() || !!pending}>Send</button>
      </form>
      {left !== null && (
        <p className="allowance muted">
          {allowance.guest ? 'Guest chat' : 'Chat'} allowance today: {left}% left
          {allowance.guest && <> · <a href="/accounts/signup/">sign up</a> for more</>}
        </p>
      )}
    </aside>
  )
}

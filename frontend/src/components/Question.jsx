import { useState } from 'react'

// One answer as it would be typed: "Chips, Pizza and something else: wings" (the same wording as the server).
export function oneAnswer({ selected, other }) {
  const picked = [...selected]
  if (other && other.trim()) picked.push(picked.length ? `something else: ${other.trim()}` : other.trim())
  if (picked.length > 1) return `${picked.slice(0, -1).join(', ')} and ${picked[picked.length - 1]}`
  return picked[0] || ''
}

// All the answers on a card as one message: "What would you like? Chips and Pizza. How many people? About 10."
export function answerText(answer, questions = []) {
  if (!answer.answers) return oneAnswer(answer)
  const texts = answer.answers.map(oneAnswer)
  if (texts.length === 1) return texts[0]
  return texts
    .map((text, i) => {
      if (!text) return null
      const label = (questions[i] && questions[i].question) || `Answer ${i + 1}`
      return label.endsWith('?') ? `${label} ${text}.` : `${label}: ${text}.`
    })
    .filter(Boolean)
    .join(' ')
}

function Choices({ q, index, value, onChange }) {
  const name = `q-${index}-${q.question}`
  const { selected, otherOn, other } = value
  const set = (patch) => onChange({ ...value, ...patch })
  function toggle(option) {
    if (q.multiple) set({ selected: selected.includes(option) ? selected.filter((o) => o !== option) : [...selected, option] })
    else set({ selected: [option], otherOn: false })
  }
  return (
    <fieldset className="choice-group">
      <legend><strong>{q.question}</strong> <span className="muted small">{q.multiple ? 'Tick as many as you like.' : 'Choose one.'}</span></legend>
      <div className="choices">
        {q.options.map((option) => (
          <label key={option} className={selected.includes(option) ? 'chosen' : ''}>
            <input type={q.multiple ? 'checkbox' : 'radio'} name={name} checked={selected.includes(option)} onChange={() => toggle(option)} />
            {option}
          </label>
        ))}
        {q.allow_other && (
          <label className={otherOn ? 'chosen' : ''}>
            <input type={q.multiple ? 'checkbox' : 'radio'} name={name} checked={otherOn}
              onChange={() => (q.multiple ? set({ otherOn: !otherOn }) : set({ otherOn: true, selected: [] }))} />
            Something else…
          </label>
        )}
      </div>
      {otherOn && (
        <textarea rows={2} value={other} aria-label={`Something else: ${q.question}`} placeholder="Tell me what"
          onChange={(e) => set({ other: e.target.value })} />
      )}
    </fieldset>
  )
}

// A card of questions from the chat (up to 3), each with tick boxes or a single choice, plus "Something else…".
export default function Question({ message, active, onAnswer }) {
  const questions = message.questions || []
  const [values, setValues] = useState(() => questions.map(() => ({ selected: [], otherOn: false, other: '' })))
  const answers = values.map((v) => ({ selected: v.selected, other: v.otherOn ? v.other : '' }))
  const ready = answers.every((a) => a.selected.length > 0 || a.other.trim())

  if (!active) {
    return (
      <div className="bubble assistant question answered">
        {questions.map((q, i) => <p key={i}><strong>{q.question}</strong></p>)}
        {message.answered ? <p className="muted">Answered: {message.answer}</p> : <p className="muted">Not answered.</p>}
      </div>
    )
  }
  return (
    <form className="bubble assistant question" onSubmit={(e) => { e.preventDefault(); if (ready) onAnswer({ answers }) }}>
      {questions.map((q, i) => (
        <Choices key={i} q={q} index={i} value={values[i]}
          onChange={(v) => setValues(values.map((old, k) => (k === i ? v : old)))} />
      ))}
      <button type="submit" className="primary" disabled={!ready}>Send answer</button>
    </form>
  )
}

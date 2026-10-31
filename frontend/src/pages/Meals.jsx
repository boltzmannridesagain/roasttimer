import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { get, post } from '../lib/api.js'
import { clock, day, nextServeTime } from '../lib/time.js'
import { useDictation } from '../lib/dictation.js'
import MicButton from '../components/MicButton.jsx'

// Different every visit, so nobody thinks it only does one kind of meal.
const EXAMPLES = [
  'A roast dinner for 6 at 8pm',
  'Pizza and chips for 3 at half 6',
  'Food for 15 people at 7:15, lots of oven bits',
  'Fish fingers, chips and peas for the kids at 5',
  'Lamb, roast potatoes and peas for 4 at 1pm on Sunday',
  'Something easy for 2 tonight at 7',
]

export default function Meals() {
  const [meals, setMeals] = useState(null)
  const [form, setForm] = useState({ name: '', serve_at: nextServeTime(), guests: 4 })
  const [example] = useState(() => EXAMPLES[Math.floor(Math.random() * EXAMPLES.length)])
  const [error, setError] = useState(null)
  const [question, setQuestion] = useState('')
  const dictation = useDictation(setQuestion)
  const navigate = useNavigate()

  useEffect(() => { get('meals').then(setMeals).catch((e) => setError(e.message)) }, [])

  async function create(e) {
    e.preventDefault()
    try {
      const meal = await post('meals', form)
      navigate(`/meals/${meal.id}`)
    } catch (err) {
      setError(err.message)
    }
  }

  async function ask(e) {
    e.preventDefault()
    if (!question.trim()) return
    dictation.cancel()
    try {
      const meal = await post('meals', { name: 'New meal', serve_at: nextServeTime(), guests: 4 })
      navigate(`/meals/${meal.id}`, { state: { ask: question.trim() } })
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="page narrow">
      <section className="card ask">
        <h1>What are you cooking?</h1>
        <form onSubmit={ask}>
          <textarea value={question} rows={2} aria-label="What are you cooking?"
            placeholder={dictation.listening ? 'Listening… press the mic again to stop' : `e.g. ${example}`}
            onChange={(e) => { if (dictation.listening) dictation.cancel(); setQuestion(e.target.value) }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) ask(e) }} />
          <MicButton dictation={dictation} text={question} />
          <button type="submit" className="primary" disabled={!question.trim()}>Plan it</button>
        </form>
        {dictation.problem && <p className="error" role="alert">{dictation.problem}</p>}
        <p className="muted">The chat builds the meal and works out every timing. You can change anything by hand afterwards.</p>
      </section>
      <section className="card">
        <h2>Or plan it yourself</h2>
        <form className="row-form" onSubmit={create}>
          <label>Name<input value={form.name} placeholder="New meal" onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>Serve at<input type="datetime-local" value={form.serve_at} onChange={(e) => setForm({ ...form, serve_at: e.target.value })} required /></label>
          <label>People<input type="number" min="1" max="50" value={form.guests} onChange={(e) => setForm({ ...form, guests: e.target.value })} /></label>
          <button type="submit" className="primary">Start planning</button>
        </form>
        {error && <p className="error">{error}</p>}
      </section>
      <section>
        <h2>Your meals</h2>
        {meals === null ? <p className="muted">Loading…</p> : meals.length === 0 ? (
          <p className="muted">No meals yet.</p>
        ) : (
          <ul className="meal-list">
            {meals.map((m) => (
              <li key={m.id}>
                <Link to={`/meals/${m.id}`}>
                  <strong>{m.name}</strong>
                  <span className="muted">{day(m.serve_at)} · serve at {clock(new Date(m.serve_at))} · {m.guests} people</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

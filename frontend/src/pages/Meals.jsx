import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { get, post } from '../lib/api.js'
import { clock, day, nextServeTime } from '../lib/time.js'
import { statusOf } from '../lib/status.js'
import { useDictation } from '../lib/dictation.js'
import MicButton from '../components/MicButton.jsx'
import { Chef, Cup, Group, Pan, Plate, Plus, Roast } from '../components/Icons.jsx'

const TILE_ICONS = [Roast, Pan, Group, Plate, Chef, Cup]

// Different every visit, so nobody thinks it only does one kind of meal.
const EXAMPLES = [
  'Curry night for 6 at 8pm, Sam can help from 7',
  'Three courses for 8 on Saturday: soup, salmon, then sticky toffee pudding',
  'A barbecue for 12 at 2pm',
  'Spaghetti bolognese for 4 at half 6',
  'A buffet for 40 at 7, with a second lot of hot food at 8',
  'Full English for 5 at 9am',
  'A roast dinner for 6 at 1pm on Sunday',
  'Something easy for 2 tonight at 7',
]
const QUICK = ['Curry night for 6', 'Dinner party for 8', 'Barbecue for 12', 'Buffet for 40', "Kids' tea at 5"]
const TILES = [['var(--tomato-soft)', 'var(--accent-text)'], ['var(--butter-soft)', 'var(--butter-ink)'],
  ['var(--teal-soft)', 'var(--teal-ink)'], ['var(--sage-soft)', 'var(--sage-ink)']]

function MealCard({ meal }) {
  const status = statusOf(meal.status)
  return (
    <Link to={`/meals/${meal.id}`} className="meal-card">
      <div className="top">
        <strong>{meal.name}</strong>
        {status && <span className={`chip ${status.chip}`}>{status.label}</span>}
      </div>
      <span>{day(meal.serve_at)} · {meal.guests} people · on the table at {clock(new Date(meal.serve_at))}</span>
      {meal.dish_names && meal.dish_names.length > 0
        ? <span className="muted">{meal.dish_names.join(', ')}</span>
        : <span className="muted">No dishes yet</span>}
      {meal.start_at && <span className="start">Start at {clock(new Date(meal.start_at))}</span>}
    </Link>
  )
}

export default function Meals() {
  const [meals, setMeals] = useState(null)
  const [templates, setTemplates] = useState([])
  const [form, setForm] = useState({ name: '', serve_at: nextServeTime(), guests: 4 })
  const [example] = useState(() => EXAMPLES[Math.floor(Math.random() * EXAMPLES.length)])
  const [error, setError] = useState(null)
  const [question, setQuestion] = useState('')
  const dictation = useDictation(setQuestion)
  const navigate = useNavigate()

  useEffect(() => {
    get('meals').then(setMeals).catch((e) => setError(e.message))
    get('templates').then(setTemplates).catch(() => {})
  }, [])

  async function create(e) {
    e.preventDefault()
    try {
      const meal = await post('meals', form)
      navigate(`/meals/${meal.id}/edit`)
    } catch (err) {
      setError(err.message)
    }
  }

  async function ask(e, text = question) {
    if (e) e.preventDefault()
    if (!text.trim()) return
    dictation.cancel()
    try {
      const meal = await post('meals', { name: 'New meal', serve_at: nextServeTime(), guests: 4 })
      navigate(`/meals/${meal.id}`, { state: { ask: text.trim() } })
    } catch (err) {
      setError(err.message)
    }
  }

  async function fromTemplate(template) {
    try {
      const meal = await post('meals', { name: 'New meal', serve_at: nextServeTime(), guests: 4 })
      if (template) await post(`meals/${meal.id}/template`, { template: template.id })
      navigate(`/meals/${meal.id}/edit`)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="page medium">
      <section className="home-hero">
        <h1>What are we cooking?</h1>
        <p className="lede">Tell me what you're making, when you want to eat and who's helping. I'll work out what to do, and when, so it's all ready together.</p>
        <form className="ask" onSubmit={ask}>
          <textarea value={question} rows={2} aria-label="What are you cooking?"
            placeholder={dictation.listening ? 'Listening… press the mic again to stop' : `e.g. ${example}`}
            onChange={(e) => { if (dictation.listening) dictation.cancel(); setQuestion(e.target.value) }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) ask(e) }} />
          <MicButton dictation={dictation} text={question} />
          <button type="submit" className="primary big" disabled={!question.trim()}>Plan it</button>
        </form>
        {dictation.problem && <p className="error" role="alert">{dictation.problem}</p>}
        <div className="examples">
          {QUICK.map((q) => <button key={q} type="button" className="pill" onClick={() => ask(null, q)}>{q}</button>)}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
      </section>

      <section>
        <h2>Coming up</h2>
        {meals === null ? <p className="muted">Loading…</p> : meals.length === 0 ? (
          <p className="muted">No meals yet. Ask above, or start from a favourite below.</p>
        ) : (
          <div className="meal-cards">{meals.map((m) => <MealCard key={m.id} meal={m} />)}</div>
        )}
      </section>

      <section>
        <h2>Start from a favourite</h2>
        <div className="favourites">
          {templates.map((t, i) => {
            const [bg, fg] = TILES[i % TILES.length]
            return (
              <button key={t.id} type="button" className="favourite" onClick={() => fromTemplate(t)}>
                <span className="icon-tile" style={{ background: bg, color: fg }}>{(() => { const Icon = TILE_ICONS[i % TILE_ICONS.length]; return <Icon /> })()}</span>
                <span>{t.name}<small>{t.description}</small></span>
              </button>
            )
          })}
          <button type="button" className="favourite" onClick={() => fromTemplate(null)}>
            <span className="icon-tile" style={{ background: 'var(--soft)', color: 'var(--ink-2)' }}><Plus /></span>
            <span>Something else<small>Start with a blank meal</small></span>
          </button>
        </div>
      </section>

      <details className="more manual">
        <summary>Or plan it yourself, step by step</summary>
        <form className="row-form" onSubmit={create}>
          <label>Name<input value={form.name} placeholder="New meal" onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>Serve at<input type="datetime-local" value={form.serve_at} onChange={(e) => setForm({ ...form, serve_at: e.target.value })} required /></label>
          <label>People<input type="number" min="1" max="50" value={form.guests} onChange={(e) => setForm({ ...form, guests: e.target.value })} /></label>
          <button type="submit" className="primary">Start planning</button>
        </form>
      </details>
    </div>
  )
}

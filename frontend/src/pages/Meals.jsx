import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { get, post } from '../lib/api.js'
import { clock, day, nextServeTime } from '../lib/time.js'

export default function Meals() {
  const [meals, setMeals] = useState(null)
  const [form, setForm] = useState({ name: 'Roast dinner', serve_at: nextServeTime(), guests: 4 })
  const [error, setError] = useState(null)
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

  return (
    <div className="page narrow">
      <section className="card">
        <h1>Plan a meal</h1>
        <form className="row-form" onSubmit={create}>
          <label>Name<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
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

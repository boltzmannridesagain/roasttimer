import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { get, post } from '../lib/api.js'
import { CATEGORY } from '../components/MealEditor.jsx'

export default function Recipes() {
  const [dishes, setDishes] = useState(null)
  const [error, setError] = useState(null)
  const navigate = useNavigate()
  useEffect(() => { get('dishes').then(setDishes).catch((e) => setError(e.message)) }, [])
  if (!dishes) return <div className="page">{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</div>

  async function create() {
    try {
      const dish = await post('dishes', { name: 'New dish', category: 'side' })
      navigate(`/recipes/${dish.id}`)
    } catch (e) {
      setError(e.message)
    }
  }
  const groups = {}
  for (const d of dishes) (groups[d.category] = groups[d.category] || []).push(d)

  return (
    <div className="page narrow">
      <div className="meal-head">
        <div>
          <h1>Recipes</h1>
          <p className="muted">The standard dishes and your own. Make your own version of any standard dish to change it.</p>
        </div>
        <button className="primary" onClick={create}>+ New dish</button>
      </div>
      {error && <p className="error">{error}</p>}
      {Object.entries(CATEGORY).filter(([cat]) => groups[cat]).map(([cat, label]) => (
        <section key={cat}>
          <h2>{label}</h2>
          <ul className="meal-list">
            {groups[cat].map((d) => (
              <li key={d.id}>
                <Link to={`/recipes/${d.id}`}>
                  <strong>{d.name} {!d.standard && <span className="tag">yours</span>}{d.added_by_chat && <span className="tag">added by the chat · check times</span>}</strong>
                  <span className="muted">{d.description}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}

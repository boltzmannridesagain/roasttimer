import { useEffect, useState } from 'react'
import { get } from '../lib/api.js'

// The meal's shopping list, from each dish's ingredients at its quantity.
export default function Shopping({ meal }) {
  const [items, setItems] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { get(`meals/${meal.id}/shopping`).then(setItems).catch((e) => setError(e.message)) }, [meal.id, meal.updated_at])
  if (error) return <p className="error">{error}</p>
  if (!items) return <p className="muted">Loading…</p>
  if (!items.length) return <p className="muted">Add some dishes to see what to buy.</p>
  return (
    <div className="shopping card">
      <h2 style={{ marginTop: 0 }}>Shopping list</h2>
      <p className="muted">For {meal.guests} people. Amounts are rounded up.</p>
      <ul className="shopping-list">
        {items.map((i) => (
          <li key={`${i.name}-${i.unit}`}>
            <label><input type="checkbox" /> <strong>{i.shown}</strong> {i.name}</label>
            <span className="muted"> · {i.dishes.join(', ')}</span>
          </li>
        ))}
      </ul>
      <button type="button" onClick={() => window.print()} style={{ marginTop: 12 }}>Print</button>
    </div>
  )
}

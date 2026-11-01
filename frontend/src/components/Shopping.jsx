import { useEffect, useState } from 'react'
import { get } from '../lib/api.js'

// What to search for at a supermarket: the name without notes in brackets ("Baked beans (415 g tins)" -> "Baked beans").
export function searchTerm(name) {
  return name.replace(/\s*\([^)]*\)/g, '').trim()
}

// Sainsbury's search for the first item, carrying the whole list after "#roasttimer=" for the extension to work through.
export function sainsburysLink(meal, items) {
  const list = items.map((i) => ({ name: i.name, shown: i.shown, search: searchTerm(i.name), amount: i.amount, unit: i.unit }))
  const first = list.length ? list[0].search : ''
  return `https://www.sainsburys.co.uk/groceries/search?searchTerm=${encodeURIComponent(first)}`
    + `#roasttimer=${encodeURIComponent(JSON.stringify({ meal: meal.name, items: list }))}`
}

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
      <div className="row-buttons" style={{ marginTop: 12 }}>
        <button type="button" onClick={() => window.print()}>Print</button>
        <a className="button" href={sainsburysLink(meal, items)} target="_blank" rel="noreferrer"
          title="Needs the Roast Timer extension for Sainsbury's; without it, this opens the first search">
          Send to Sainsbury's
        </a>
      </div>
      <p className="muted small">Send to Sainsbury's is a test: with the Roast Timer extension installed, it adds each item to your Sainsbury's basket (log in there first).</p>
    </div>
  )
}
